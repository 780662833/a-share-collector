from datetime import date
from pathlib import Path
import typer
from rich import print

from finance_collector.core.config import load_yaml
from finance_collector.storage.database import initialize_database, connect
from finance_collector.storage.repository import ensure_cninfo_source, start_task, save_announcement, finish_task
from finance_collector.collectors.cninfo import CNInfoClient

app = typer.Typer(help="A-share financial information collector")
collect_app = typer.Typer(help="Collect source data")
app.add_typer(collect_app, name="collect")
ROOT = Path(__file__).resolve().parents[2]

def get_settings(config: str) -> dict:
    return load_yaml(config)

def database_path(config: str) -> Path:
    return ROOT / get_settings(config)["database"]["path"]

@app.command()
def init(config: str = "config/settings.yaml"):
    """Initialize SQLite database and apply migrations."""
    settings = get_settings(config)
    db_path = ROOT / settings["database"]["path"]
    initialize_database(db_path, Path(__file__).parent / "storage" / "migrations")
    print(f"[green]Database initialized:[/green] {db_path}")

@app.command()
def health(config: str = "config/settings.yaml"):
    """Check database connectivity and schema."""
    db_path = database_path(config)
    if not db_path.exists():
        typer.echo("Database not initialized. Run: finance-collector init", err=True)
        raise typer.Exit(1)
    with connect(db_path) as conn:
        version = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
        tables = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    print({"database": str(db_path), "schema_version": version, "table_count": tables, "status": "ok"})

@app.command()
def sources(config: str = "config/sources.yaml"):
    """List configured data sources and their validation status."""
    for source in get_settings(config).get("sources", []):
        print(source)

@app.command()
def status(config: str = "config/settings.yaml"):
    """Show latest collection task status."""
    db_path = database_path(config)
    if not db_path.exists():
        typer.echo("Database not initialized. Run: finance-collector init", err=True)
        raise typer.Exit(1)
    with connect(db_path) as conn:
        rows = conn.execute("SELECT s.source_code,t.status,t.started_at,t.fetched_count,t.inserted_count,"
            "t.duplicate_count,t.error_count,t.error_message FROM finance_collection_tasks t "
            "JOIN finance_sources s ON s.id=t.source_id ORDER BY t.id DESC LIMIT 20").fetchall()
    for row in rows:
        print(dict(row))

@collect_app.command("announcements")
def collect_announcements(
    start_date: str = typer.Option(..., help="Start date YYYY-MM-DD"),
    end_date: str = typer.Option(..., help="End date YYYY-MM-DD"),
    stock_code: str = typer.Option(None, help="Optional six-digit stock code"),
    page_size: int = typer.Option(30, min=1, max=100),
    max_pages: int = typer.Option(2, min=1, help="Safety limit; increase explicitly for larger ranges"),
    download_pdfs: bool = typer.Option(False, help="Download PDFs only after checking source/document terms"),
    config: str = typer.Option("config/settings.yaml"),
):
    """Collect CNINFO listed-company announcement metadata."""
    try:
        start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    except ValueError as exc:
        raise typer.BadParameter("Dates must use YYYY-MM-DD") from exc
    if start > end:
        raise typer.BadParameter("start-date must not be later than end-date")
    if stock_code and (len(stock_code) != 6 or not stock_code.isdigit()):
        raise typer.BadParameter("stock-code must be a six-digit code")
    settings = get_settings(config)
    db_path = ROOT / settings["database"]["path"]
    if not db_path.exists():
        typer.echo("Database not initialized. Run: finance-collector init", err=True)
        raise typer.Exit(1)
    network = settings.get("network", {})
    client = CNInfoClient(timeout=network.get("timeout_seconds", 30),
        max_retries=network.get("max_retries", 3), min_interval=1.0,
        user_agent=network.get("user_agent", "A-Share-Finance-Collector/0.1"))
    fetched = inserted = duplicates = errors = 0
    failure = None
    with connect(db_path, network.get("busy_timeout_ms", 5000)) as conn:
        source_id = ensure_cninfo_source(conn)
        task_id = start_task(conn, source_id, f"{start.isoformat()}~{end.isoformat()}")
        try:
            for item in client.iter_announcements(start, end, page_size, max_pages, stock_code):
                fetched += 1
                try:
                    outcome = save_announcement(conn, source_id, task_id, item)
                    if outcome == "inserted":
                        inserted += 1
                    else:
                        duplicates += 1
                    if download_pdfs and item.document_url:
                        row = conn.execute("SELECT id FROM finance_articles WHERE source_id=? AND content_hash=?",
                            (source_id, item.content_hash)).fetchone()
                        if row:
                            downloaded = conn.execute("SELECT 1 FROM finance_documents WHERE article_id=? "
                                "AND document_type='pdf' AND download_status='completed'", (row["id"],)).fetchone()
                            if not downloaded:
                                from finance_collector.services.document import download_pdf as fetch_pdf, extract_pdf_text
                                target = ROOT / "data" / "documents" / f"cninfo_{row['id']}.pdf"
                                digest, size = fetch_pdf(item.document_url, target, network.get("timeout_seconds", 30),
                                    network.get("user_agent", "A-Share-Finance-Collector/0.1"))
                                extracted = extract_pdf_text(target)
                                conn.execute("""INSERT INTO finance_documents
                                    (article_id,document_type,file_path,file_hash,file_size,extracted_text,
                                     download_status,created_at,updated_at)
                                    VALUES(?,'pdf',?,?,?,?, 'completed',strftime('%Y-%m-%dT%H:%M:%SZ','now'),
                                           strftime('%Y-%m-%dT%H:%M:%SZ','now'))""",
                                    (row["id"], str(target.relative_to(ROOT)), digest, size, extracted))
                except Exception as exc:
                    errors += 1
                    print(f"[yellow]Record skipped:[/yellow] {item.title}: {exc}")
            task_status = "partial" if errors else "succeeded"
            finish_task(conn, task_id, task_status, fetched, inserted, duplicates, errors,
                cursor_after=f"pages<={max_pages}")
        except Exception as exc:
            failure = exc
            finish_task(conn, task_id, "failed", fetched, inserted, duplicates, errors + 1, str(exc))
            conn.commit()
    if failure:
        raise typer.Exit(1) from failure
    print({"source": "CNINFO", "status": "partial" if errors else "succeeded",
        "fetched": fetched, "inserted": inserted, "duplicates": duplicates, "errors": errors,
        "pdf_download": download_pdfs})

def main():
    app()

if __name__ == "__main__":
    main()

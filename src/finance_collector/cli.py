from pathlib import Path
import typer
from rich import print

from finance_collector.core.config import load_yaml
from finance_collector.storage.database import initialize_database, connect

app = typer.Typer(help="A-share financial information collector")
ROOT = Path(__file__).resolve().parents[2]


def get_settings(config: str) -> dict:
    return load_yaml(config)


@app.command()
def init(config: str = "config/settings.yaml"):
    """Initialize SQLite database and apply migrations."""
    settings = get_settings(config)
    db_path = ROOT / settings["database"]["path"]
    migrations = Path(__file__).parent / "storage" / "migrations"
    initialize_database(db_path, migrations)
    print(f"[green]Database initialized:[/green] {db_path}")


@app.command()
def health(config: str = "config/settings.yaml"):
    """Check database connectivity and schema."""
    settings = get_settings(config)
    db_path = ROOT / settings["database"]["path"]
    if not db_path.exists():
        typer.echo("Database not initialized. Run: finance-collector init", err=True)
        raise typer.Exit(1)
    with connect(db_path) as conn:
        version = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
        tables = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table'"
        ).fetchone()[0]
    print({"database": str(db_path), "schema_version": version, "table_count": tables, "status": "ok"})


@app.command()
def sources(config: str = "config/sources.yaml"):
    """List configured data sources and their validation status."""
    data = get_settings(config)
    for source in data.get("sources", []):
        print(source)


@app.command()
def status(config: str = "config/settings.yaml"):
    """Show latest collection task status."""
    settings = get_settings(config)
    db_path = ROOT / settings["database"]["path"]
    if not db_path.exists():
        typer.echo("Database not initialized. Run: finance-collector init", err=True)
        raise typer.Exit(1)
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT s.source_code, t.status, t.started_at, t.fetched_count, "
            "t.inserted_count, t.error_count FROM finance_collection_tasks t "
            "JOIN finance_sources s ON s.id=t.source_id "
            "ORDER BY t.id DESC LIMIT 20"
        ).fetchall()
    for row in rows:
        print(dict(row))


def main():
    app()


if __name__ == "__main__":
    main()

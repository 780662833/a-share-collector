from pathlib import Path

from finance_collector.storage.database import initialize_database, connect


def test_initialize_database_is_idempotent(tmp_path: Path):
    db = tmp_path / "test.db"
    migrations = Path(__file__).parents[2] / "src" / "finance_collector" / "storage" / "migrations"
    initialize_database(db, migrations)
    initialize_database(db, migrations)
    with connect(db) as conn:
        tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert "finance_articles" in tables
        assert "finance_sources" in tables
        assert conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 1

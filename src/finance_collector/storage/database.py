from pathlib import Path
import sqlite3

SCHEMA_VERSION = 1


def connect(db_path: str | Path, busy_timeout_ms: int = 5000) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=busy_timeout_ms / 1000)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def initialize_database(db_path: str | Path, migration_dir: str | Path) -> None:
    migration_path = Path(migration_dir)
    migrations = sorted(migration_path.glob("*.sql"))
    if not migrations:
        raise RuntimeError(f"No SQL migrations found in {migration_path}")

    with connect(db_path) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            description TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )""")
        for migration in migrations:
            version = int(migration.name.split("_", 1)[0])
            applied = conn.execute(
                "SELECT 1 FROM schema_migrations WHERE version = ?", (version,)
            ).fetchone()
            if applied:
                continue
            sql = migration.read_text(encoding="utf-8")
            conn.executescript(sql)
            conn.execute(
                "INSERT INTO schema_migrations(version, description, applied_at) "
                "VALUES (?, ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))",
                (version, migration.stem),
            )

"""Applies numbered SQL files from app/migrations, once each and in order.

Run with: python -m app.database.migrate
"""
import logging
from pathlib import Path

from . import Database

FOLDER = Path(__file__).parents[1] / "migrations"
log = logging.getLogger(__name__)


def available() -> list[str]:
    return sorted(p.name for p in FOLDER.glob("[0-9]*.sql"))


def migrate(db: Database) -> list[str]:
    """Returns the files applied now. All of them succeed together or none do."""
    with db.transaction() as conn:
        # If two servers start at once, the second waits here and then finds nothing to do.
        conn.execute("SELECT pg_advisory_xact_lock(727405)")
        conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                          name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())""")
        conn.execute("ALTER TABLE schema_migrations ENABLE ROW LEVEL SECURITY")
        done = {r["name"] for r in conn.execute("SELECT name FROM schema_migrations")}
        pending = [name for name in available() if name not in done]
        for name in pending:
            conn.execute((FOLDER / name).read_text(encoding="utf8"))
            conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (name,))
    if pending:
        log.info("migrations applied", extra={"files": pending})
    return pending


if __name__ == "__main__":
    from ..config import get_settings

    database = Database(get_settings().database_url.get_secret_value())
    try:
        applied = migrate(database)
        version = database.query("SHOW server_version")[0]["server_version"]
        print(f"Connected to PostgreSQL {version}. Applied now: {', '.join(applied) or 'nothing, already up to date'}.")
    finally:
        database.close()

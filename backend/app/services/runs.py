"""Starts and finishes pipeline runs. The rules live in the database, so they hold across machines."""
from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from ..config import Settings
from ..database import Database

# A run stops itself at its time limit. One still "running" this long after that has crashed.
GRACE_MINUTES = 15


class RunActive(Exception):
    pass


class CoolingDown(Exception):
    def __init__(self, seconds: int):
        super().__init__(f"Manual runs are limited. Try again in {seconds} seconds")
        self.seconds = seconds


def start(db: Database, settings: Settings, trigger: str, cooldown: bool = False) -> dict:
    try:
        with db.transaction() as conn:
            conn.execute("""UPDATE pipeline_runs SET status = 'failed', finished_at = now(),
                              errors = errors || '[{"step": "run", "message": "Stopped unexpectedly"}]'
                            WHERE status = 'running' AND started_at < now() - make_interval(mins => %s)""",
                         (settings.run_time_limit_minutes + GRACE_MINUTES,))
            run = conn.execute("INSERT INTO pipeline_runs (trigger) VALUES (%s) RETURNING *", (trigger,)).fetchone()
            if cooldown:
                # Checked after the insert: the unique index already makes other starters wait.
                recent = conn.execute(
                    """SELECT ceil(extract(epoch FROM started_at + make_interval(mins => %s) - now()))::int AS wait
                       FROM pipeline_runs WHERE trigger = 'manual' AND run_id <> %s ORDER BY started_at DESC LIMIT 1""",
                    (settings.manual_run_cooldown_minutes, run["run_id"])).fetchone()
                if recent and recent["wait"] > 0:
                    raise CoolingDown(recent["wait"])  # rolls the insert back
            return run
    except UniqueViolation:
        raise RunActive("A run is already active") from None


def finish(db: Database, run_id, status: str, counters: dict, errors: list[dict]) -> dict:
    with db.transaction() as conn:
        conn.execute("""UPDATE pipeline_runs SET status = %s, finished_at = now(), counters = %s, errors = %s
                        WHERE run_id = %s AND status = 'running'""", (status, Jsonb(counters), Jsonb(errors), run_id))
        return conn.execute("SELECT * FROM pipeline_runs WHERE run_id = %s", (run_id,)).fetchone()

"""PostgreSQL access through one small connection pool."""
from functools import lru_cache
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import get_settings


class DatabaseNotConfigured(Exception):
    pass


@lru_cache
def get_pool() -> ConnectionPool:
    url = get_settings().database_url
    if not url:
        raise DatabaseNotConfigured("DATABASE_URL is not set")
    # prepare_threshold=None keeps this compatible with Supabase's transaction pooler.
    return ConnectionPool(url, min_size=1, max_size=5, timeout=10, open=True,
                          kwargs={"row_factory": dict_row, "prepare_threshold": None})


def init_schema() -> None:
    with get_pool().connection() as conn:
        conn.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf8"))


def query(sql: str, params=()) -> list[dict]:
    with get_pool().connection() as conn:
        return conn.execute(sql, params).fetchall()

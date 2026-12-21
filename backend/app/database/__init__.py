"""PostgreSQL access through one small connection pool. There is no fallback data source."""
import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolClosed, PoolTimeout

# Everything that means "the database cannot be reached right now".
UNAVAILABLE = (psycopg.OperationalError, PoolTimeout, PoolClosed)


class Database:
    def __init__(self, url: str, timeout: float = 10):
        # prepare_threshold=None keeps this compatible with Supabase's transaction pooler.
        # check_connection replaces connections the pooler has dropped while idle.
        self.pool = ConnectionPool(url, min_size=1, max_size=5, timeout=timeout, open=False,
                                   check=ConnectionPool.check_connection,
                                   kwargs={"row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 10})
        self.pool.open()

    def transaction(self):
        """`with db.transaction() as conn:` commits everything together, or nothing on an error."""
        return self.pool.connection()

    def query(self, sql: str, params=()) -> list[dict]:
        with self.transaction() as conn:
            return conn.execute(sql, params).fetchall()

    def close(self) -> None:
        self.pool.close()

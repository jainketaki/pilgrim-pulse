"""Local PostgreSQL for development, no install needed.

python dev_db.py            starts it and prints DATABASE_URL (Ctrl+C stops it)
"""
import time
from pathlib import Path

import pixeltable_pgserver
import psycopg

if __name__ == "__main__":
    server = pixeltable_pgserver.get_server(Path(__file__).parent.parent / ".pgdata")
    with psycopg.connect(server.get_uri(), autocommit=True) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = 'pilgrim_pulse'").fetchone():
            conn.execute("CREATE DATABASE pilgrim_pulse")
    print("DATABASE_URL=" + server.get_uri("pilgrim_pulse"), flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.cleanup()

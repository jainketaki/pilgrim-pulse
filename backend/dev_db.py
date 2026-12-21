"""Local PostgreSQL for development, no install needed.

python dev_db.py            starts it and prints DATABASE_URL (Ctrl+C stops it)
"""
import time
from pathlib import Path

import pixeltable_pgserver

if __name__ == "__main__":
    server = pixeltable_pgserver.get_server(Path(__file__).parent.parent / ".pgdata")
    print("DATABASE_URL=" + server.get_uri(), flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.cleanup()

"""Run with: python -m app.pipeline --trigger schedule --output ../output"""
import argparse
import json
from pathlib import Path

from .. import logs
from ..config import get_settings
from ..database import Database
from ..database.migrate import migrate
from ..services import runs
from . import execute

parser = argparse.ArgumentParser()
parser.add_argument("--trigger", choices=("schedule", "manual"), default="manual")
parser.add_argument("--output", type=Path, default=None)
args = parser.parse_args()

settings = get_settings()
logs.configure(settings.log_level)
db = Database(settings.database_url.get_secret_value())
try:
    migrate(db)
    run = runs.start(db, settings, args.trigger)
    result = execute(db, settings, run["run_id"], output=args.output)
    print(json.dumps({k: result[k] for k in ("status", "counters", "errors")}, indent=2))
finally:
    db.close()

"""The weekly job: collect, group, find concerns, measure, draft, export."""
import logging
import time
from pathlib import Path

from ..config import Settings
from ..database import Database
from ..providers import ai, stackexchange, youtube
from ..providers.http import ExternalError
from ..services import drafts, exports, grouping, runs, signals, trust, visibility

log = logging.getLogger(__name__)


def collectors(settings: Settings) -> dict:
    """Source -> fetch function, or the reason it is off."""
    youtube_key = settings.youtube_api_key.get_secret_value()
    return {
        "stackexchange": lambda: stackexchange.fetch(settings.stackexchange_key.get_secret_value()),
        "youtube": "disabled" if not settings.youtube_enabled else
                   (lambda: youtube.fetch(youtube_key)) if youtube_key else "not_configured",
        # To add Reddit once access is granted: write providers/reddit.py with fetch() -> list[RawSignal] and use it here.
        "reddit": "not_configured" if settings.reddit_enabled else "disabled",
    }


def collect(db: Database, sources: dict) -> list[dict]:
    report = []
    for name, fetch in sources.items():
        entry = {"source": name, "status": "ok", "fetched": 0, "inserted": 0, "duplicates": 0, "error": None}
        if isinstance(fetch, str):
            entry["status"] = fetch
        else:
            try:
                found = list({s.external_id: s for s in fetch()}.values())
                new = signals.store(db, found)
                entry.update(fetched=len(found), inserted=new, duplicates=len(found) - new)
            except ExternalError as exc:
                entry.update(status="failed", error=str(exc))
        report.append(entry)
    return report


def execute(db: Database, settings: Settings, run_id, *, sources=None, models=None, writer=None,
            output: Path | None = None) -> dict:
    """Runs every step. One failing provider gives a 'partial' run instead of losing the rest."""
    deadline = time.monotonic() + settings.run_time_limit_minutes * 60
    status, counters, errors = "failed", {}, []

    def problem(step: str, message: str) -> None:
        errors.append({"step": step, "message": message})
        log.warning("step had a problem", extra={"run_id": run_id, "step": step, "problem": message})

    log.info("run started", extra={"run_id": run_id})
    try:
        counters["sources"] = collect(db, collectors(settings) if sources is None else sources)
        for entry in counters["sources"]:
            if entry["error"]:
                problem("collect", entry["error"])
        signals.prune_off_topic(db)
        try:
            signals.expire_youtube(db, settings.youtube_api_key.get_secret_value())
        except ExternalError as exc:
            problem("retention", str(exc))
        counters["question_groups"] = grouping.regroup(db)
        counters["trust_insights"] = trust.refresh(db, run_id)

        models = ai.configured_models(settings) if models is None else models
        if not models:
            problem("visibility", "No AI model key is configured, so visibility was not measured")
        counters["ai_answers"] = visibility.measure(db, run_id, models, settings.ai_seconds_between_calls, deadline)
        for name, count in counters["ai_answers"].items():
            if count["failed"]:
                problem("visibility", f"{name}: {count['failed']} questions failed")
            if count["skipped"]:
                problem("visibility", f"{name}: {count['skipped']} questions skipped at the time limit")

        writer = writer or drafts.default_writer(settings)
        counters["content_drafts"] = 0
        if writer:
            try:
                for _ in drafts.create(db, run_id, writer, deadline):
                    counters["content_drafts"] += 1
            except ExternalError as exc:
                problem("drafts", str(exc))
        status = "partial" if errors else "succeeded"
    except Exception as exc:
        errors.append({"step": "run", "message": f"Unexpected {type(exc).__name__}"})
        log.exception("run crashed", extra={"run_id": run_id})
        raise
    finally:
        run = runs.finish(db, run_id, status, counters, errors)
        log.info("run finished", extra={"run_id": run_id, "status": status})
    if output:
        exports.write_all(db, output)
    return run

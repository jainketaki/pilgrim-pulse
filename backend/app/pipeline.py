"""The weekly job: collect, group, measure, draft, export.

Run with: python -m app.pipeline --trigger schedule --output ../output
"""
import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import drafts, exports, visibility
from .ai import configured_models
from .config import Settings, get_settings
from .db import get_pool, init_schema, query
from .grouping import group_questions
from .http import ExternalError
from .sources import stackexchange, youtube
from .text import is_relevant


def start_run(trigger: str) -> dict:
    """Raises psycopg UniqueViolation if another run is active."""
    with get_pool().connection() as conn:
        conn.execute("""UPDATE runs SET status='failed', finished_at=now(), error='Run stopped unexpectedly'
                        WHERE status='running' AND started_at < now() - interval '1 hour'""")
        return conn.execute("INSERT INTO runs (trigger) VALUES (%s) RETURNING *", (trigger,)).fetchone()


def store(signals: list) -> int:
    """Inserts unseen posts, refreshes known ones, and returns how many were new."""
    inserted = 0
    with get_pool().connection() as conn:
        for s in signals:
            row = conn.execute(
                """INSERT INTO signals (source, external_id, url, question, excerpt, posted_at)
                   VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (source, external_id) DO UPDATE
                     SET question=excluded.question, excerpt=excluded.excerpt, refreshed_at=now()
                   RETURNING (xmax = 0) AS is_new""",
                (s.source, s.external_id, s.url, s.question, s.excerpt, s.posted_at)).fetchone()
            inserted += row["is_new"]
    return inserted


def prune_off_topic() -> None:
    """Applies today's topic filter to stored posts, so a better filter also cleans old data."""
    rows = query("SELECT id, source, question, excerpt FROM signals")
    bad = [r["id"] for r in rows if not is_relevant(r["excerpt"] if r["source"] == "youtube" else r["question"])]
    with get_pool().connection() as conn:
        conn.execute("DELETE FROM signals WHERE id = ANY(%s::uuid[])", (bad,))


def expire_youtube(key: str) -> None:
    """Keeps to YouTube's 30-day limit: re-check comments not seen recently, delete what is gone."""
    try:
        if key:
            rows = query("""SELECT external_id FROM signals
                            WHERE source='youtube' AND refreshed_at < now() - interval '20 days'""")
            ids = [r["external_id"] for r in rows]
            alive = youtube.existing_ids(key, ids)
            with get_pool().connection() as conn:
                conn.execute("UPDATE signals SET refreshed_at=now() WHERE source='youtube' AND external_id = ANY(%s)",
                             (list(alive),))
                conn.execute("DELETE FROM signals WHERE source='youtube' AND external_id = ANY(%s)",
                             (list(set(ids) - alive),))
    finally:
        with get_pool().connection() as conn:
            conn.execute("DELETE FROM signals WHERE source='youtube' AND refreshed_at < now() - interval '30 days'")


def collectors(settings: Settings) -> dict:
    """Source -> fetch function, or the reason it is off."""
    return {
        "stackexchange": lambda: stackexchange.fetch(settings.stackexchange_key),
        "youtube": (lambda: youtube.fetch(settings.youtube_api_key)) if settings.youtube_api_key else "not_configured",
        # No Reddit client exists until access is authorized.
        "reddit": "not_configured" if settings.reddit_enabled else "disabled",
    }


def collect(sources: dict) -> list[dict]:
    report = []
    for name, fetch in sources.items():
        entry = {"source": name, "status": "ok", "fetched": 0, "inserted": 0, "duplicates": 0, "error": None}
        if isinstance(fetch, str):
            entry["status"] = fetch
        else:
            try:
                found = list({s.external_id: s for s in fetch()}.values())
                new = store(found)
                entry.update(fetched=len(found), inserted=new, duplicates=len(found) - new)
            except ExternalError as exc:
                entry.update(status="failed", error=str(exc))
        report.append(entry)
    return report


def regroup() -> None:
    """Re-clusters all signals. A group keeps its old id when it keeps most of the same posts."""
    rows = query("SELECT id, question, posted_at, group_id FROM signals ORDER BY id")
    groups = group_questions([r["question"] for r in rows], [r["posted_at"] for r in rows], datetime.now(timezone.utc))
    used = set()
    with get_pool().connection() as conn:
        for rank, group in enumerate(groups, 1):
            members = [rows[i] for i in group.members]
            previous = Counter(m["group_id"] for m in members if m["group_id"] and m["group_id"] not in used)
            recommended = rank <= 10 and len(members) >= 2
            reason = (f"Ranked #{rank}: asked in {len(members)} posts, most recently {group.latest:%d %b %Y}."
                      if recommended else None)
            values = (group.question, group.theme, len(members), group.latest, group.score, recommended, reason)
            if previous:
                group_id = previous.most_common(1)[0][0]
                conn.execute("""UPDATE question_groups SET question=%s, theme=%s, mentions=%s, latest_date=%s, score=%s,
                                content_recommended=%s, recommendation_reason=%s, updated_at=now() WHERE id=%s""",
                             (*values, group_id))
            else:
                group_id = conn.execute("""INSERT INTO question_groups (question, theme, mentions, latest_date, score,
                    content_recommended, recommendation_reason) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                                        values).fetchone()["id"]
            used.add(group_id)
            conn.execute("UPDATE signals SET group_id=%s WHERE id = ANY(%s)", (group_id, [m["id"] for m in members]))
        conn.execute("DELETE FROM question_groups WHERE NOT (id = ANY(%s::uuid[]))", (list(used),))


def execute(run_id, settings: Settings, *, sources=None, models=None, writer=None, output: Path | None = None) -> dict:
    """Runs every step. One failing service gives a 'partial' run instead of losing the rest."""
    status, problems, report = "failed", [], []
    try:
        report = collect(collectors(settings) if sources is None else sources)
        problems += [r["error"] for r in report if r["error"]]
        try:
            expire_youtube(settings.youtube_api_key)
        except ExternalError as exc:
            problems.append(str(exc))
        prune_off_topic()
        regroup()
        models = configured_models(settings) if models is None else models
        if not models:
            problems.append("No AI model key is configured, so visibility was not measured")
        for name, failed in visibility.measure(run_id, models, settings.ai_seconds_between_calls).items():
            if failed:
                problems.append(f"{name}: {failed} questions failed")
        writer = writer or drafts.default_writer(settings)
        if writer:
            try:
                drafts.create_drafts(writer)
            except ExternalError as exc:
                problems.append(f"Drafts: {exc}")
        status = "partial" if problems else "succeeded"
    except Exception as exc:
        problems.append(f"Unexpected {type(exc).__name__}")
        raise
    finally:
        with get_pool().connection() as conn:
            run = conn.execute("""UPDATE runs SET status=%s, finished_at=now(), sources=%s, error=%s
                                  WHERE id=%s RETURNING *""",
                               (status, json.dumps(report), "; ".join(problems) or None, run_id)).fetchone()
    if output:
        exports.write_all(output)
    return run


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--trigger", choices=("schedule", "manual"), default="manual")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    init_schema()
    result = execute(start_run(args.trigger)["id"], get_settings(), output=args.output)
    print(json.dumps({k: result[k] for k in ("status", "sources", "error")}, indent=2))

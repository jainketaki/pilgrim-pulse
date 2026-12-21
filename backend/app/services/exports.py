"""Builds the CSV and markdown files the assignment requires."""
import csv
import io
import re
from datetime import timezone
from pathlib import Path

from ..database import Database
from . import strategy
from .visibility import share_of_voice


def _csv(columns: list[str], rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        # A leading = + - @ in public text would run as a formula in Excel.
        writer.writerow(["'" + v if isinstance(v, str) and v[:1] in tuple("=+-@") else v
                         for v in (row[c] for c in columns)])
    return out.getvalue()


def questions_csv(db: Database) -> str:
    rows = db.query("""SELECT q.group_id, q.canonical_question AS question, q.mentions,
                         (q.latest_at AT TIME ZONE 'UTC')::date AS latest_date,
                         array_to_string(ARRAY(SELECT s.canonical_url FROM signals s JOIN group_signals gs ON gs.signal_id = s.id
                           WHERE gs.group_id = q.group_id ORDER BY s.published_at DESC LIMIT 5), ' | ') AS example_urls
                       FROM question_group_stats q ORDER BY q.rank LIMIT 30""")
    return _csv(["group_id", "question", "mentions", "latest_date", "example_urls"], rows)


def share_of_voice_csv(db: Database) -> str:
    rows = [{**r, "run_date": r["run_at"].astimezone(timezone.utc).date()} for r in share_of_voice(db)]
    return _csv(["run_date", "model", "brand", "answers_mentioning", "total_questions"], rows)


def write_all(db: Database, folder: Path) -> None:
    content = folder / "content"
    content.mkdir(parents=True, exist_ok=True)
    (folder / "questions.csv").write_text(questions_csv(db), encoding="utf8", newline="\n")
    (folder / "share_of_voice.csv").write_text(share_of_voice_csv(db), encoding="utf8", newline="\n")
    (folder / "strategic_recommendations.md").write_text(strategy.markdown(db), encoding="utf8", newline="\n")
    # Edited drafts come first. Drafts with flagged medical wording, or rejected by a reviewer, are never exported.
    drafts = db.query("""SELECT d.title, d.markdown FROM content_drafts d
                         JOIN question_group_stats q ON q.group_id = d.question_group_id
                         WHERE d.review_status IN ('pending_review', 'approved') ORDER BY d.origin DESC, q.rank, d.created_at LIMIT 3""")
    if drafts:
        for old in content.glob("draft-*.md"):
            old.unlink()
    for number, draft in enumerate(drafts, 1):
        slug = re.sub(r"[^a-z0-9]+", "-", draft["title"].lower()).strip("-")[:60]
        (content / f"draft-{number}-{slug}.md").write_text(draft["markdown"], encoding="utf8", newline="\n")

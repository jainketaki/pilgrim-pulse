"""Builds the CSV and markdown files the assignment requires."""
import csv
import io
import re
from pathlib import Path

from .db import query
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


def questions_csv() -> str:
    rows = query("""SELECT g.id AS group_id, g.question, g.mentions, g.latest_date::date AS latest_date,
                      array_to_string((array_agg(s.url ORDER BY s.posted_at DESC))[1:5], ' | ') AS example_urls
                    FROM question_groups g JOIN signals s ON s.group_id = g.id
                    GROUP BY g.id ORDER BY g.score DESC, g.mentions DESC, g.question COLLATE "C" LIMIT 30""")
    return _csv(["group_id", "question", "mentions", "latest_date", "example_urls"], rows)


def share_of_voice_csv() -> str:
    rows = [{**r, "run_date": r["run_date"].date()} for r in share_of_voice() if r["total_questions"]]
    return _csv(["run_date", "model", "brand", "answers_mentioning", "total_questions"], rows)


def write_all(folder: Path) -> None:
    content = folder / "content"
    content.mkdir(parents=True, exist_ok=True)
    (folder / "questions.csv").write_text(questions_csv(), encoding="utf8", newline="\n")
    (folder / "share_of_voice.csv").write_text(share_of_voice_csv(), encoding="utf8", newline="\n")
    drafts = query("""SELECT d.title, d.markdown FROM content_drafts d JOIN question_groups g ON g.id = d.group_id
                      WHERE d.claims_check = 'passed' ORDER BY g.score DESC, d.created_at LIMIT 3""")
    if drafts:
        for old in content.glob("draft-*.md"):
            old.unlink()
    for number, draft in enumerate(drafts, 1):
        slug = re.sub(r"[^a-z0-9]+", "-", draft["title"].lower()).strip("-")[:60]
        (content / f"draft-{number}-{slug}.md").write_text(draft["markdown"], encoding="utf8", newline="\n")

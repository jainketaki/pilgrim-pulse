"""Loads the edited drafts from backend/editorial into the database.

Run with: python -m app.editorial
Every link under "Source discussions" must be a stored post, so an edited draft cannot cite something we never collected.
"""
import re
from pathlib import Path

from .database import Database
from .services.drafts import has_medical_claim

FOLDER = Path(__file__).parents[1] / "editorial"


def load(db: Database, folder: Path = FOLDER) -> list[str]:
    titles = []
    with db.transaction() as conn:
        run = conn.execute("SELECT run_id FROM pipeline_runs WHERE status <> 'running' ORDER BY started_at DESC LIMIT 1").fetchone()
        for path in sorted(folder.glob("*.md")):
            kind, markdown = path.read_text(encoding="utf8").split("\n---\n", 1)
            kind, markdown = kind.removeprefix("format:").strip(), markdown.strip() + "\n"
            title = re.search(r"^#\s+(.+)$", markdown, re.M)[1].strip()
            links = re.findall(r"^- <(\S+)>$", markdown.split("## Source discussions")[1], re.M)
            stored = {r["canonical_url"]: r["group_id"] for r in conn.execute(
                """SELECT s.canonical_url, gs.group_id FROM signals s JOIN group_signals gs ON gs.signal_id = s.id
                   WHERE s.canonical_url = ANY(%s)""", (links,))}
            if not links or (missing := [u for u in links if u not in stored]):
                raise ValueError(f"{path.name}: links that are not stored posts: {missing if links else 'none given'}")
            article = markdown.split("## Editorial notes")[0]
            if has_medical_claim(article):
                raise ValueError(f"{path.name}: contains wording that sounds like a medical claim")
            values = (kind, title, markdown, links)
            # The first link decides which question group the draft belongs to.
            group = stored[links[0]]
            if not conn.execute("""UPDATE content_drafts SET format = %s, title = %s, markdown = %s, evidence_links = %s
                                   WHERE origin = 'edited' AND question_group_id = %s""", (*values, group)).rowcount:
                conn.execute("""INSERT INTO content_drafts (format, title, markdown, evidence_links, question_group_id, run_id, origin)
                                VALUES (%s,%s,%s,%s,%s,%s,'edited')""", (*values, group, run["run_id"]))
            titles.append(title)
    return titles


if __name__ == "__main__":
    from .config import get_settings
    from .database.migrate import migrate

    database = Database(get_settings().database_url.get_secret_value())
    try:
        migrate(database)
        print("\n".join(load(database)))
    finally:
        database.close()

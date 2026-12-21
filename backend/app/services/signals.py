"""Stores collected posts without duplicates, and removes posts that should no longer be kept."""
import hashlib

from psycopg.types.json import Jsonb

from ..database import Database
from ..providers import youtube
from ..providers.base import RawSignal
from .text import is_relevant


def content_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.lower().split()).encode()).hexdigest()


def store(db: Database, signals: list[RawSignal]) -> int:
    """Inserts unseen posts, refreshes known ones, and returns how many were new."""
    inserted = 0
    with db.transaction() as conn:
        for s in signals:
            row = conn.execute(
                """INSERT INTO signals (source, external_id, canonical_url, question_text, normalized_text,
                                        published_at, provenance, content_hash)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (source, external_id) DO UPDATE SET question_text = excluded.question_text,
                     normalized_text = excluded.normalized_text, content_hash = excluded.content_hash,
                     provenance = excluded.provenance, refreshed_at = now()
                   RETURNING (xmax = 0) AS is_new""",
                (s.source, s.external_id, s.url, s.question, s.text, s.published_at, Jsonb(s.provenance),
                 content_hash(s.text))).fetchone()
            inserted += row["is_new"]
    return inserted


def prune_off_topic(db: Database) -> None:
    """Applies today's topic filter to stored posts, so a better filter also cleans old data."""
    rows = db.query("SELECT id, source, question_text, normalized_text FROM signals")
    bad = [r["id"] for r in rows
           if not is_relevant(r["normalized_text"] if r["source"] == "youtube" else r["question_text"])]
    with db.transaction() as conn:
        conn.execute("DELETE FROM signals WHERE id = ANY(%s::uuid[])", (bad,))


def expire_youtube(db: Database, key: str) -> None:
    """Keeps to YouTube's 30-day limit: re-check comments not seen recently, delete what is gone."""
    try:
        if key:
            rows = db.query("""SELECT external_id FROM signals
                               WHERE source = 'youtube' AND refreshed_at < now() - interval '20 days'""")
            ids = [r["external_id"] for r in rows]
            alive = youtube.existing_ids(key, ids)
            with db.transaction() as conn:
                conn.execute("UPDATE signals SET refreshed_at = now() WHERE source = 'youtube' AND external_id = ANY(%s)",
                             (list(alive),))
                conn.execute("DELETE FROM signals WHERE source = 'youtube' AND external_id = ANY(%s)",
                             (list(set(ids) - alive),))
    finally:
        with db.transaction() as conn:
            conn.execute("DELETE FROM signals WHERE source = 'youtube' AND refreshed_at < now() - interval '30 days'")

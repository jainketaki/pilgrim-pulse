"""Asks every model the same fixed questions and records which brands each answer names."""
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from psycopg.types.json import Jsonb

from ..database import Database
from ..providers.http import ExternalError
from .brands import analyse

log = logging.getLogger(__name__)


def benchmark(db: Database) -> list[dict]:
    return db.query("SELECT question_id, question_text, version FROM benchmark_questions WHERE active ORDER BY question_id")


def _measure_model(db: Database, run_id, model: str, ask, questions: list[dict], pause: float, deadline: float) -> dict:
    result = {"ok": 0, "failed": 0, "skipped": 0}
    for number, item in enumerate(questions):
        if time.monotonic() + (pause if number else 0) >= deadline:
            result["skipped"] = len(questions) - number
            break
        if number:
            time.sleep(pause)
        answer, error, started = None, None, time.perf_counter()
        try:
            answer = ask(item["question_text"])
        except ExternalError as exc:
            error = str(exc)
        latency = round((time.perf_counter() - started) * 1000)
        # The answer and its brand results are saved together or not at all.
        with db.transaction() as conn:
            answer_id = conn.execute(
                """INSERT INTO ai_answers (run_id, model, question_id, raw_answer, status, error, latency_ms, citations)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING answer_id""",
                (run_id, model, item["question_id"], answer.text if answer else None, "ok" if answer else "failed",
                 error, latency, Jsonb(answer.citations if answer else []))).fetchone()["answer_id"]
            if answer:
                with conn.cursor() as cursor:
                    cursor.executemany(
                        "INSERT INTO brand_mentions (answer_id, brand, mentioned, recommended, context) VALUES (%s,%s,%s,%s,%s)",
                        [(answer_id, m.brand, m.mentioned, m.recommended, m.context) for m in analyse(answer.text)])
        result["ok" if answer else "failed"] += 1
        if error:
            log.warning("ai answer failed", extra={"run_id": run_id, "model": model, "question_id": item["question_id"],
                                                   "error": error})
    return result


def measure(db: Database, run_id, models: dict, pause: float, deadline: float) -> dict[str, dict]:
    """Returns ok, failed and skipped counts per model. Models run side by side."""
    questions = benchmark(db)
    if not models:
        return {}
    with ThreadPoolExecutor(len(models)) as pool:
        jobs = {}
        for name, ask in models.items():
            own_pause, limit = getattr(ask, "pause", None), getattr(ask, "max_questions", None)
            jobs[name] = pool.submit(_measure_model, db, run_id, name, ask, questions[:limit],
                                     pause if own_pause is None else own_pause, deadline)
        return {name: job.result() for name, job in jobs.items()}


def share_of_voice(db: Database, model: str | None = None, version: int | None = None) -> list[dict]:
    """Oldest run first. Failed calls are reported separately and never counted as 'brand not mentioned'."""
    return db.query(
        """WITH answers AS (
             SELECT a.*, q.version, r.started_at FROM ai_answers a
             JOIN benchmark_questions q USING (question_id) JOIN pipeline_runs r USING (run_id)
             WHERE r.status <> 'running' AND (%(model)s::text IS NULL OR a.model = %(model)s)
               AND (%(version)s::int IS NULL OR q.version = %(version)s)
           ), totals AS (
             SELECT run_id, model, version, started_at, count(*) FILTER (WHERE status = 'ok') AS total_questions,
                    count(*) FILTER (WHERE status = 'failed') AS failed_questions
             FROM answers GROUP BY run_id, model, version, started_at
           )
           SELECT t.run_id, t.started_at AS run_at, t.model, t.version AS benchmark_version, m.brand,
                  count(*) FILTER (WHERE m.mentioned) AS answers_mentioning,
                  count(*) FILTER (WHERE m.recommended) AS answers_recommending,
                  t.total_questions, t.failed_questions
           FROM totals t JOIN answers a USING (run_id, model, version) JOIN brand_mentions m USING (answer_id)
           GROUP BY t.run_id, t.started_at, t.model, t.version, m.brand, t.total_questions, t.failed_questions
           ORDER BY t.started_at, t.model, m.brand""", {"model": model, "version": version})


def cited_sources(db: Database) -> list[dict]:
    """Websites used most. Google returns redirect links, so for those the title, which is the domain, is used."""
    return db.query(
        r"""SELECT CASE WHEN c->>'url' LIKE 'https://vertexaisearch.cloud.google.com/%%' AND c->>'title' <> '' THEN lower(c->>'title')
                  ELSE regexp_replace(lower(c->>'url'), '^https?://(www\.)?([^/]+).*$', '\2') END AS source, count(DISTINCT answer_id)::int AS answers_citing
           FROM ai_answers, jsonb_array_elements(citations) AS c GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 20""")

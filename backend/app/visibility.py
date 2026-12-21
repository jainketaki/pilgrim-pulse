"""Asks every model the same fixed questions and records which brands each answer names."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .brands import BRANDS, find_brands
from .db import get_pool, query
from .http import ExternalError

BENCHMARK = json.loads(Path(__file__).with_name("benchmark.json").read_text(encoding="utf8"))


def _measure_model(run_id, model: str, ask, pause: float) -> int:
    failures = 0
    for number, item in enumerate(BENCHMARK["questions"]):
        if number:
            time.sleep(pause)
        answer, error = None, None
        try:
            answer = ask(item["question"])
        except ExternalError as exc:
            failures, error = failures + 1, str(exc)
        with get_pool().connection() as conn:
            conn.execute(
                """INSERT INTO ai_answers (run_id, model, benchmark_version, question_id, question, answer,
                     brands_mentioned, cited_urls, cited_domains, status, error)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (run_id, model, BENCHMARK["version"], item["id"], item["question"],
                 answer.text if answer else None, find_brands(answer.text) if answer else [],
                 answer.urls if answer else [], answer.domains if answer else [],
                 "ok" if answer else "failed", error))
    return failures


def measure(run_id, models: dict, pause: float) -> dict[str, int]:
    """Returns the number of failed questions per model. Models run side by side."""
    if not models:
        return {}
    with ThreadPoolExecutor(len(models)) as pool:
        jobs = {name: pool.submit(_measure_model, run_id, name, ask, pause) for name, ask in models.items()}
        return {name: job.result() for name, job in jobs.items()}


def share_of_voice(model: str | None = None, version: str | None = None) -> list[dict]:
    """Failed calls are reported separately and never counted as 'brand not mentioned'."""
    return query(
        """SELECT a.run_id, r.started_at AS run_date, a.model, a.benchmark_version, b.brand,
                  count(*) FILTER (WHERE a.status='ok' AND b.brand = ANY(a.brands_mentioned)) AS answers_mentioning,
                  count(*) FILTER (WHERE a.status='ok') AS total_questions,
                  count(*) FILTER (WHERE a.status='failed') AS failed_questions
           FROM ai_answers a JOIN runs r ON r.id = a.run_id
           CROSS JOIN unnest(%s::text[]) WITH ORDINALITY AS b(brand, n)
           WHERE (%s::text IS NULL OR a.model = %s) AND (%s::text IS NULL OR a.benchmark_version = %s)
             AND r.status <> 'running'
           GROUP BY a.run_id, r.started_at, a.model, a.benchmark_version, b.brand, b.n
           ORDER BY r.started_at, a.model, b.n""",
        (list(BRANDS), model, model, version, version))

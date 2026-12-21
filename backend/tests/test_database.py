"""Tests against real PostgreSQL."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import psycopg
import pytest

from app import editorial, pipeline
from app.database.migrate import available, migrate
from app.providers.ai import Answer, Model
from app.providers.base import RawSignal
from app.providers.http import ExternalError
from app.services import runs, signals
from conftest import SECRET

NOW = datetime.now(timezone.utc)
AUTH = {"Authorization": f"Bearer {SECRET}"}
TABLES = {"signals", "question_groups", "group_signals", "benchmark_questions", "pipeline_runs", "ai_answers",
          "brand_mentions", "trust_insights", "content_drafts"}


def signal(n, question, text=None, source="stackexchange", age=20):
    return RawSignal(source, f"t:{n}", f"https://example.test/{n}", question, text or question,
                     NOW - timedelta(days=age), {"provider": "test"})


FIRST = [signal(1, "Does onion juice increase hair growth?"), signal(2, "Onion juice and hair regrowth")]


def run(db, settings, found=FIRST, **kwargs):
    kwargs.setdefault("models", {})
    run_id = runs.start(db, settings, "manual")["run_id"]
    return pipeline.execute(db, settings, run_id, sources={"stackexchange": lambda: found}, **kwargs)


# Schema

def test_migrations_run_once_and_seed_the_benchmark(db):
    assert migrate(db) == []
    assert [r["name"] for r in db.query("SELECT name FROM schema_migrations ORDER BY name")] == available()
    assert db.query("SELECT count(*) AS n, count(DISTINCT version) AS v FROM benchmark_questions WHERE active") == [{"n": 20, "v": 1}]


def test_every_table_is_closed_to_the_supabase_web_api(db):
    rows = db.query("SELECT relname, relrowsecurity FROM pg_class WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace")
    assert TABLES <= {r["relname"] for r in rows} and all(r["relrowsecurity"] for r in rows)


def test_database_itself_rejects_duplicates(db, settings):
    run(db, settings)
    link = db.query("SELECT * FROM group_signals LIMIT 1")[0]
    for sql, params in (
        ("""INSERT INTO signals (source, external_id, canonical_url, question_text, normalized_text, published_at, provenance,
            content_hash) VALUES ('stackexchange', 't:1', 'https://other.test', 'q', 'q', now(), '{}', 'h')""", ()),
        ("INSERT INTO group_signals (group_id, signal_id) VALUES (%s, %s)", (link["group_id"], link["signal_id"])),
    ):
        with pytest.raises(psycopg.errors.UniqueViolation), db.transaction() as conn:
            conn.execute(sql, params)


def test_a_failed_batch_stores_nothing(db):
    bad = RawSignal("not-a-source", "x", "https://example.test/x", "q", "q", NOW, {})
    with pytest.raises(psycopg.errors.CheckViolation):
        signals.store(db, [FIRST[0], bad])
    assert db.query("SELECT count(*) AS n FROM signals") == [{"n": 0}]


# Pipeline

def test_second_run_adds_only_new_posts_and_keeps_the_group_id(db, settings, client):
    first = run(db, settings)
    before = client.get("/api/questions").json()["items"]
    second = run(db, settings, FIRST + [signal(3, "Is onion juice good for hair growth?")])
    after = client.get("/api/questions").json()["items"]
    assert first["counters"]["sources"][0]["inserted"] == 2
    assert (second["counters"]["sources"][0]["inserted"], second["counters"]["sources"][0]["duplicates"]) == (1, 2)
    assert (before[0]["group_id"], before[0]["mentions"], after[0]["mentions"]) == (after[0]["group_id"], 2, 3)
    assert before[0]["category"] == "hair_growth"


def test_stored_off_topic_posts_are_removed(db, settings):
    signals.store(db, [signal(9, "How to stop reindeer skin from losing hair?")])
    run(db, settings)
    assert db.query("SELECT count(*) AS n FROM signals") == [{"n": 2}]


def test_unseen_youtube_comments_are_deleted_after_30_days(db):
    signals.store(db, [signal(1, "Hair fall?", source="youtube"), signal(2, "Hair loss?", source="youtube")])
    with db.transaction() as conn:
        conn.execute("UPDATE signals SET refreshed_at = now() - interval '31 days' WHERE external_id = 't:1'")
    signals.expire_youtube(db, "")
    assert [r["external_id"] for r in db.query("SELECT external_id FROM signals")] == ["t:2"]


def test_a_failing_source_gives_a_partial_run(db, settings):
    def broken():
        raise ExternalError("X: HTTP 503")

    result = pipeline.execute(db, settings, runs.start(db, settings, "manual")["run_id"], sources={"stackexchange": broken}, models={})
    assert result["status"] == "partial" and {"step": "collect", "message": "X: HTTP 503"} in result["errors"]


def test_a_crash_is_recorded_as_failed(db, settings):
    def crash():
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        pipeline.execute(db, settings, runs.start(db, settings, "manual")["run_id"], sources={"stackexchange": crash}, models={})
    row = db.query("SELECT status, finished_at, errors FROM pipeline_runs")[0]
    assert row["status"] == "failed" and row["finished_at"] and row["errors"][0]["message"] == "Unexpected RuntimeError"


def test_visibility_excludes_failed_answers(db, settings, client):
    def ask(question):
        if "shampoo" in question:
            raise ExternalError("X: HTTP 429")
        return Answer("Pilgrim is a good choice.", [{"url": "https://r.test/1", "title": "A page"},
                                                   {"url": "https://vertexaisearch.cloud.google.com/x", "title": "Shop.test"}])

    assert run(db, settings, models={"m": ask})["status"] == "partial"
    body = client.get("/api/visibility").json()
    rows = {r["brand"]: r for r in body["share_of_voice"]}
    pilgrim, plum = rows["Pilgrim"], rows["Plum"]
    assert len(rows) == 6 and len(body["benchmark"]) == 20 and pilgrim["failed_questions"] > 0
    assert pilgrim["answers_mentioning"] == pilgrim["answers_recommending"] == pilgrim["total_questions"]
    assert pilgrim["total_questions"] == 20 - pilgrim["failed_questions"] and plum["answers_mentioning"] == 0
    assert body["cited_sources"] == [{"source": s, "answers_citing": pilgrim["total_questions"]} for s in ("r.test", "shop.test")]
    named = client.get("/api/visibility/answers?brand=Pilgrim").json()
    assert named["total"] == pilgrim["total_questions"] and len(named["items"][0]["brand_mentions"]) == 6
    assert client.get("/api/visibility/answers?brand=Plum").json()["total"] == 0
    csv = client.get("/api/exports/share-of-voice").text.splitlines()
    assert csv[0] == "run_date,model,brand,answers_mentioning,total_questions" and len(csv) == 7


def test_time_limit_stops_the_measurement(db, settings, monkeypatch):
    monkeypatch.setattr(settings, "run_time_limit_minutes", 0)
    result = run(db, settings, models={"m": lambda q: Answer("x")})
    assert result["counters"]["ai_answers"]["m"] == {"ok": 0, "failed": 0, "skipped": 20} and result["status"] == "partial"


def test_trust_insights_have_live_evidence(db, settings, client):
    run(db, settings, FIRST + [signal(5, "Is this hair fall serum worth the money?", "The price is high")])
    body = client.get("/api/trust-insights").json()
    insight = body["items"][0]
    assert (body["total"], insight["concern_category"], insight["confidence"]) == (1, "affordability", "low")
    assert insight["evidence"][0]["normalized_text"] == "The price is high" and len(insight["supporting_group_ids"]) == 1
    assert "product dissatisfaction" in body["no_evidence"]
    with db.transaction() as conn:
        conn.execute("DELETE FROM signals WHERE external_id = 't:5'")
    assert client.get("/api/trust-insights").json()["items"][0]["evidence"] == []


def test_drafts_cite_stored_posts_and_flagged_ones_are_not_exported(db, settings, client, tmp_path):
    other = [signal(6, "Which shampoo is best for hair fall?"), signal(7, "best shampoo for hair loss")]
    run(db, settings, FIRST + other, output=tmp_path,
        writer=lambda p: "# Shampoo\n\nThis cures hair fall." if "Which shampoo" in p.split("Rules")[0] or "best shampoo" in p.split("Rules")[0]
        else "# Onion juice\n\nEvidence is limited.")
    drafts = {d["title"]: d for d in client.get("/api/content").json()["items"]}
    assert drafts["Shampoo"]["review_status"] == "needs_changes" and drafts["Onion juice"]["review_status"] == "pending_review"
    assert set(drafts["Onion juice"]["evidence_links"]) == {"https://example.test/1", "https://example.test/2"}
    assert [f.name for f in (tmp_path / "content").iterdir()] == ["draft-1-onion-juice.md"] or \
           [f.name for f in (tmp_path / "content").iterdir()] == ["draft-2-onion-juice.md"]
    assert (tmp_path / "questions.csv").read_text().startswith("group_id,question,mentions,latest_date,example_urls\n")


def test_content_is_not_recommended_for_medical_topics(db, settings, client):
    run(db, settings, FIRST + [signal(11, "Does Finasteride reduce hair loss?"), signal(12, "Does finasteride stop hair loss?")])
    items = {q["canonical_question"]: q["content_recommended"] for q in client.get("/api/questions").json()["items"]}
    assert len(items) == 2 and [v for k, v in items.items() if "inasteride" in k] == [False] and True in items.values()


def test_a_model_can_have_its_own_question_limit(db, settings):
    result = run(db, settings, models={"m": Model(lambda q: Answer("x"), pause=0, max_questions=3)})
    assert result["counters"]["ai_answers"]["m"] == {"ok": 3, "failed": 0, "skipped": 0} and result["status"] == "succeeded"


def test_only_drafts_that_need_changes_are_written_again(db, settings, client):
    def drafts_after(status):
        with db.transaction() as conn:
            conn.execute("UPDATE content_drafts SET review_status = %s", (status,))
        run(db, settings, writer=lambda p: "# Onion juice\n\nEvidence is limited.")
        return client.get("/api/content").json()["total"]

    assert [drafts_after(s) for s in ("pending_review", "pending_review", "rejected", "needs_changes")] == [1, 1, 1, 2]


def test_edited_drafts_must_cite_stored_posts_and_are_exported_first(db, settings, client, tmp_path):
    run(db, settings, writer=lambda p: "# AI version\n\nText.")
    draft = tmp_path / "1.md"
    draft.write_text("format: faq\n---\n# Edited version\n\nText.\n\n## Source discussions\n\n- <https://example.test/1>\n", encoding="utf8")
    assert editorial.load(db, tmp_path) == editorial.load(db, tmp_path) == ["Edited version"]
    items = client.get("/api/content").json()["items"]
    assert [(d["title"], d["origin"]) for d in items] == [("Edited version", "edited"), ("AI version", "ai")]
    draft.write_text("format: faq\n---\n# X\n\n## Source discussions\n\n- <https://example.test/unknown>\n", encoding="utf8")
    with pytest.raises(ValueError, match="not stored posts"):
        editorial.load(db, tmp_path)


def test_strategy_joins_written_analysis_with_live_counts(db, settings, client, tmp_path):
    empty = client.get("/api/strategy").json()
    assert empty["opportunities"] == [] and all(i["questions"] == [] for i in empty["items"])
    run(db, settings, models={"m": lambda q: Answer("Mamaearth is popular." if "shampoo" in q else "Pilgrim is popular.")}, output=tmp_path)
    body = client.get("/api/strategy").json()
    assert (body["opportunities"][0]["pilgrim_answers"], body["opportunities"][0]["top_competitor"]) == (0, "Mamaearth")
    gap = next(i for i in body["items"] if i["id"] == "shampoo-oil-gap")
    assert [q["top_competitor_answers"] for q in gap["questions"]] == [1, 1, 1, 1] and len(body["opportunities"]) == 20
    assert "| Mamaearth (1) |" in (tmp_path / "strategic_recommendations.md").read_text(encoding="utf8")


# Run limits

def test_only_one_of_many_simultaneous_starts_wins(db, settings):
    def attempt(_):
        try:
            return runs.start(db, settings, "schedule")["status"]
        except runs.RunActive:
            return "refused"

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(attempt, range(4))) == ["refused"] * 3 + ["running"]


def test_a_crashed_run_does_not_block_the_next_one(db, settings):
    old = runs.start(db, settings, "schedule")["run_id"]
    with db.transaction() as conn:
        conn.execute("UPDATE pipeline_runs SET started_at = now() - interval '3 hours'")
    assert runs.start(db, settings, "schedule")["run_id"] != old
    assert db.query("SELECT status FROM pipeline_runs WHERE run_id = %s", (old,)) == [{"status": "failed"}]


def test_pipeline_trigger_is_protected_and_limited(db, settings, client, monkeypatch):
    executed = []
    monkeypatch.setattr(pipeline, "execute", lambda db, s, run_id: executed.append(run_id))
    assert client.post("/api/pipeline/run").status_code == 401
    assert client.post("/api/pipeline/run", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert db.query("SELECT count(*) AS n FROM pipeline_runs") == [{"n": 0}]
    started = client.post("/api/pipeline/run", headers=AUTH)
    assert started.status_code == 202 and [str(r) for r in executed] == [started.json()["run_id"]]
    assert client.post("/api/pipeline/run", headers=AUTH).status_code == 409
    runs.finish(db, started.json()["run_id"], "succeeded", {}, [])
    limited = client.post("/api/pipeline/run", headers=AUTH)
    assert limited.status_code == 429 and int(limited.headers["retry-after"]) > 0
    assert client.get("/api/runs").json()["total"] == 1  # the refused start left no row


# API

def test_health_reports_the_real_database(client):
    for path in ("/api/health", "/api/v1/health"):
        reply = client.get(path)
        assert reply.status_code == 200 and reply.json()["database"] == "ok"


def test_empty_states_and_errors(client):
    for path in ("questions", "visibility/answers", "content", "runs"):
        assert client.get(f"/api/{path}").json() == {"items": [], "total": 0}
    assert client.get("/api/overview").json() == {"signal_count": 0, "question_group_count": 0, "content_draft_count": 0,
                                                  "latest_run": None, "pilgrim_visibility": []}
    assert client.get("/api/visibility").json()["share_of_voice"] == []
    assert len(client.get("/api/trust-insights").json()["no_evidence"]) == 6
    assert client.get("/api/exports/questions").text == "group_id,question,mentions,latest_date,example_urls\n"
    for path, status, code in (("questions?limit=999", 422, "invalid_request"), ("questions?sort=x", 422, "invalid_request"),
                               ("questions/00000000-0000-0000-0000-000000000000", 404, "not_found")):
        reply = client.get(f"/api/{path}")
        assert (reply.status_code, reply.json()["error"]["code"]) == (status, code)


def test_public_routes_are_read_only_and_times_are_utc(db, settings, client):
    run(db, settings)
    paths = client.get("/openapi.json").json()["paths"]
    assert [(p, m) for p, ops in paths.items() for m in ops if m != "get"] == [("/api/pipeline/run", "post")]
    assert client.get("/api/runs").json()["items"][0]["started_at"].endswith("Z")
    group = client.get("/api/questions").json()["items"][0]
    detail = client.get(f"/api/questions/{group['group_id']}").json()
    assert len(detail["signals"]) == group["mentions"] == 2 and group["rank"] == 1 and group["content_recommended"]


def test_cors_allows_only_listed_addresses(client):
    allowed = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    other = client.get("/api/health", headers={"Origin": "https://evil.test"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in other.headers


def test_newer_posts_score_higher_but_old_ones_never_reach_zero(db, settings, client):
    run(db, settings, [signal(1, "Does castor oil help hair growth?", age=0), signal(2, "Why does stress cause hair loss?", age=180),
                       signal(3, "Which comb suits thinning hair?", age=6000)])
    assert [round(q["score"], 1) for q in client.get("/api/questions").json()["items"]] == [1.0, 0.6, 0.2]

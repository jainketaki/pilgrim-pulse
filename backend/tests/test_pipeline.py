from datetime import datetime, timezone

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import main, pipeline
from app.ai import Answer
from app.db import query
from app.drafts import has_medical_claim
from app.http import ExternalError
from app.sources.base import RawSignal

DAY = datetime(2026, 12, 1, tzinfo=timezone.utc)


def signal(n, question):
    return RawSignal("stackexchange", f"t:{n}", f"https://example.test/{n}", question, question, DAY)


FIRST = [signal(1, "Does onion juice increase hair growth?"), signal(2, "Onion juice and hair regrowth")]


def run(settings, signals, **kwargs):
    kwargs.setdefault("models", {})
    run_id = pipeline.start_run("manual")["id"]
    return pipeline.execute(run_id, settings, sources={"stackexchange": lambda: signals}, **kwargs)


@pytest.fixture
def client(settings, monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    return TestClient(main.app)


def test_second_run_adds_only_new_signals_and_keeps_group_id(settings):
    first = run(settings, FIRST)
    group = query("SELECT id FROM question_groups")
    second = run(settings, FIRST + [signal(3, "Is onion juice good for hair growth?")])
    assert first["sources"][0]["inserted"] == 2
    assert (second["sources"][0]["inserted"], second["sources"][0]["duplicates"]) == (1, 2)
    assert query("SELECT id, mentions FROM question_groups") == [{"id": group[0]["id"], "mentions": 3}]


def test_failed_answers_are_not_counted_as_absent(settings, client):
    def ask(question):
        if "shampoo" in question:
            raise ExternalError("X: HTTP 429")
        return Answer("Try Pilgrim or Minimalist.", ["https://r.test/1"], ["discoverpilgrim.com"])

    result = run(settings, FIRST, models={"m": ask})
    row = next(r for r in client.get("/api/v1/share-of-voice").json()["items"] if r["brand"] == "Pilgrim")
    assert row["answers_mentioning"] == row["total_questions"] == 20 - row["failed_questions"]
    assert row["failed_questions"] > 0 and result["status"] == "partial"
    assert client.get("/api/v1/citations").json()["items"][0]["is_brand_site"] is True


def test_stored_off_topic_posts_are_removed(settings):
    pipeline.store([signal(9, "How to stop reindeer skin from losing hair?")])
    run(settings, FIRST)
    assert query("SELECT count(*) AS n FROM signals")[0]["n"] == 2


def test_a_failing_source_makes_the_run_partial(settings):
    def broken():
        raise ExternalError("X: HTTP 503")

    result = pipeline.execute(pipeline.start_run("manual")["id"], settings, sources={"stackexchange": broken}, models={})
    assert result["status"] == "partial" and result["sources"][0]["status"] == "failed"


def test_drafts_cite_stored_sources_and_export(settings, tmp_path):
    run(settings, FIRST, writer=lambda prompt: "# Onion juice\n\nEvidence is limited.", output=tmp_path)
    draft = query("SELECT * FROM content_drafts")
    assert len(draft) == 1 and draft[0]["claims_check"] == "passed"
    assert set(draft[0]["source_urls"]) == {"https://example.test/1", "https://example.test/2"}
    assert (tmp_path / "questions.csv").read_text().startswith("group_id,question,mentions,latest_date,example_urls\n")
    assert (tmp_path / "share_of_voice.csv").read_text() == "run_date,model,brand,answers_mentioning,total_questions\n"
    assert len(list((tmp_path / "content").glob("*.md"))) == 1


@pytest.mark.parametrize("text,bad", [("This cures hair fall", True), ("It regrows hair", True),
                                      ("prevents hair loss", True), ("Supports a healthy scalp", False)])
def test_medical_claims(text, bad):
    assert has_medical_claim(text) is bad


def test_only_one_active_run(settings):
    pipeline.start_run("manual")
    with pytest.raises(psycopg.errors.UniqueViolation):
        pipeline.start_run("manual")


def test_api_empty_states_and_errors(client):
    for path in ("question-groups", "share-of-voice", "ai-answers", "citations", "content-drafts", "runs"):
        assert client.get(f"/api/v1/{path}").json() == {"items": [], "total": 0}
    assert client.get("/api/v1/overview").json()["latest_run"] is None
    assert all(i["evidence_status"] == "none" for i in client.get("/api/v1/trust-insights").json()["items"])
    assert client.get("/api/v1/question-groups?limit=999").json()["error"]["code"] == "invalid_request"
    missing = client.get("/api/v1/question-groups/00000000-0000-0000-0000-000000000000")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "not_found"
    assert client.post("/api/v1/runs").status_code == 401


def test_group_detail_returns_its_evidence(settings, client):
    run(settings, FIRST)
    group = client.get("/api/v1/question-groups").json()["items"][0]
    assert len(client.get(f"/api/v1/question-groups/{group['id']}").json()["signals"]) == group["mentions"] == 2


def test_list_order_matches_the_stated_rank_when_scores_tie(settings, client):
    words = ["zinc", "Biotin", "castor", "Keratin"]
    run(settings, [signal(f"{w}{i}", f"Is {w} linked to hair loss?") for w in words for i in (1, 2)])
    items = client.get("/api/v1/question-groups").json()["items"]
    ranks = [int(g["recommendation_reason"].split("#")[1].split(":")[0]) for g in items]
    assert len(items) == 4 and ranks == [1, 2, 3, 4]

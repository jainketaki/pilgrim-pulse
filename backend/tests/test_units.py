"""Fast tests that need no database."""
import json
import logging
import re

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api import create_app
from app.database import Database
from app.logs import JsonFormatter
from app.providers import stackexchange, youtube
from app.providers.http import ExternalError, request_json
from app.services.brands import BRANDS, analyse
from app.pipeline import collectors
from app.providers.ai import searched_pages
from app.services.drafts import has_medical_claim, write_checked
from app.services.grouping import detect_intent, group_questions, is_near_duplicate
from app.services.trust import CONCERNS
from app.services.text import extract_question, is_relevant
from conftest import make_settings, with_database


def mentioned(text):
    return [m.brand for m in analyse(text) if m.mentioned]


@pytest.mark.parametrize("text,expected", [
    ("Try Pilgrim's Redensyl serum", ["Pilgrim"]),
    ("Pilgrim Fathers landed in 1620", []),
    ("Keep a minimalist routine", []),
    ("Minimalist routine works", []),
    ("Minimalist Hair Growth Actives 18%", ["Minimalist"]),
    ("Mama Earth onion oil and mamaearth shampoo", ["Mamaearth"]),
    ("The Derma Co. and Plum", ["The Derma Co", "Plum"]),
    ("Plum oil is moisturising", []),
    ("Wow, that is great", []),
    ("WOW Skin Science onion shampoo", ["WOW Skin Science"]),
    ("", []),
])
def test_brand_mentions(text, expected):
    assert mentioned(text) == expected


def test_recommendation_needs_praise_without_criticism():
    result = {m.brand: m for m in analyse("Pilgrim is the best choice. Avoid Plum, it is not great.\n- Mamaearth: onion oil")}
    assert len(result) == len(BRANDS)
    assert result["Pilgrim"].recommended and result["Pilgrim"].context == "Pilgrim is the best choice."
    assert result["Plum"].mentioned and not result["Plum"].recommended
    assert result["Mamaearth"].mentioned and not result["Mamaearth"].recommended
    assert not result["Minimalist"].mentioned and result["Minimalist"].context is None


@pytest.mark.parametrize("text,expected", [
    ("what is the solution for hair fall?", True),
    ("Why am I losing my hair so fast", True),
    ("Does onion juice increase hair growth?", True),
    ("How to shave pubic hair and stop ingrown hair growth?", False),
    ("Why does noise cause cochlear hair-cell loss?", False),
    ("How to stop reindeer skin from losing hair?", False),
    ("Best laptop?", False),
])
def test_relevance(text, expected):
    assert is_relevant(text) is expected


def test_extract_question_keeps_the_persons_words():
    assert extract_question("Great video! Can I use rosemary oil daily? Thanks") == "Can I use rosemary oil daily?"
    assert extract_question("Great video!") is None


def test_grouping_merges_similar_and_is_repeatable():
    questions = ["Does onion juice increase hair growth?", "Onion juice and hair regrowth",
                 "Which shampoo is best for hair fall?", "best shampoo for hair loss"]
    first = group_questions(questions)
    assert sorted(sorted(g.members) for g in first) == [[0, 1], [2, 3]]
    assert first == group_questions(questions)
    assert all(g.question in questions for g in first)


def test_shared_word_hair_does_not_merge_different_remedies():
    assert len(group_questions(["Does garlic improve hair growth in androgenetic alopecia?", "Can Monistat improve hair growth?",
                                "Does castor oil help hair?", "Does biotin help hair?"])) == 4


def test_grouping_edge_cases():
    assert group_questions([]) == []
    assert len(group_questions(["Best shampoo for hair fall?"])) == 1
    assert len(group_questions(["how is it", "what are they"])) == 2  # only stop words
    assert len(group_questions(["how is it", "what are they", "hair fall oil"])) == 3


@pytest.mark.parametrize("question,intent", [
    ("Which shampoo is best for hair fall?", "product_choice"), ("Is minoxidil safe daily?", "safety"),
    ("Why is my hair falling?", "cause"), ("How to regrow hair?", "how_to"),
    ("Does castor oil work?", "effectiveness"), ("My hairline", "other"),
])
def test_intent(question, intent):
    assert detect_intent(question) == intent


def test_near_duplicate():
    assert is_near_duplicate("Best shampoo for hair fall?", "best shampoo for hair fall")
    assert not is_near_duplicate("Best shampoo for hair fall?", "Best oil for hair growth?")


@pytest.mark.parametrize("text,bad", [("This cures hair fall", True), ("It regrows hair", True),
                                      ("prevents hair loss", True), ("Supports a healthy scalp", False)])
def test_medical_claims(text, bad):
    assert has_medical_claim(text) is bad


def test_stackexchange_parse_filters_and_drops_author():
    base = {"link": "https://biology.stackexchange.com/questions/1/some-title", "creation_date": 1700000000,
            "owner": {"display_name": "someone"}, "content_license": "CC BY-SA 4.0"}
    found = stackexchange.parse("biology", [
        {**base, "question_id": 1, "title": "Is hair loss &amp; stress linked?", "body": "<p>Hi</p>"},
        {**base, "question_id": 2, "title": "Beard hair growth?", "body": ""}])
    assert [(s.external_id, s.question, s.text) for s in found] == [("biology:1", "Is hair loss & stress linked?", "Hi")]
    assert found[0].url == "https://biology.stackexchange.com/questions/1"
    assert found[0].provenance["license"] == "CC BY-SA 4.0" and "someone" not in repr(found)


def test_youtube_parse_links_to_the_comment():
    thread = {"snippet": {"topLevelComment": {"id": "c1", "snippet": {
        "textDisplay": "Does this serum stop hair fall?", "publishedAt": "2026-12-01T00:00:00Z"}}}}
    found = youtube.parse("v1", "title", [thread])
    assert found[0].url.endswith("v=v1&lc=c1") and found[0].provenance["video_id"] == "v1"


@pytest.mark.parametrize("status,calls_expected", [(503, 3), (400, 1)])
def test_http_retries_are_bounded_and_hide_the_url(status, calls_expected):
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(status)

    with pytest.raises(ExternalError) as error:
        request_json("GET", "https://x.test/?key=SECRET", service="X", sleep=lambda s: None,
                     client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert len(calls) == calls_expected and "SECRET" not in str(error.value)


@pytest.mark.parametrize("bad", [{"database_url": "mysql://u:hunter2@h/db"}, {"pipeline_secret": "hunter2"},
                                 {"cors_origins": "*"}, {"run_time_limit_minutes": 0}])
def test_bad_settings_are_rejected_without_leaking_values(bad):
    with pytest.raises(ValidationError) as error:
        make_settings(**bad)
    assert "hunter2" not in str(error.value)


def test_cors_origins_are_split_and_trimmed():
    assert make_settings(cors_origins="https://a.test/, https://b.test").cors_origin_list == ["https://a.test", "https://b.test"]


def test_database_url_is_required(monkeypatch):
    from app.config import Settings
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_logs_are_json_with_fields():
    record = logging.makeLogRecord({"msg": "run finished", "levelname": "INFO", "run_id": "r1"})
    entry = json.loads(JsonFormatter().format(record))
    assert entry["event"] == "run finished" and entry["run_id"] == "r1" and entry["time"].endswith("+00:00")


def test_a_dead_database_gives_503_and_never_sample_data():
    dead = Database("postgresql://nobody@127.0.0.1:1/none", timeout=0.5)
    try:
        with TestClient(create_app(make_settings(), dead)) as client:
            health = client.get("/api/health")
            assert health.status_code == 503 and health.json()["database"] == "unreachable"
            for path in ("overview", "questions", "exports/questions"):
                reply = client.get(f"/api/{path}")
                assert reply.status_code == 503 and reply.json()["error"]["code"] == "unavailable"
    finally:
        dead.close()


def test_youtube_and_reddit_stay_off_until_allowed():
    found = collectors(make_settings(youtube_api_key="a-key"))
    assert (found["youtube"], found["reddit"]) == ("disabled", "disabled")
    assert callable(collectors(make_settings(youtube_api_key="a-key", youtube_enabled=True))["youtube"])


def test_searched_pages_are_unique_web_addresses():
    page = {"url": "https://a.test/1", "title": "A", "content": ""}
    message = {"executed_tools": [{"search_results": {"results": [page, page, {"url": "javascript:x"}]}}, {"search_results": None}]}
    assert searched_pages(message) == [{"url": "https://a.test/1", "title": "A"}] and searched_pages({}) == []


def test_a_draft_with_a_claim_is_rewritten_once():
    prompts, replies = [], ["This cures hair fall.", "This supports a healthy scalp."]
    assert write_checked(lambda p: prompts.append(p) or replies[len(prompts) - 1], "Q") == replies[1]
    assert len(prompts) == 2 and "cures hair" in prompts[1]


def test_different_words_for_one_idea_are_grouped():
    groups = group_questions(["Is vitamin deficiency associated with hair loss?", "Do biotin supplements increase hair growth?",
                              "Do hats induce baldness?", "Does wearing a helmet cause hair loss?", "Onion juice and hair regrowth"])
    assert sorted(sorted(g.members) for g in groups) == [[0, 1], [2, 3], [4]]


@pytest.mark.parametrize("text,expected", [
    ("Can I add other ingredients like honey?", []), ("Are there chemicals in it?", ["ingredient transparency"]),
    ("Shampoos that are supposed to help hair grow", ["advertising credibility"]), ("Is biotin really needed?", ["advertising credibility"]),
])
def test_trust_concerns(text, expected):
    assert [name for name, c in CONCERNS.items() if re.search(c.pattern, text, re.I)] == expected


def test_test_database_address_keeps_a_linux_socket_path():
    assert with_database("postgresql://postgres:@/postgres?host=/tmp/pg/data", "x") == "postgresql://postgres:@/x?host=/tmp/pg/data"
    assert with_database("postgresql://postgres:@127.0.0.1:5432/postgres", "x") == "postgresql://postgres:@127.0.0.1:5432/x"

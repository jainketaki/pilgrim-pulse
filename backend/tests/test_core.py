from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.brands import find_brands
from app.grouping import group_questions, is_near_duplicate, score
from app.http import ExternalError, request_json
from app.sources import stackexchange, youtube
from app.text import extract_question, is_relevant

NOW = datetime(2026, 12, 21, tzinfo=timezone.utc)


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
def test_find_brands(text, expected):
    assert find_brands(text) == expected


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
    dates = [NOW] * 4
    first = group_questions(questions, dates, NOW)
    assert sorted(sorted(g.members) for g in first) == [[0, 1], [2, 3]]
    assert first == group_questions(questions, dates, NOW)
    assert all(g.question in questions for g in first)


def test_shared_word_hair_does_not_merge_different_remedies():
    questions = ["Does garlic improve hair growth in androgenetic alopecia?", "Can Monistat improve hair growth?",
                 "Does castor oil help hair?", "Does biotin help hair?"]
    assert len(group_questions(questions, [NOW] * 4, NOW)) == 4


def test_grouping_edge_cases():
    assert group_questions([], [], NOW) == []
    assert len(group_questions(["Best shampoo for hair fall?"], [NOW], NOW)) == 1
    assert len(group_questions(["how is it", "what are they", "hair fall oil"], [NOW] * 3, NOW)) == 3


def test_recent_mentions_score_higher():
    assert score([NOW], NOW) == 1
    assert score([NOW - timedelta(days=180)], NOW) == 0.6
    assert score([NOW - timedelta(days=4000)] * 2, NOW) > score([NOW - timedelta(days=4000)], NOW)


def test_near_duplicate():
    assert is_near_duplicate("Best shampoo for hair fall?", "best shampoo for hair fall")
    assert not is_near_duplicate("Best shampoo for hair fall?", "Best oil for hair growth?")


def test_stackexchange_parse_filters_and_drops_author():
    base = {"link": "https://example.test/q", "creation_date": 1700000000, "owner": {"display_name": "someone"}}
    items = [{**base, "question_id": 1, "title": "Is hair loss &amp; stress linked?", "body": "<p>Hi</p>"},
             {**base, "question_id": 2, "title": "Beard hair growth?", "body": ""}]
    found = stackexchange.parse("biology", items)
    assert [(s.external_id, s.question) for s in found] == [("biology:1", "Is hair loss & stress linked?")]
    assert "someone" not in repr(found)


def test_youtube_parse_links_to_the_comment():
    thread = {"snippet": {"topLevelComment": {"id": "c1", "snippet": {
        "textDisplay": "Does this serum stop hair fall?", "publishedAt": "2026-12-01T00:00:00Z"}}}}
    found = youtube.parse("v1", "title", [thread])
    assert found[0].url.endswith("v=v1&lc=c1")


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_http_retries_are_bounded_and_hide_the_url():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(503)

    with pytest.raises(ExternalError) as error:
        request_json("GET", "https://x.test/?key=SECRET", service="X", sleep=lambda s: None, client=_client(handler))
    assert len(calls) == 3 and "SECRET" not in str(error.value)


def test_http_does_not_retry_a_bad_request():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(400)

    with pytest.raises(ExternalError):
        request_json("GET", "https://x.test/", service="X", sleep=lambda s: None, client=_client(handler))
    assert len(calls) == 1

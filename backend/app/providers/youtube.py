"""YouTube Data API: public comments on Indian hair-care videos.

Quota: a search costs 100 units and a comment page 1; the free allowance is 10,000 a day.
YouTube policy limits storing this data to 30 days unless refreshed, so `refresh` re-reads
older comments and reports the ones that no longer exist.
"""
from datetime import datetime

from .http import ExternalError, request_json
from ..services.text import clean, extract_question, is_relevant
from .base import RawSignal

API = "https://www.googleapis.com/youtube/v3"
SEARCHES = ("hair fall control India", "best shampoo for hair fall India", "hair growth serum review India",
            "rosemary oil hair growth India", "Pilgrim hair growth serum review")


def _get(path: str, key: str, **params) -> dict:
    return request_json("GET", f"{API}/{path}", service=f"YouTube {path}", params=params,
                        headers={"X-Goog-Api-Key": key})


def parse(video_id: str, video_title: str, threads: list[dict]) -> list[RawSignal]:
    found = []
    for thread in threads:
        comment = thread["snippet"]["topLevelComment"]
        text = clean(comment["snippet"]["textDisplay"])
        question = extract_question(text)
        # The comment itself must be on topic, not merely posted under a hair video.
        if question and is_relevant(text):
            found.append(RawSignal(
                source="youtube", external_id=comment["id"],
                url=f"https://www.youtube.com/watch?v={video_id}&lc={comment['id']}",
                question=question, text=text[:500],
                published_at=datetime.fromisoformat(comment["snippet"]["publishedAt"].replace("Z", "+00:00")),
                provenance={"provider": "YouTube Data API v3", "video_id": video_id, "video_title": video_title}))
    return found


def fetch(key: str) -> list[RawSignal]:
    videos: dict[str, str] = {}
    for query in SEARCHES:
        data = _get("search", key, part="snippet", type="video", q=query, regionCode="IN",
                    relevanceLanguage="en", maxResults=10)
        videos.update({i["id"]["videoId"]: i["snippet"]["title"] for i in data.get("items", [])})
    found, failures = [], 0
    for video_id, title in videos.items():
        try:
            data = _get("commentThreads", key, part="snippet", videoId=video_id, order="time", maxResults=100)
        except ExternalError:  # usually comments are turned off for that video
            failures += 1
            continue
        found += parse(video_id, title, data.get("items", []))
    if videos and failures == len(videos):
        raise ExternalError("YouTube: comments could not be read for any video")
    return found


def existing_ids(key: str, ids: list[str]) -> set[str]:
    """Which of these stored comments are still public."""
    alive: set[str] = set()
    for start in range(0, len(ids), 50):
        data = _get("comments", key, part="id", id=",".join(ids[start:start + 50]), maxResults=50)
        alive |= {i["id"] for i in data.get("items", [])}
    return alive

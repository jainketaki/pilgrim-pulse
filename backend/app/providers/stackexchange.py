"""Stack Exchange: official, free API that works without a key."""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from .http import request_json
from ..services.text import clean, is_relevant
from .base import RawSignal

URL = "https://api.stackexchange.com/2.3/search/advanced"
SITES = ("medicalsciences", "skeptics", "lifehacks", "biology", "parenting", "fitness")
SEARCHES = {"hair": 3, "bald": 1, "hairfall": 1, "alopecia": 1, "minoxidil": 1}  # search word: most pages to read


def parse(site: str, items: list[dict]) -> list[RawSignal]:
    found = []
    for item in items:
        title = clean(item["title"])
        # The title must be on topic: bodies often mention hair only in passing.
        if is_relevant(title):
            found.append(RawSignal(
                source="stackexchange", external_id=f"{site}:{item['question_id']}", url=re.sub(r"(/questions/\d+).*", r"\1", item["link"]),
                question=title[:300], text=clean(item.get("body", ""))[:500] or title,
                published_at=datetime.fromtimestamp(item["creation_date"], timezone.utc),
                provenance={"provider": "Stack Exchange API 2.3", "site": site, "license": item.get("content_license"),
                            "views": item.get("view_count", 0)}))
    return found


def _fetch_site(site: str, key: str) -> list[RawSignal]:
    found: list[RawSignal] = []
    params = {"site": site, "sort": "creation", "order": "desc",
              "pagesize": 100, "filter": "withbody", **({"key": key} if key else {})}
    for word, pages in SEARCHES.items():
        for page in range(1, pages + 1):
            data = request_json("GET", URL, service=f"Stack Exchange ({site})", params={**params, "q": word, "page": page})
            found += parse(site, data.get("items", []))
            if data.get("backoff"):  # the API asks us to slow down
                time.sleep(min(data["backoff"], 30))
            if not data.get("has_more"):
                break
    return found


def fetch(key: str = "") -> list[RawSignal]:
    # One worker per site, so no site ever gets two requests at once.
    with ThreadPoolExecutor(len(SITES)) as pool:
        return [s for found in pool.map(lambda site: _fetch_site(site, key), SITES) for s in found]

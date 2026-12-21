"""One place for outbound HTTP: a timeout and a small number of retries."""
import time

import httpx

RETRY_STATUSES = {429, 500, 502, 503, 504}


class ExternalError(Exception):
    """An external service failed. The message never contains the URL, which may hold a key."""


def request_json(method: str, url: str, *, service: str, attempts: int = 3, timeout: float = 30,
                 sleep=time.sleep, client: httpx.Client | None = None, **kwargs) -> dict:
    own = client is None
    client = client or httpx.Client(timeout=timeout, headers={"User-Agent": "geo-research-bot/0.1"})
    problem = "no attempt made"
    try:
        for attempt in range(attempts):
            wait = 2.0 ** attempt
            try:
                response = client.request(method, url, **kwargs)
            except httpx.HTTPError as exc:
                problem = type(exc).__name__
            else:
                if response.is_success:
                    try:
                        return response.json()
                    except ValueError:
                        raise ExternalError(f"{service}: response was not JSON") from None
                problem = f"HTTP {response.status_code}"
                if response.status_code not in RETRY_STATUSES:
                    break
                retry_after = response.headers.get("retry-after", "")
                if retry_after.isdigit():
                    wait = min(int(retry_after), 30)
            if attempt < attempts - 1:
                sleep(wait)
        raise ExternalError(f"{service}: {problem}")
    finally:
        if own:
            client.close()

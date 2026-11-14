"""Thin shared HTTP helper for fetchers: identifying User-Agent, retry with backoff.

Stdlib + requests only. It never returns canned data: after the last retry it raises,
so callers fail loudly instead of padding results.
"""

from __future__ import annotations

import time

import requests

USER_AGENT = "genai-engineering-data-refresh/1.0 (+https://github.com/; research portfolio)"
RETRY_STATUSES = {429, 500, 502, 503, 504}


def get(
    url: str,
    params: dict | None = None,
    headers: dict | None = None,
    retries: int = 4,
    backoff: float = 2.0,
    timeout: float = 60.0,
    session: requests.Session | None = None,
) -> requests.Response:
    """GET with retry on network errors and 429/5xx (honours Retry-After). Raises on failure."""
    http = session or requests
    hdrs = {"User-Agent": USER_AGENT, **(headers or {})}
    last: Exception | None = None
    for attempt in range(retries + 1):
        delay = backoff * (2**attempt)
        try:
            resp = http.get(url, params=params, headers=hdrs, timeout=timeout)
            if resp.status_code not in RETRY_STATUSES:
                resp.raise_for_status()
                return resp
            retry_after = resp.headers.get("Retry-After", "")
            if retry_after.isdigit():
                delay = max(delay, float(retry_after))
            last = requests.HTTPError(f"{resp.status_code} from {url}", response=resp)
        except (requests.ConnectionError, requests.Timeout) as exc:
            last = exc
        if attempt < retries:
            time.sleep(delay)
    raise RuntimeError(f"GET {url} failed after {retries + 1} attempts: {last}") from last


def get_json(url: str, **kwargs) -> object:
    return get(url, **kwargs).json()

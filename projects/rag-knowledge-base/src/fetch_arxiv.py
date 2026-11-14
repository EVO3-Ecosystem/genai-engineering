"""Fetch current arXiv abstracts from the live public API (Atom XML).

Corpus design: the last ``--days`` days are split into one-day submittedDate
windows; for each window the newest ``--per-window`` papers across cs.CL, cs.IR,
cs.LG and cs.AI are taken. This spans several weeks instead of a 2-day snapshot.
Every record comes from export.arxiv.org. There is no other source: if fewer than
``--min-results`` unique papers arrive, the script exits 1 and leaves any existing
CSV untouched.

Usage:
    python src/fetch_arxiv.py                      # -> data/corpus.csv
    python src/fetch_arxiv.py --dry-run            # one small page, nothing written
    python src/fetch_arxiv.py --days 30 --per-window 40 --min-results 800
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

ENDPOINT = "https://export.arxiv.org/api/query"
CATEGORIES = ["cs.CL", "cs.IR", "cs.LG", "cs.AI"]
CAT_QUERY = "(" + " OR ".join(f"cat:{c}" for c in CATEGORIES) + ")"
USER_AGENT = "genai-engineering-portfolio/1.0 (research; arXiv API client; python-requests)"
PAGE_SIZE = 100
REQUEST_DELAY_S = 3.0  # arXiv API guidance: one request per ~3 seconds
COLUMNS = ["id", "title", "abstract", "categories", "published", "fetched_at"]

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "data" / "corpus.csv"


def _clean(text: str | None) -> str:
    return " ".join((text or "").split())


def strip_version(arxiv_id: str) -> str:
    return re.sub(r"v\d+$", "", arxiv_id)


def parse_feed(xml_bytes: bytes, fetched_at: str) -> list[dict]:
    """Parse an arXiv Atom response into record dicts (raises on malformed XML/API errors)."""
    root = ET.fromstring(xml_bytes)
    records = []
    for entry in root.findall("atom:entry", NS):
        entry_id = _clean(entry.findtext("atom:id", namespaces=NS))
        if "/api/errors" in entry_id:
            raise RuntimeError(f"arXiv API error: {_clean(entry.findtext('atom:summary', namespaces=NS))}")
        records.append({
            "id": strip_version(entry_id.rsplit("/abs/", 1)[-1]),
            "title": _clean(entry.findtext("atom:title", namespaces=NS)),
            "abstract": _clean(entry.findtext("atom:summary", namespaces=NS)),
            "categories": ";".join(c.get("term", "") for c in entry.findall("atom:category", NS)),
            "published": _clean(entry.findtext("atom:published", namespaces=NS)),
            "fetched_at": fetched_at,
        })
    return records


def fetch_page(session: requests.Session, query: str, start: int, n: int, retries: int = 6) -> bytes:
    params = {"search_query": query, "start": start, "max_results": n,
              "sortBy": "submittedDate", "sortOrder": "descending"}
    delay = 10.0
    last = "no attempt"
    for attempt in range(1, retries + 1):
        try:
            resp = session.get(ENDPOINT, params=params, timeout=90)
            if resp.status_code == 200:
                return resp.content
            last = f"HTTP {resp.status_code}"
            retry_after = resp.headers.get("Retry-After")
            wait = float(retry_after) if retry_after and retry_after.isdigit() else delay
        except requests.RequestException as exc:
            last = repr(exc)
            wait = delay
        print(f"  attempt {attempt}/{retries} failed ({last}); sleeping {wait:.0f}s", file=sys.stderr)
        time.sleep(wait)
        delay = min(delay * 2, 120)
    raise RuntimeError(f"arXiv request failed after {retries} attempts (start={start}): {last}")


def window_query(day_start: datetime, day_end: datetime) -> str:
    fmt = "%Y%m%d%H%M"
    return f"{CAT_QUERY} AND submittedDate:[{day_start.strftime(fmt)} TO {day_end.strftime(fmt)}]"


def fetch_all(days: int, per_window: int, max_results: int | None) -> list[dict]:
    now = datetime.now(timezone.utc)
    fetched_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    seen: dict[str, dict] = {}
    first = True
    for d in range(days):
        end = now - timedelta(days=d)
        start = end - timedelta(days=1)
        query = window_query(start, end)
        got = 0
        offset = 0
        while got < per_window:
            n = min(PAGE_SIZE, per_window - got)
            if not first:
                time.sleep(REQUEST_DELAY_S)
            first = False
            page = parse_feed(fetch_page(session, query, offset, n), fetched_at)
            for rec in page:
                seen.setdefault(rec["id"], rec)
            got += len(page)
            offset += len(page)
            if len(page) < n:
                break
        print(f"  window {start:%Y-%m-%d %H:%M} .. {end:%Y-%m-%d %H:%M}: {got} entries "
              f"(unique so far {len(seen)})", file=sys.stderr)
        if max_results and len(seen) >= max_results:
            break
    out = list(seen.values())
    return out[:max_results] if max_results else out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=56, help="how many one-day windows back from now")
    ap.add_argument("--per-window", type=int, default=50, help="newest N papers per one-day window")
    ap.add_argument("--max-results", type=int, default=None, help="overall cap on unique papers")
    ap.add_argument("--min-results", type=int, default=1500,
                    help="exit 1 if fewer unique papers than this are fetched")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--dry-run", action="store_true",
                    help="fetch one small page, print a summary, write nothing")
    args = ap.parse_args(argv)

    if args.dry_run:
        args.days, args.per_window, args.min_results = 4, min(args.per_window, 10), 1
    print(f"Querying {ENDPOINT} :: {CAT_QUERY} over {args.days} one-day windows", file=sys.stderr)
    try:
        records = fetch_all(args.days, args.per_window, args.max_results)
    except (RuntimeError, requests.RequestException, ET.ParseError) as exc:  # fail loudly, never pad
        print(f"FETCH FAILED: {exc}", file=sys.stderr)
        return 1
    if len(records) < args.min_results:
        print(f"FETCH FAILED: got {len(records)} unique papers, need >= {args.min_results}", file=sys.stderr)
        return 1

    df = pd.DataFrame(records, columns=COLUMNS)
    print(f"Fetched {len(df)} unique papers; published {df['published'].min()} .. {df['published'].max()}")
    if args.dry_run:
        print(df[["id", "published", "categories", "title"]].head(10).to_string(index=False))
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

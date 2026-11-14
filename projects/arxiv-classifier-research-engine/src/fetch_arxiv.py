"""Fetch current arXiv metadata from the live public API (Atom XML).

Every record comes from export.arxiv.org. There is no fallback data: if the API
cannot deliver at least ``--min-results`` unique papers the script exits 1 and
does not touch the existing CSV.

Sampling rule: one query per UTC day over the last ``--days`` (default 28) days ending at the newest day the API serves, using
``submittedDate:[YYYYMMDD0000 TO YYYYMMDD2359]`` in ``search_query``, with an equal quota
of papers per day (newest submissions first within the day). Default 28 days x 20 = 560.

Usage:
    python src/fetch_arxiv.py                 # 28 days x 20/day -> data/arxiv_papers.csv
    python src/fetch_arxiv.py --dry-run       # fetch one day, 10 papers, print, write nothing
    python src/fetch_arxiv.py --days 14 --per-day 30 --min-results 300
"""

from __future__ import annotations

import argparse
import sys
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

ENDPOINT = "https://export.arxiv.org/api/query"
CATEGORIES = ["cs.LG", "cs.AI", "cs.CL"]
QUERY = " OR ".join(f"cat:{c}" for c in CATEGORIES)
DEFAULT_DAYS = 28
DEFAULT_PER_DAY = 20
USER_AGENT = "genai-engineering-portfolio/1.0 (research; arXiv API client; python-requests)"
PAGE_SIZE = 100
REQUEST_DELAY_S = 3.0  # arXiv API guidance: one request per ~3 seconds
COLUMNS = ["id", "title", "authors", "abstract", "published", "updated",
           "primary_category", "categories", "fetched_at"]

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
    "os": "http://a9.com/-/spec/opensearch/1.1/",
}

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "data" / "arxiv_papers.csv"


def _clean(text: str | None) -> str:
    return " ".join((text or "").split())


def parse_feed(xml_bytes: bytes, fetched_at: str) -> list[dict]:
    """Parse an arXiv Atom response into record dicts (raises on malformed XML/API errors)."""
    root = ET.fromstring(xml_bytes)
    records = []
    for entry in root.findall("atom:entry", NS):
        entry_id = _clean(entry.findtext("atom:id", namespaces=NS))
        if "/api/errors" in entry_id:
            raise RuntimeError(f"arXiv API error: {_clean(entry.findtext('atom:summary', namespaces=NS))}")
        arxiv_id = entry_id.rsplit("/abs/", 1)[-1]
        primary = entry.find("arxiv:primary_category", NS)
        records.append({
            "id": arxiv_id,
            "title": _clean(entry.findtext("atom:title", namespaces=NS)),
            "authors": ", ".join(
                _clean(a.findtext("atom:name", namespaces=NS)) for a in entry.findall("atom:author", NS)
            ),
            "abstract": _clean(entry.findtext("atom:summary", namespaces=NS)),
            "published": _clean(entry.findtext("atom:published", namespaces=NS)),
            "updated": _clean(entry.findtext("atom:updated", namespaces=NS)),
            "primary_category": primary.get("term", "") if primary is not None else "",
            "categories": ";".join(c.get("term", "") for c in entry.findall("atom:category", NS)),
            "fetched_at": fetched_at,
        })
    return records


def day_query(day: date) -> str:
    """search_query restricting the categories to papers first submitted on `day` (UTC)."""
    return f"({QUERY}) AND submittedDate:[{day:%Y%m%d}0000 TO {day:%Y%m%d}2359]"


def recent_days(n_days: int, today: date | None = None) -> list[date]:
    """The last n_days UTC dates ending today, oldest first."""
    today = today or datetime.now(timezone.utc).date()
    return [today - timedelta(days=i) for i in range(n_days - 1, -1, -1)]


def fetch_page(session: requests.Session, search_query: str, start: int, n: int, retries: int = 6) -> bytes:
    params = {"search_query": search_query, "start": start, "max_results": n,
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
    raise RuntimeError(f"arXiv request failed after {retries} attempts ({search_query}): {last}")


def latest_submission_day(session: requests.Session) -> date:
    """UTC date of the newest paper the API currently serves (its index can lag 'today')."""
    recs = parse_feed(fetch_page(session, QUERY, 0, 1), "")
    if not recs:
        raise RuntimeError("arXiv returned no papers for the category query")
    return date.fromisoformat(recs[0]["published"][:10])


def fetch_all(n_days: int, per_day: int) -> list[dict]:
    """One request per day (equal quota), 3 s apart, over the n_days ending at the newest
    day arXiv serves; duplicates across days are dropped."""
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    days = recent_days(n_days, latest_submission_day(session))
    seen: dict[str, dict] = {}
    for i, day in enumerate(days):
        if i:
            time.sleep(REQUEST_DELAY_S)
        page = parse_feed(fetch_page(session, day_query(day), 0, per_day), fetched_at)
        print(f"  {day}: {len(page)} entries", file=sys.stderr)
        for rec in page:
            seen.setdefault(rec["id"], rec)
    return list(seen.values())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS, help="number of UTC days to window over")
    ap.add_argument("--per-day", type=int, default=DEFAULT_PER_DAY, help="equal quota of papers per day")
    ap.add_argument("--min-results", type=int, default=450,
                    help="exit 1 if fewer unique papers than this are fetched")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--dry-run", action="store_true",
                    help="fetch a single small page, print a summary, write nothing")
    args = ap.parse_args(argv)

    if args.dry_run:
        args.days, args.per_day = 1, 10
        args.min_results = 1
    print(f"Querying {ENDPOINT} :: {QUERY} over {args.days} daily windows x {args.per_day}", file=sys.stderr)
    try:
        records = fetch_all(args.days, args.per_day)
    except (RuntimeError, requests.RequestException, ET.ParseError) as exc:  # fail loudly, never pad
        print(f"FETCH FAILED: {exc}", file=sys.stderr)
        return 1
    if len(records) < args.min_results:
        print(f"FETCH FAILED: got {len(records)} unique papers, need >= {args.min_results}", file=sys.stderr)
        return 1

    df = pd.DataFrame(records, columns=COLUMNS)
    print(f"Fetched {len(df)} unique papers; published {df['published'].min()} .. {df['published'].max()}")
    if args.dry_run:
        print(df[["id", "published", "primary_category", "title"]].to_string(index=False))
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Fetch current arXiv metadata from the live public API (Atom XML).

Every record comes from export.arxiv.org. There is no fallback data: if the API
cannot deliver at least ``--min-results`` unique papers the script exits 1 and
does not touch the existing CSV.

Usage:
    python src/fetch_arxiv.py                 # ~480 newest papers -> data/arxiv_papers.csv
    python src/fetch_arxiv.py --dry-run       # fetch one small page, print, write nothing
    python src/fetch_arxiv.py --max-results 200 --min-results 150
"""

from __future__ import annotations

import argparse
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ENDPOINT = "https://export.arxiv.org/api/query"
CATEGORIES = ["cs.LG", "cs.AI", "cs.CL"]
QUERY = " OR ".join(f"cat:{c}" for c in CATEGORIES)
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


def fetch_page(session: requests.Session, start: int, n: int, retries: int = 6) -> bytes:
    params = {"search_query": QUERY, "start": start, "max_results": n,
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


def fetch_all(max_results: int) -> list[dict]:
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    seen: dict[str, dict] = {}
    start = 0
    while len(seen) < max_results:
        n = min(PAGE_SIZE, max_results - len(seen)) if start == 0 else PAGE_SIZE
        if start:
            time.sleep(REQUEST_DELAY_S)
        page = parse_feed(fetch_page(session, start, n), fetched_at)
        print(f"  start={start}: {len(page)} entries", file=sys.stderr)
        if not page:
            break
        for rec in page:
            seen.setdefault(rec["id"], rec)
        start += len(page)
        if len(page) < n:
            break
    return list(seen.values())[:max_results]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-results", type=int, default=480)
    ap.add_argument("--min-results", type=int, default=400,
                    help="exit 1 if fewer unique papers than this are fetched")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--dry-run", action="store_true",
                    help="fetch a single small page, print a summary, write nothing")
    args = ap.parse_args(argv)

    if args.dry_run:
        args.max_results = min(args.max_results, 10)
        args.min_results = 1
    print(f"Querying {ENDPOINT} :: {QUERY} (newest first)", file=sys.stderr)
    try:
        records = fetch_all(args.max_results)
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

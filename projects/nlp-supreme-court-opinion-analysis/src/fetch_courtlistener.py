"""Fetch recent SCOTUS opinion clusters and opinion text from CourtListener.

Uses the official SDK (https://github.com/freelawproject/courtlistener-api-client,
``pip install courtlistener-api-client``). The SDK reads ``COURTLISTENER_API_TOKEN``.

Rules: live API only; no fallback or placeholder records. If the token is missing or the
API fails, this script exits non-zero instead of writing data.

Usage:
    COURTLISTENER_API_TOKEN=... python src/fetch_courtlistener.py [--max-results 300]
    python src/fetch_courtlistener.py --dry-run     # validates env/config, no network
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import date, datetime, timezone

ENV_VAR = "COURTLISTENER_API_TOKEN"
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_CSV = os.path.join(PROJECT_ROOT, "data", "courtlistener_opinions.csv")
OUT_META = os.path.join(PROJECT_ROOT, "data", "courtlistener_metadata.json")
SITE = "https://www.courtlistener.com"
EXCERPT_CHARS = 1000
MAX_RETRIES = 6

FIELDS = [
    "cluster_id", "docket_number", "case_name", "date_filed", "citation",
    "judges", "precedential_status", "scdb_votes_majority", "scdb_votes_minority",
    "opinion_id", "opinion_type", "author", "per_curiam", "text_length",
    "text_excerpt", "absolute_url",
]


def _id_from_url(url_or_id):
    """CourtListener returns related objects as URLs ending in /<id>/."""
    if url_or_id is None or url_or_id == "":
        return None
    m = re.search(r"/(\d+)/?(?:\?.*)?$", str(url_or_id))
    return int(m.group(1)) if m else int(url_or_id)


def format_citation(citations):
    """Join the cluster's citation objects ({volume, reporter, page}) into strings."""
    out = []
    for c in citations or []:
        if isinstance(c, dict):
            out.append(f"{c.get('volume', '')} {c.get('reporter', '')} {c.get('page', '')}".strip())
        else:
            out.append(str(c))
    return "; ".join(out)


def opinion_text(op):
    """Best available plain text for an opinion (never invents text)."""
    for key in ("plain_text", "html_with_citations", "html", "html_lawbox", "html_columbia", "xml_harvard"):
        val = op.get(key)
        if val:
            if key != "plain_text":
                val = re.sub(r"<[^>]+>", " ", val)
            return re.sub(r"\s+", " ", val).strip()
    return ""


def build_row(cluster, opinion, docket_number):
    text = opinion_text(opinion)
    url = cluster.get("absolute_url") or ""
    return {
        "cluster_id": cluster.get("id"),
        "docket_number": docket_number or "",
        "case_name": cluster.get("case_name") or cluster.get("case_name_full") or "",
        "date_filed": cluster.get("date_filed") or "",
        "citation": format_citation(cluster.get("citations")),
        "judges": cluster.get("judges") or "",
        "precedential_status": cluster.get("precedential_status") or "",
        "scdb_votes_majority": cluster.get("scdb_votes_majority"),
        "scdb_votes_minority": cluster.get("scdb_votes_minority"),
        "opinion_id": opinion.get("id"),
        "opinion_type": opinion.get("type") or "",
        "author": opinion.get("author_str") or "",
        "per_curiam": opinion.get("per_curiam"),
        "text_length": len(text),
        "text_excerpt": text[:EXCERPT_CHARS],
        "absolute_url": SITE + url if url.startswith("/") else url,
    }


def with_backoff(fn, *args, retries=MAX_RETRIES, sleep=time.sleep, **kwargs):
    """Call fn; on HTTP 429 wait (Retry-After if given, else exponential) and retry."""
    from courtlistener.exceptions import CourtListenerAPIError

    for attempt in range(retries + 1):
        try:
            return fn(*args, **kwargs)
        except CourtListenerAPIError as e:
            if e.status_code != 429 or attempt == retries:
                raise
            wait = 2 ** attempt
            try:
                wait = float(e.response.headers.get("Retry-After", wait))
            except (AttributeError, TypeError, ValueError):
                pass
            print(f"429 rate limited; sleeping {wait:.0f}s (attempt {attempt + 1}/{retries})", file=sys.stderr)
            sleep(min(wait, 120))


def iter_clusters(client, since, sleep=time.sleep):
    """Yield SCOTUS clusters newest-first, with backoff on 429 at every page fetch."""
    it = client.clusters.list(docket__court="scotus", date_filed__gte=since, order_by="-date_filed")
    page = with_backoff(it.get_results, sleep=sleep)
    while True:
        for item in page:
            yield item
        if not with_backoff(it.has_next, sleep=sleep):
            return
        with_backoff(it.next, sleep=sleep)
        page = it.get_results()


def fetch(client, max_results=300, since=None, sleep=time.sleep, pause=0.2):
    """Return (rows, n_clusters). Deduplicates by cluster id."""
    since = since or f"{date.today().year - 3}-01-01"
    rows, seen = [], set()
    for cluster in iter_clusters(client, since, sleep=sleep):
        cid = cluster.get("id")
        if cid in seen:
            continue
        seen.add(cid)
        docket_id = _id_from_url(cluster.get("docket_id") or cluster.get("docket"))
        docket_number = ""
        if docket_id is not None:
            docket = with_backoff(client.dockets.get, docket_id, sleep=sleep)
            docket_number = docket.get("docket_number") or ""
        for sub in cluster.get("sub_opinions") or []:
            op = with_backoff(client.opinions.get, _id_from_url(sub), sleep=sleep)
            rows.append(build_row(cluster, op, docket_number))
            sleep(pause)
        if len(seen) >= max_results:
            break
    return rows, len(seen)


def save(rows, n_clusters, since, out_csv=OUT_CSV, out_meta=OUT_META):
    os.makedirs(os.path.dirname(out_csv), exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    meta = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "api": "CourtListener REST API v4 via courtlistener-api-client",
        "court": "scotus",
        "date_filed_gte": since,
        "clusters": n_clusters,
        "opinions": len(rows),
        "dedupe_key": "cluster_id",
    }
    with open(out_meta, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return meta


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--max-results", type=int, default=300, help="max clusters to fetch (default 300)")
    p.add_argument("--since", default=None, help="earliest date_filed, YYYY-MM-DD (default: Jan 1, three years ago)")
    p.add_argument("--dry-run", action="store_true", help="check configuration only; no data written")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if not os.environ.get(ENV_VAR):
        print(
            f"ERROR: {ENV_VAR} is not set. CourtListener requires an API token "
            "(https://www.courtlistener.com/help/api/rest/). Refusing to write any data.",
            file=sys.stderr,
        )
        return 1
    since = args.since or f"{date.today().year - 3}-01-01"
    if args.dry_run:
        print(f"dry-run OK: token present; would fetch up to {args.max_results} scotus clusters since {since}")
        return 0
    from courtlistener import CourtListener

    client = CourtListener()
    rows, n = fetch(client, max_results=args.max_results, since=since)
    if not rows:
        print("ERROR: CourtListener returned no SCOTUS opinions; refusing to write an empty dataset.", file=sys.stderr)
        return 1
    meta = save(rows, n, since)
    print(f"Saved {meta['opinions']} opinions from {n} clusters")
    return 0


if __name__ == "__main__":
    sys.exit(main())

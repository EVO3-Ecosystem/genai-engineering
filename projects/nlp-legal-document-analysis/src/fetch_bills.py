"""Fetch real bills for the current Congress from the Congress.gov API v3.

Records come only from the live API: the script fails loudly if the API key is
missing, the API errors, or fewer than ``min_records`` unique bills come back.

Two routes feed the same parser:
  * direct   - ``python src/fetch_bills.py`` (needs env CONGRESS_API_KEY)
  * pages    - ``python src/fetch_bills.py --from-pages p0.json p1.json ...``
               re-ingests raw ``/v3/bill`` list responses retrieved through an
               equivalent route (e.g. the USAFacts Congress.gov connector).
"""

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone

import requests

BASE_URL = "https://api.congress.gov/v3"
BILL_ENDPOINT = f"{BASE_URL}/bill"
PAGE_SIZE = 250  # Congress.gov maximum
COLUMNS = [
    "congress", "number", "type", "origin_chamber", "title",
    "latest_action_date", "latest_action_text", "update_date", "url", "fetched_at",
]
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_api_key():
    key = os.environ.get("CONGRESS_API_KEY")
    if not key:
        raise RuntimeError("CONGRESS_API_KEY is not set; refusing to fetch without a key")
    return key


def bill_key(b):
    return (str(b.get("congress", "")), str(b.get("type", "")).upper(), str(b.get("number", "")))


def dedupe_bills(bills):
    """Drop repeated bills, keeping the first occurrence of each (congress, type, number)."""
    seen = set()
    unique = []
    for b in bills:
        k = bill_key(b)
        if k in seen:
            continue
        seen.add(k)
        unique.append(b)
    return unique


def parse_bill(raw, fetched_at):
    """Map one Congress.gov list item to a CSV row."""
    action = raw.get("latestAction") or {}
    return {
        "congress": raw.get("congress", ""),
        "number": raw.get("number", ""),
        "type": raw.get("type", ""),
        "origin_chamber": raw.get("originChamber", ""),
        "title": raw.get("title", ""),
        "latest_action_date": action.get("actionDate", ""),
        "latest_action_text": action.get("text", ""),
        "update_date": raw.get("updateDate", ""),
        "url": raw.get("url", ""),
        "fetched_at": fetched_at,
    }


def parse_page(page, fetched_at):
    return [parse_bill(b, fetched_at) for b in page.get("bills", [])]


def select_bills(rows, congress, limit, min_records):
    """Keep one Congress, dedupe, newest-updated first, cap at limit; fail if short."""
    rows = [r for r in rows if str(r["congress"]) == str(congress)]
    rows = dedupe_bills(rows)
    rows.sort(key=lambda r: str(r["update_date"]), reverse=True)
    rows = rows[:limit]
    if len(rows) < min_records:
        raise RuntimeError(
            f"Only {len(rows)} unique bills for Congress {congress}, below required minimum {min_records}"
        )
    return rows


def _get(url, params, key):
    resp = requests.get(url, params=params, headers={"X-Api-Key": key}, timeout=60)
    if resp.status_code != 200:
        raise RuntimeError(f"Congress.gov returned {resp.status_code} for {url}: {resp.text[:200]}")
    return resp.json()


def current_congress(key):
    """The current Congress is the first entry of /v3/congress (reverse chronological)."""
    data = _get(f"{BASE_URL}/congress", {"format": "json", "limit": 1}, key)
    return int(data["congresses"][0]["number"])


def fetch_bills(congress=None, limit=500, min_records=400):
    """Page through /v3/bill/{congress} with offset pagination until ``limit`` unique bills."""
    key = get_api_key()
    congress = congress or current_congress(key)
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows, offset = [], 0
    while len(dedupe_bills(rows)) < limit:
        data = _get(
            f"{BILL_ENDPOINT}/{congress}",
            {"format": "json", "limit": PAGE_SIZE, "offset": offset, "sort": "updateDate+desc"},
            key,
        )
        page = parse_page(data, fetched_at)
        if not page:
            break
        rows.extend(page)
        offset += len(page)
        if not data.get("pagination", {}).get("next"):
            break
        time.sleep(1)
    return select_bills(rows, congress, limit, min_records)


def load_pages(paths, congress, limit=500, min_records=400):
    """Re-ingest raw list responses saved from the Congress.gov API (connector route)."""
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            rows.extend(parse_page(json.load(f), fetched_at))
    return select_bills(rows, congress, limit, min_records)


def save_bills(bills, filepath=None, route="direct", query=None):
    """Write CSV, data/bill_metadata.json and reports/metrics.json, all from the rows."""
    if not bills:
        raise RuntimeError("No bills to save")
    bills = dedupe_bills(bills)
    filepath = filepath or os.path.join(PROJECT_ROOT, "data", "congress_bills.csv")
    data_dir = os.path.dirname(filepath)
    os.makedirs(data_dir, exist_ok=True)
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(bills)

    type_counts, chamber_counts = {}, {}
    for b in bills:
        type_counts[b["type"]] = type_counts.get(b["type"], 0) + 1
        chamber_counts[b["origin_chamber"]] = chamber_counts.get(b["origin_chamber"], 0) + 1
    congresses = sorted({int(b["congress"]) for b in bills})
    dates = sorted(b["latest_action_date"] for b in bills if b["latest_action_date"])
    fetched_at = bills[0]["fetched_at"]
    query = query or f"/v3/bill/{congresses[-1]}?limit={PAGE_SIZE}&sort=updateDate+desc (offset pagination, newest-updated first)"

    meta = {
        "fetch_date": fetched_at,
        "api": "Congress.gov API v3",
        "url": BILL_ENDPOINT,
        "route": route,
        "total_records": len(bills),
        "congresses": congresses,
        "bill_types": type_counts,
        "chambers": chamber_counts,
    }
    with open(os.path.join(data_dir, "bill_metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    reports_dir = os.path.join(os.path.dirname(data_dir), "reports")
    os.makedirs(reports_dir, exist_ok=True)
    top_type = max(type_counts, key=type_counts.get)
    metrics = {
        "n_records": len(bills),
        "endpoint": BILL_ENDPOINT,
        "query": query,
        "fetched_at_utc": fetched_at,
        "congress": congresses[-1] if len(congresses) == 1 else congresses,
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "headline": (
            f"{len(bills)} unique bills from the {congresses[-1]}th Congress "
            f"({top_type} is the largest type at {type_counts[top_type]}); "
            f"latest actions {dates[0]} to {dates[-1]}"
        ),
    }
    with open(os.path.join(reports_dir, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(f"Saved {len(bills)} unique bills to {filepath}")
    return metrics


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=500)
    ap.add_argument("--min-records", type=int, default=400)
    ap.add_argument("--congress", type=int, default=None)
    ap.add_argument("--from-pages", nargs="+", help="raw /v3/bill list JSON files (connector route)")
    ap.add_argument("--route", default=None)
    ap.add_argument("--dry-run", action="store_true", help="fetch and report counts; write nothing")
    args = ap.parse_args(argv)
    if args.from_pages:
        if not args.congress:
            sys.exit("--congress is required with --from-pages")
        bills = load_pages(args.from_pages, args.congress, args.limit, args.min_records)
        if args.dry_run:
            print(f"dry-run OK: {len(bills)} unique bills parsed; nothing written")
            return
        save_bills(bills, route=args.route or "USAFacts Congress.gov connector (listBills)",
                   query=f"listBills limit=250 sort=updateDate desc offsets 0..{250 * (len(args.from_pages) - 1)}, "
                         f"filtered to congress={args.congress}, newest {args.limit} by updateDate")
    else:
        try:
            bills = fetch_bills(args.congress, args.limit, args.min_records)
        except RuntimeError as exc:
            sys.exit(f"ERROR: {exc}")
        if args.dry_run:
            print(f"dry-run OK: {len(bills)} unique bills fetched; nothing written")
            return
        save_bills(bills, route="direct api.congress.gov")


if __name__ == "__main__":
    main()

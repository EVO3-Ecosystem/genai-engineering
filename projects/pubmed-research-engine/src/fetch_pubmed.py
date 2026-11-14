"""Fetch a time-windowed, journal-capped PubMed sample via NCBI E-utilities (esearch + efetch XML).

Every record comes from the live API. The script fails loudly (exit 1) instead of
padding or fabricating data when too few records are returned.

Usage:
    python src/fetch_pubmed.py                  # fetch ~500 records, write CSV + metrics
    python src/fetch_pubmed.py --dry-run        # fetch and report, write nothing
    python src/fetch_pubmed.py --max-results 50
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TOOL = "genai-engineering-research"
DEFAULT_QUERY = "machine learning"
ABSTRACT_FILTER = "hasabstract"
BATCH_SIZE = 200
N_WINDOWS = 6  # 30-day windows covering the last ~6 months
OVERSAMPLE = 4  # candidates fetched per window = quota x OVERSAMPLE
JOURNAL_CAP_FRACTION = 0.05  # at most 5% of the sample from any one journal
MIN_RESULT_FRACTION = 0.8  # fail if fewer than 80% of the requested records arrive

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = PROJECT_ROOT / "data" / "pubmed_abstracts.csv"
METRICS_PATH = PROJECT_ROOT / "reports" / "metrics.json"

COLUMNS = [
    "pmid", "title", "abstract", "journal", "year", "month", "pub_date", "authors",
    "mesh_terms", "author_count", "mesh_count", "doi", "fetched_at",
]
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


class FetchError(RuntimeError):
    """Raised when the NCBI API cannot deliver what was asked for."""


def _min_interval() -> float:
    return 0.11 if os.environ.get("NCBI_API_KEY") else 0.34  # 10 req/s vs <=3 req/s


_last_request = 0.0


def _get(endpoint: str, params: dict, retries: int = 5) -> requests.Response:
    """GET with throttling and exponential backoff on 429/5xx/network errors."""
    global _last_request
    params = {**params, "tool": TOOL}
    if os.environ.get("NCBI_API_KEY"):
        params["api_key"] = os.environ["NCBI_API_KEY"]
    last_err: Exception | None = None
    for attempt in range(retries):
        wait = _min_interval() - (time.monotonic() - _last_request)
        if wait > 0:
            time.sleep(wait)
        _last_request = time.monotonic()
        try:
            r = requests.get(f"{BASE_URL}/{endpoint}", params=params, timeout=60)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            last_err = e
            time.sleep(2 ** attempt)
    raise FetchError(f"{endpoint} failed after {retries} attempts: {last_err}")


def _text(el: ET.Element | None) -> str:
    """Full text of an element including inline markup (<i>, <sub>, ...)."""
    return "".join(el.itertext()).strip() if el is not None else ""


def _pub_date(article: ET.Element) -> tuple[str, str, str]:
    """Return (year, month_number_or_empty, ISO-ish date) for the publication."""
    node = article.find("./Article/ArticleDate")
    if node is None:
        node = article.find("./Article/Journal/JournalIssue/PubDate")
    if node is None:
        return "", "", ""
    year = _text(node.find("Year"))
    month = _text(node.find("Month")).lower()[:3]
    month_num = f"{int(month):02d}" if month.isdigit() else (f"{MONTHS[month]:02d}" if month in MONTHS else "")
    day = _text(node.find("Day"))
    day = f"{int(day):02d}" if day.isdigit() else ""
    if not year:
        medline = _text(node.find("MedlineDate"))
        year = medline[:4] if medline[:4].isdigit() else ""
    iso = "-".join(p for p in (year, month_num, day if month_num else "") if p)
    return year, month_num, iso


def parse_articles(xml_bytes: bytes, fetched_at: str = "") -> list[dict]:
    """Parse an efetch PubmedArticleSet XML document into flat records."""
    root = ET.fromstring(xml_bytes)
    records = []
    for pa in root.findall(".//PubmedArticle"):
        citation = pa.find("MedlineCitation")
        if citation is None:
            continue
        pmid = _text(citation.find("PMID"))
        if not pmid:
            continue
        abstract = " ".join(
            (f"{t.get('Label')}: " if t.get("Label") else "") + _text(t)
            for t in citation.findall("./Article/Abstract/AbstractText")
            if _text(t)
        )
        authors = []
        for a in citation.findall("./Article/AuthorList/Author"):
            last, fore = _text(a.find("LastName")), _text(a.find("ForeName"))
            name = f"{fore} {last}".strip() if last else _text(a.find("CollectiveName"))
            if name:
                authors.append(name)
        mesh = [_text(d) for d in citation.findall("./MeshHeadingList/MeshHeading/DescriptorName") if _text(d)]
        doi = ""
        for aid in pa.findall("./PubmedData/ArticleIdList/ArticleId"):
            if aid.get("IdType") == "doi":
                doi = _text(aid)
        year, month, pub_date = _pub_date(citation)
        records.append({
            "pmid": pmid,
            "title": _text(citation.find("./Article/ArticleTitle")),
            "abstract": abstract,
            "journal": _text(citation.find("./Article/Journal/Title")),
            "year": year,
            "month": month,
            "pub_date": pub_date,
            "authors": "; ".join(authors[:5]),
            "mesh_terms": "; ".join(mesh[:10]),
            "author_count": len(authors),
            "mesh_count": len(mesh),
            "doi": doi,
            "fetched_at": fetched_at,
        })
    return records


def month_windows(n_months: int = N_WINDOWS, today: date | None = None) -> list[tuple[date, date]]:
    """Consecutive 30-day windows ending today, oldest first: [(start, end), ...] inclusive."""
    today = today or datetime.now(timezone.utc).date()
    wins = []
    for i in range(n_months - 1, -1, -1):
        end = today - timedelta(days=30 * i)
        start = end - timedelta(days=29)
        wins.append((start, end))
    return wins


def window_quotas(total: int, n_windows: int) -> list[int]:
    """Equal quota per window; the remainder goes one-by-one to the first windows."""
    base, extra = divmod(total, n_windows)
    return [base + (1 if i < extra else 0) for i in range(n_windows)]


def select_sample(candidates: list[list[dict]], quotas: list[int], journal_cap: int) -> list[dict]:
    """Pick records window by window up to each quota, never exceeding journal_cap per journal.

    Candidates in each window are in esearch order (newest first). Windows that cannot meet
    their quota (too few matches, or journal cap reached) hand the shortfall to a second pass
    that draws unused candidates from any window, still under the journal cap.
    """
    chosen: list[dict] = []
    per_journal: dict[str, int] = {}
    seen: set[str] = set()
    leftovers: list[dict] = []
    for recs, quota in zip(candidates, quotas):
        taken = 0
        for rec in recs:
            if rec["pmid"] in seen:
                continue
            if taken >= quota or per_journal.get(rec["journal"], 0) >= journal_cap:
                leftovers.append(rec)
                continue
            chosen.append(rec)
            seen.add(rec["pmid"])
            per_journal[rec["journal"]] = per_journal.get(rec["journal"], 0) + 1
            taken += 1
    target = sum(quotas)
    for rec in leftovers:
        if len(chosen) >= target:
            break
        if rec["pmid"] in seen or per_journal.get(rec["journal"], 0) >= journal_cap:
            continue
        chosen.append(rec)
        seen.add(rec["pmid"])
        per_journal[rec["journal"]] = per_journal.get(rec["journal"], 0) + 1
    return chosen


def _fetch_window(query: str, start: date, end: date, n: int, fetched_at: str) -> list[dict]:
    """esearch one [dp] date window (newest first), efetch up to n candidates as XML."""
    term = (f'({query}) AND {ABSTRACT_FILTER} AND '
            f'("{start:%Y/%m/%d}"[dp] : "{end:%Y/%m/%d}"[dp])')
    r = _get("esearch.fcgi", {
        "db": "pubmed", "term": term, "retmax": 0, "retmode": "json",
        "sort": "pub_date", "usehistory": "y",
    })
    res = r.json().get("esearchresult", {})
    if "ERROR" in res or "webenv" not in res:
        raise FetchError(f"esearch failed: {res.get('ERROR', res)}")
    total = int(res["count"])
    want = min(n, total)
    print(f"window {start} .. {end}: {total} matches; fetching {want} candidates")
    out: dict[str, dict] = {}
    pos = 0
    while pos < want:
        k = min(BATCH_SIZE, want - pos)
        resp = _get("efetch.fcgi", {
            "db": "pubmed", "query_key": res["querykey"], "WebEnv": res["webenv"],
            "retstart": pos, "retmax": k, "rettype": "xml", "retmode": "xml",
        })
        for rec in parse_articles(resp.content, fetched_at):
            if rec["abstract"] and rec["title"]:
                out.setdefault(rec["pmid"], rec)
        pos += k
    return list(out.values())


def search_pubmed(query: str = DEFAULT_QUERY, max_results: int = 500,
                  n_windows: int = N_WINDOWS, journal_cap_frac: float = JOURNAL_CAP_FRACTION) -> list[dict]:
    """Time-windowed, journal-capped sample; see README 'Sampling rule'."""
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    quotas = window_quotas(max_results, n_windows)
    cap = max(1, int(max_results * journal_cap_frac))
    candidates = [
        _fetch_window(query, s, e, q * OVERSAMPLE, fetched_at)
        for (s, e), q in zip(month_windows(n_windows), quotas)
    ]
    return select_sample(candidates, quotas, cap)


def save_csv(records: list[dict], path: Path = CSV_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(records)


def build_metrics(records: list[dict], query: str) -> dict:
    dates = sorted(r["pub_date"] for r in records if r["pub_date"])
    return {
        "n_records": len(records),
        "endpoint": f"{BASE_URL}/esearch.fcgi + efetch.fcgi (db=pubmed, rettype=xml)",
        "query": f'({query}) AND {ABSTRACT_FILTER}, {N_WINDOWS} x 30-day [dp] windows ending on the fetch date',
        "sampling": (f"equal quota per window ({N_WINDOWS} windows), newest first within each; "
                     f"max {int(JOURNAL_CAP_FRACTION * 100)}% of records per journal"),
        "n_with_mesh_headings": sum(1 for r in records if int(r["mesh_count"]) > 0),
        "n_unique_journals": len({r["journal"] for r in records}),
        "max_records_per_journal": int(max(Counter(r["journal"] for r in records).values())) if records else 0,
        "fetched_at_utc": records[0]["fetched_at"] if records else "",
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "headline": (
            f"{len(records)} PubMed articles with abstracts for '{query}', sampled evenly across "
            f"{N_WINDOWS} 30-day windows (published {dates[0]} to {dates[-1]}), journal-capped." if dates else f"{len(records)} records"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--query", default=DEFAULT_QUERY)
    p.add_argument("--max-results", type=int, default=500)
    p.add_argument("--dry-run", action="store_true", help="fetch and report; write nothing")
    args = p.parse_args(argv)

    try:
        records = search_pubmed(args.query, args.max_results)
    except FetchError as e:
        print(f"FATAL: {e}", file=sys.stderr)
        return 1
    minimum = int(args.max_results * MIN_RESULT_FRACTION)
    if len(records) < minimum:
        print(f"FATAL: only {len(records)} records (need >= {minimum}); refusing to write.", file=sys.stderr)
        return 1

    metrics = build_metrics(records, args.query)
    print(json.dumps(metrics, indent=2))
    if args.dry_run:
        print("dry run: nothing written")
        return 0
    save_csv(records)
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2) + "\n")
    print(f"Wrote {len(records)} records to {CSV_PATH} and {METRICS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

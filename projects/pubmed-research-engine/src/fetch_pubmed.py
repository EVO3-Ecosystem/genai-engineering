"""Fetch recent PubMed articles via NCBI E-utilities (esearch + efetch XML).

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
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TOOL = "genai-engineering-research"
DEFAULT_QUERY = "machine learning"
ABSTRACT_FILTER = "hasabstract"
BATCH_SIZE = 200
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


def search_pubmed(query: str = DEFAULT_QUERY, max_results: int = 500) -> list[dict]:
    """esearch (history server) then efetch XML in batches; returns deduped records."""
    # Exclude articles whose issue date lies in the future (ahead-of-print records
    # assigned to upcoming issues), so the date range reflects real publication dates.
    today = datetime.now(timezone.utc).strftime("%Y/%m/%d")
    full_query = f'({query}) AND {ABSTRACT_FILTER} AND ("1900/01/01"[dp] : "{today}"[dp])'
    r = _get("esearch.fcgi", {
        "db": "pubmed", "term": full_query, "retmax": 0, "retmode": "json",
        "sort": "pub_date", "usehistory": "y",
    })
    res = r.json().get("esearchresult", {})
    if "ERROR" in res or "webenv" not in res:
        raise FetchError(f"esearch failed: {res.get('ERROR', res)}")
    total = int(res["count"])
    print(f"esearch '{full_query}': {total} matches; fetching {min(max_results, total)}")

    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    seen: dict[str, dict] = {}
    start = 0
    # Over-fetch a little so de-duplication / missing abstracts do not leave us short.
    target = min(max_results + 50, total)
    while start < target and len(seen) < max_results:
        n = min(BATCH_SIZE, target - start)
        resp = _get("efetch.fcgi", {
            "db": "pubmed", "query_key": res["querykey"], "WebEnv": res["webenv"],
            "retstart": start, "retmax": n, "rettype": "xml", "retmode": "xml",
        })
        for rec in parse_articles(resp.content, fetched_at):
            if rec["abstract"] and rec["title"]:
                seen.setdefault(rec["pmid"], rec)
        start += n
        print(f"  retstart={start}: {len(seen)} unique records with abstracts")
    return list(seen.values())[:max_results]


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
        "query": f'({query}) AND {ABSTRACT_FILTER} AND publication date <= fetch date',
        "fetched_at_utc": records[0]["fetched_at"] if records else "",
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "headline": (
            f"{len(records)} most recent PubMed articles with abstracts for '{query}', "
            f"published {dates[0]} to {dates[-1]}." if dates else f"{len(records)} records"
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

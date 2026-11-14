"""Fetch a labelled document corpus from three live public APIs.

Sources and label rules (labels come from source metadata, never hand labels):

* arXiv (export.arxiv.org Atom API): label = the entry's ``arxiv:primary_category``.
  Only entries whose primary category equals the queried category are kept
  (cross-listed papers are dropped).
* PubMed (NCBI E-utilities esearch + efetch): label = the MeSH major-topic
  subtree whose esearch query returned the PMID (``"<term>"[MeSH Major Topic]``).
  PMIDs returned by more than one group query are dropped as ambiguous.
* Wikipedia (MediaWiki Action API): label = the fixed Wikipedia category the
  article is a direct member of (``list=categorymembers``); the text is the
  lead-section plain-text extract (``prop=extracts&exintro&explaintext``).

Output: data/processed/cleaned_documents.parquet, data/sample/demo_100.csv,
data/dataset_manifest.json.  Exits 1 when fewer than --min-results documents
are collected; nothing is ever padded or substituted.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

PROJECT = Path(__file__).resolve().parent.parent
OUT = PROJECT / "data" / "processed" / "cleaned_documents.parquet"
SAMPLE = PROJECT / "data" / "sample" / "demo_100.csv"
MANIFEST = PROJECT / "data" / "dataset_manifest.json"

USER_AGENT = "genai-engineering-research/1.0 (portfolio data pipeline)"
COLUMNS = ["doc_id", "source", "label", "title", "text", "fetched_at", "url"]
MIN_TEXT_CHARS = 200

ARXIV_ENDPOINT = "https://export.arxiv.org/api/query"
ARXIV_CATEGORIES = ["cs.CL", "cs.CV", "cs.LG", "cs.RO", "cs.CR"]
PUBMED_ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
PUBMED_EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
PUBMED_GROUPS = {
    "Neoplasms": "Neoplasms",
    "Cardiovascular Diseases": "Cardiovascular Diseases",
    "Diabetes Mellitus": "Diabetes Mellitus",
    "Mental Disorders": "Mental Disorders",
    "Respiratory Tract Diseases": "Respiratory Tract Diseases",
}
PUBMED_DATE_RANGE = ("2023/01/01", "2025/12/31")
WIKI_ENDPOINT = "https://en.wikipedia.org/w/api.php"
WIKI_CATEGORIES = [
    "Programming languages",
    "Chemical elements",
    "Mountains of Switzerland",
    "Operas",
    "Mammals of Europe",
]

NS = {"a": "http://www.w3.org/2005/Atom", "ax": "http://arxiv.org/schemas/atom"}


class Http:
    """requests wrapper: fixed User-Agent, per-host spacing, 429/5xx backoff."""

    def __init__(self, min_interval: float = 1.1, max_retries: int = 8):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = USER_AGENT
        self.min_interval = min_interval
        self.max_retries = max_retries
        self._last: dict[str, float] = {}

    def get(self, url: str, params: dict, interval: float | None = None) -> requests.Response:
        host = url.split("/")[2]
        gap = self.min_interval if interval is None else interval
        for attempt in range(self.max_retries):
            wait = gap - (time.monotonic() - self._last.get(host, 0.0))
            if wait > 0:
                time.sleep(wait)
            resp = self.s.get(url, params=params, timeout=60)
            self._last[host] = time.monotonic()
            if resp.status_code in (429, 500, 502, 503, 504):
                retry_after = resp.headers.get("Retry-After", "")
                delay = float(retry_after) if retry_after.isdigit() else 2.0 ** (attempt + 1)
                time.sleep(min(delay, 120.0) + 1.0)
                continue
            resp.raise_for_status()
            return resp
        raise RuntimeError(f"{url} still failing after {self.max_retries} retries")


# ----------------------------------------------------------------- parsers
def _squash(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def parse_arxiv_feed(xml_text: str | bytes) -> list[dict]:
    root = ET.fromstring(xml_text)
    out = []
    for e in root.findall("a:entry", NS):
        eid = _squash(e.findtext("a:id", namespaces=NS))
        prim = e.find("ax:primary_category", NS)
        if not eid or prim is None:
            continue
        out.append({
            "arxiv_id": eid.rsplit("/abs/", 1)[-1],
            "title": _squash(e.findtext("a:title", namespaces=NS)),
            "abstract": _squash(e.findtext("a:summary", namespaces=NS)),
            "primary_category": prim.get("term", ""),
            "published": _squash(e.findtext("a:published", namespaces=NS)),
            "url": eid,
        })
    return out


def parse_pubmed_xml(xml_text: str | bytes) -> list[dict]:
    root = ET.fromstring(xml_text)
    out = []
    for art in root.findall("PubmedArticle"):
        pmid = _squash(art.findtext("MedlineCitation/PMID"))
        a = art.find("MedlineCitation/Article")
        if not pmid or a is None:
            continue
        parts = []
        for ab in a.findall("Abstract/AbstractText"):
            txt = _squash("".join(ab.itertext()))
            if txt:
                lab = ab.get("Label")
                parts.append(f"{lab}: {txt}" if lab else txt)
        out.append({
            "pmid": pmid,
            "title": _squash("".join(a.find("ArticleTitle").itertext())) if a.find("ArticleTitle") is not None else "",
            "abstract": " ".join(parts),
        })
    return out


def parse_wikipedia_extracts(payload: dict) -> list[dict]:
    out = []
    for p in (payload.get("query", {}).get("pages", {}) or {}).values():
        if "missing" in p or "pageid" not in p:
            continue
        out.append({"pageid": p["pageid"], "title": p.get("title", ""), "extract": _squash(p.get("extract"))})
    return out


# ----------------------------------------------------------------- fetchers
def fetch_arxiv(http: Http, per_class: int, fetched_at: str) -> list[dict]:
    rows = []
    for cat in ARXIV_CATEGORIES:
        kept, start = [], 0
        while len(kept) < per_class and start < 1000:
            r = http.get(ARXIV_ENDPOINT, {
                "search_query": f"cat:{cat}", "start": start, "max_results": 100,
                "sortBy": "submittedDate", "sortOrder": "descending"}, interval=3.1)
            entries = parse_arxiv_feed(r.content)
            if not entries:
                break
            kept += [e for e in entries if e["primary_category"] == cat]
            start += 100
        for e in kept[:per_class]:
            rows.append({"doc_id": f"arxiv:{e['arxiv_id']}", "source": "arxiv", "label": f"arxiv/{cat}",
                         "title": e["title"], "text": e["abstract"], "fetched_at": fetched_at, "url": e["url"]})
    return rows


def fetch_pubmed(http: Http, per_class: int, fetched_at: str) -> list[dict]:
    hits: dict[str, list[str]] = {}
    for group, term in PUBMED_GROUPS.items():
        r = http.get(PUBMED_ESEARCH, {
            "db": "pubmed", "retmode": "json", "retmax": per_class * 3,
            "term": f'"{term}"[MeSH Major Topic] AND hasabstract[text] AND english[lang]',
            "datetype": "pdat", "mindate": PUBMED_DATE_RANGE[0], "maxdate": PUBMED_DATE_RANGE[1]})
        for pmid in r.json()["esearchresult"]["idlist"]:
            hits.setdefault(pmid, []).append(group)
    unique = {p: g[0] for p, g in hits.items() if len(g) == 1}
    by_group: dict[str, list[str]] = {g: [] for g in PUBMED_GROUPS}
    for pmid, g in unique.items():
        by_group[g].append(pmid)
    rows = []
    for g, pmids in by_group.items():
        taken = 0
        for i in range(0, len(pmids), 100):
            batch = pmids[i:i + 100]
            r = http.get(PUBMED_EFETCH, {"db": "pubmed", "retmode": "xml", "id": ",".join(batch)})
            for rec in parse_pubmed_xml(r.content):
                if taken >= per_class or len(rec["abstract"]) < MIN_TEXT_CHARS:
                    continue
                taken += 1
                rows.append({"doc_id": f"pubmed:{rec['pmid']}", "source": "pubmed", "label": f"pubmed/{g}",
                             "title": rec["title"], "text": rec["abstract"], "fetched_at": fetched_at,
                             "url": f"https://pubmed.ncbi.nlm.nih.gov/{rec['pmid']}/"})
            if taken >= per_class:
                break
    return rows


def fetch_wikipedia(http: Http, per_class: int, fetched_at: str) -> list[dict]:
    rows = []
    for cat in WIKI_CATEGORIES:
        members, cont = [], {}
        while len(members) < per_class * 2:
            r = http.get(WIKI_ENDPOINT, {
                "action": "query", "format": "json", "list": "categorymembers", "cmnamespace": 0,
                "cmtitle": f"Category:{cat.replace(' ', '_')}", "cmlimit": 500, **cont})
            j = r.json()
            members += [m["pageid"] for m in j["query"]["categorymembers"]]
            cont = j.get("continue", {})
            if not cont:
                break
        taken = 0
        for i in range(0, len(members), 20):
            if taken >= per_class:
                break
            r = http.get(WIKI_ENDPOINT, {
                "action": "query", "format": "json", "prop": "extracts", "exintro": 1, "explaintext": 1,
                "exlimit": 20, "pageids": "|".join(map(str, members[i:i + 20]))})
            for p in parse_wikipedia_extracts(r.json()):
                if taken >= per_class or len(p["extract"]) < MIN_TEXT_CHARS:
                    continue
                taken += 1
                rows.append({"doc_id": f"wikipedia:{p['pageid']}", "source": "wikipedia", "label": f"wikipedia/{cat}",
                             "title": p["title"], "text": p["extract"], "fetched_at": fetched_at,
                             "url": f"https://en.wikipedia.org/?curid={p['pageid']}"})
    return rows


# ----------------------------------------------------------------- assembly
def assemble(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=COLUMNS)
    df = df[df["text"].str.len() >= MIN_TEXT_CHARS]
    df = df.assign(_k=df["title"].str.lower().str.replace(r"\W+", " ", regex=True).str.strip())
    df = df.drop_duplicates("doc_id").drop_duplicates(["source", "_k"]).drop(columns="_k")
    return df.sort_values("doc_id").reset_index(drop=True)


def write_outputs(df: pd.DataFrame, fetched_at: str, per_class: int) -> dict:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    SAMPLE.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    parts = []
    for _, g in df.groupby("label"):
        parts.append(g.sample(min(len(g), max(1, round(100 * len(g) / len(df)))), random_state=42))
    sample = pd.concat(parts).head(100)
    sample.sort_values("doc_id").to_csv(SAMPLE, index=False)
    manifest = {
        "total_documents": int(len(df)),
        "fetched_at_utc": fetched_at,
        "per_class_target": per_class,
        "by_source": {k: int(v) for k, v in df["source"].value_counts().sort_index().items()},
        "by_label": {k: int(v) for k, v in df["label"].value_counts().sort_index().items()},
        "endpoints": {"arxiv": ARXIV_ENDPOINT, "pubmed": [PUBMED_ESEARCH, PUBMED_EFETCH], "wikipedia": WIKI_ENDPOINT},
        "queries": {
            "arxiv": [f"cat:{c} (kept only when arxiv:primary_category == {c})" for c in ARXIV_CATEGORIES],
            "pubmed": [f'"{t}"[MeSH Major Topic] AND hasabstract AND english, pdat {PUBMED_DATE_RANGE[0]}-{PUBMED_DATE_RANGE[1]}'
                       for t in PUBMED_GROUPS.values()],
            "wikipedia": [f"list=categorymembers Category:{c}" for c in WIKI_CATEGORIES],
        },
        "label_rules": {
            "arxiv": "arxiv:primary_category of the entry",
            "pubmed": "MeSH major-topic subtree whose query returned the PMID; PMIDs matching >1 group are dropped",
            "wikipedia": "direct member of a fixed Wikipedia category",
        },
        "sha256": hashlib.sha256(OUT.read_bytes()).hexdigest(),
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--per-class", type=int, default=80)
    ap.add_argument("--min-results", type=int, default=900)
    args = ap.parse_args()
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    http = Http()
    rows: list[dict] = []
    for name, fn in (("arxiv", fetch_arxiv), ("pubmed", fetch_pubmed), ("wikipedia", fetch_wikipedia)):
        got = fn(http, args.per_class, fetched_at)
        print(f"{name}: {len(got)} documents", flush=True)
        rows += got
    df = assemble(rows)
    print(f"total after dedupe: {len(df)}")
    if len(df) < args.min_results:
        print(f"ERROR: {len(df)} documents < --min-results {args.min_results}; refusing to write output", file=sys.stderr)
        return 1
    print(json.dumps(write_outputs(df, fetched_at, args.per_class), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

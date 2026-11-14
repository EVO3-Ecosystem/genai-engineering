"""
Deterministic offline dataset build
===================================
Builds data/processed/cleaned_documents.parquet from REAL, already-committed
records only (no network access, no synthetic generation):

  1. ../arxiv-classifier-research-engine/data/arxiv_papers.csv   (arXiv API abstracts)
  2. ../pubmed-research-engine/data/pubmed_abstracts.csv         (PubMed E-utilities abstracts)
  3. data/sample/demo_100.csv                                    (real arXiv/PubMed/Wikipedia rows
                                                                  fetched by src/download_documents.py)

Records are deduplicated, cleaned with src/clean_data.clean_text, and the source
mix and counts are written to data/dataset_manifest.json.

Usage (from the project directory):  python src/build_dataset.py
"""

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from clean_data import clean_text  # noqa: E402

PROJECT = Path(__file__).resolve().parent.parent
ARXIV_CSV = PROJECT.parent / "arxiv-classifier-research-engine" / "data" / "arxiv_papers.csv"
PUBMED_CSV = PROJECT.parent / "pubmed-research-engine" / "data" / "pubmed_abstracts.csv"
SAMPLE_CSV = PROJECT / "data" / "sample" / "demo_100.csv"
OUT = PROJECT / "data" / "processed" / "cleaned_documents.parquet"
MANIFEST = PROJECT / "data" / "dataset_manifest.json"
COLUMNS = ["doc_id", "source", "category", "title", "text", "date"]


def _norm(s: str) -> str:
    return " ".join(str(s).lower().split())


def load_arxiv() -> pd.DataFrame:
    df = pd.read_csv(ARXIV_CSV).dropna(subset=["title", "abstract"])
    df = df.assign(_k=df["title"].map(_norm)).drop_duplicates("_k")
    return pd.DataFrame({
        "doc_id": "arxiv_" + df["_k"].map(lambda t: hashlib.sha1(t.encode()).hexdigest()[:12]),
        "source": "arxiv",
        "category": "scientific",
        "title": df["title"].str.strip(),
        "text": df["title"].str.strip() + "\n\n" + df["abstract"].str.strip(),
        "date": df["published"].astype(str),
    })


def load_pubmed() -> pd.DataFrame:
    df = pd.read_csv(PUBMED_CSV).dropna(subset=["title", "abstract"])
    df = df.drop_duplicates("pmid")
    return pd.DataFrame({
        "doc_id": "pubmed_" + df["pmid"].astype(str),
        "source": "pubmed",
        "category": "medical",
        "title": df["title"].str.strip(),
        "text": df["title"].str.strip() + "\n\n" + df["abstract"].str.strip(),
        "date": df["year"].astype(str),
    })


def build() -> pd.DataFrame:
    sample = pd.read_csv(SAMPLE_CSV)[COLUMNS].dropna(subset=["text"])
    sample["date"] = sample["date"].fillna("").astype(str)
    parts = [sample, load_arxiv(), load_pubmed()]  # sample first: its labels/IDs win on dupes
    df = pd.concat(parts, ignore_index=True)
    df = df.assign(_k=df["title"].map(_norm))
    df = df.drop_duplicates("doc_id").drop_duplicates("_k").drop(columns="_k")
    df["clean_text"] = df["text"].apply(clean_text)
    df = df[df["clean_text"].str.len() > 20]
    return df.sort_values("doc_id").reset_index(drop=True)


def main() -> None:
    df = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    manifest = {
        "total_documents": int(len(df)),
        "by_source": {k: int(v) for k, v in df["source"].value_counts().sort_index().items()},
        "by_category": {k: int(v) for k, v in df["category"].value_counts().sort_index().items()},
        "inputs": [str(p.relative_to(PROJECT.parent.parent)) for p in (ARXIV_CSV, PUBMED_CSV, SAMPLE_CSV)],
        "notes": "Built offline by src/build_dataset.py from real committed records; no synthetic rows. "
                 "arXiv sibling rows are all labelled 'scientific' (cs.LG/cs.AI/cs.CL); PubMed rows 'medical'; "
                 "financial/legal rows come only from demo_100.csv.",
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()

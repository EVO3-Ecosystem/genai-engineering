import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import fetch_documents as fd  # noqa: E402

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def df(data_dir):
    return pd.read_parquet(data_dir / "processed" / "cleaned_documents.parquet")


@pytest.fixture
def sample_df(data_dir):
    return pd.read_csv(data_dir / "sample" / "demo_100.csv")


def test_data_has_records(df):
    assert len(df) >= 400, f"Expected >=400 docs, got {len(df)}"


def test_schema_contract(df):
    assert list(df.columns) == fd.COLUMNS
    for c in fd.COLUMNS:
        assert df[c].notna().all() and (df[c].astype(str).str.len() > 0).all(), c
    assert df["doc_id"].is_unique
    assert set(df["source"]) == {"arxiv", "pubmed", "wikipedia"}
    assert (df["text"].str.len() >= fd.MIN_TEXT_CHARS).all()
    assert df["label"].str.split("/").str[0].eq(df["source"]).all()


def test_labels_are_balanced_enough(df):
    counts = df["label"].value_counts()
    assert counts.min() >= 20 and counts.max() / counts.min() <= 5


def test_manifest_matches_data(df, data_dir):
    m = json.loads((data_dir / "dataset_manifest.json").read_text())
    assert m["total_documents"] == len(df)
    assert m["by_source"] == {k: int(v) for k, v in df["source"].value_counts().sort_index().items()}


def test_figures_exist(figures_dir):
    assert len(list(figures_dir.glob("*.png"))) >= 2


def test_sample_is_subset_of_corpus(df, sample_df):
    assert 0 < len(sample_df) <= 100
    assert list(sample_df.columns) == fd.COLUMNS
    assert set(sample_df["doc_id"]) <= set(df["doc_id"])


def test_arxiv_parser_real_fixture():
    rows = fd.parse_arxiv_feed((FIX / "arxiv_cs_ro.xml").read_bytes())
    assert len(rows) == 3
    for r in rows:
        assert r["title"] and len(r["abstract"]) > 100 and r["primary_category"] and r["url"].startswith("http")


def test_pubmed_parser_real_fixture():
    rows = fd.parse_pubmed_xml((FIX / "pubmed_efetch.xml").read_bytes())
    assert len(rows) >= 1
    assert all(r["pmid"].isdigit() and r["title"] and r["abstract"] for r in rows)


def test_wikipedia_parser_real_fixture():
    rows = fd.parse_wikipedia_extracts(json.loads((FIX / "wikipedia_extracts.json").read_text()))
    assert len(rows) >= 1
    assert all(r["pageid"] and r["title"] and r["extract"] for r in rows)


def test_assemble_dedupes_and_drops_short():
    base = {"source": "arxiv", "label": "arxiv/x", "title": "T", "text": "x" * 300, "fetched_at": "t", "url": "u"}
    rows = [{**base, "doc_id": "a"}, {**base, "doc_id": "a"}, {**base, "doc_id": "b"},
            {**base, "doc_id": "c", "title": "Other", "text": "short"}]
    out = fd.assemble(rows)
    assert list(out["doc_id"]) == ["a"]  # b has same title as a, c is too short


def test_no_train_test_leakage(df):
    from train_classifier import split_ids
    train, test = split_ids(df)
    assert not set(train["doc_id"]) & set(test["doc_id"])
    assert len(train) + len(test) == len(df)


def test_metrics_report_contract(project_root, df):
    m = json.loads((project_root / "reports" / "metrics.json").read_text())
    for k in ("n_records", "endpoint", "query", "fetched_at_utc", "models", "headline"):
        assert k in m
    assert m["n_records"] == len(df)
    split = json.loads((project_root / "reports" / "split.json").read_text())
    assert not set(split["train_doc_ids"]) & set(split["test_doc_ids"])
    for model in m["models"].values():
        assert 0 <= model["accuracy"] <= 1 and 0 <= model["macro_f1"] <= 1

"""Data-contract tests for the committed Oyez dataset."""

import json
import os

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def df():
    return pd.read_csv(os.path.join(ROOT, "data", "scotus_cases.csv"))


def test_records(df):
    assert len(df) >= 50
    assert df["id"].is_unique and df["docket_number"].is_unique


def test_required_columns(df):
    for col in ["name", "docket_number", "majority_votes", "minority_votes", "date_argued", "date_decided"]:
        assert col in df.columns


def test_justice_votes(df):
    assert len([c for c in df.columns if c.startswith("vote_")]) >= 5


def test_metadata_matches_data(df):
    with open(os.path.join(ROOT, "data", "case_metadata.json")) as f:
        meta = json.load(f)
    assert meta["api"] == "Oyez API"
    assert meta["total_cases"] == len(df)
    assert meta["fetch_date"]


def test_metrics_match_data(df):
    with open(os.path.join(ROOT, "reports", "metrics.json")) as f:
        m = json.load(f)["oyez"]
    assert m["n_cases"] == len(df)
    assert m["fetched_at"]


def test_figures_exist():
    for fig in [
        "vote_margin_distribution.png", "justice_alignment_matrix.png", "opinion_type_distribution.png",
        "case_timeline.png", "majority_vote_distribution.png", "case_topic_keywords.png",
    ]:
        assert os.path.exists(os.path.join(ROOT, "figures", fig))


def test_no_unverified_dir():
    assert not os.path.exists(os.path.join(ROOT, "data", "_unverified"))


def test_metrics_top_level_provenance(df):
    with open(os.path.join(ROOT, "reports", "metrics.json")) as f:
        m = json.load(f)
    assert m["n_records"] == len(df)
    assert m["endpoint"].startswith("https://")
    assert m["fetched_at_utc"]
    assert "pending_ci_refresh" in m


def test_compute_metrics_writes_top_level_fields():
    import sys

    sys.path.insert(0, os.path.join(ROOT, "src"))
    from compute_metrics import compute

    m = compute()
    assert {"n_records", "endpoint", "fetched_at_utc", "pending_ci_refresh"} <= set(m)

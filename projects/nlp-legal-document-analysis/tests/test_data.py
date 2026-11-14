import json

import pandas as pd
import pytest

REQUIRED_COLUMNS = ["congress", "number", "type", "origin_chamber", "title", "latest_action_date"]
ALL_COLUMNS = ["congress", "number", "type", "origin_chamber", "title", "latest_action_date",
               "latest_action_text", "update_date", "url"]


@pytest.fixture
def csv_path(data_dir):
    return data_dir / "congress_bills.csv"


@pytest.fixture
def df(csv_path):
    return pd.read_csv(csv_path)


def test_data_file_exists(csv_path):
    assert csv_path.exists(), "Data file missing"


def test_data_has_records(df):
    assert len(df) >= 400, f"Expected >=400 bills, got {len(df)}"


def test_required_columns(df):
    for col in REQUIRED_COLUMNS:
        assert col in df.columns, f"Missing column: {col}"


def test_bills_have_type(df):
    assert df["type"].notna().all(), "All bills must have a type"


def test_bills_have_title(df):
    assert df["title"].notna().all(), "All bills must have a title"


def test_figures_exist(figures_dir):
    required_figs = [
        "bill_type_distribution.png", "chamber_distribution.png", "activity_timeline.png",
        "title_length_distribution.png", "title_keywords.png", "action_types.png",
    ]
    for fig in required_figs:
        assert (figures_dir / fig).exists(), f"Missing figure: {fig}"


def test_schema_all_columns_present(df):
    missing = [c for c in ALL_COLUMNS if c not in df.columns]
    assert not missing, f"Missing columns: {missing}"


def test_no_fully_null_column(df):
    for col in ALL_COLUMNS:
        assert df[col].notna().any(), f"Column {col} is entirely null"


def test_bill_identity_unique(df):
    key = df[["congress", "number", "type"]]
    assert not key.duplicated().any(), f"{key.duplicated().sum()} duplicate (congress, number, type) bills"


def test_row_count_matches_metadata(df, data_dir):
    meta = json.loads((data_dir / "bill_metadata.json").read_text())
    assert len(df) > 0
    assert len(df) == meta["total_records"], f"CSV rows {len(df)} != metadata total_records {meta['total_records']}"


def test_type_and_chamber_counts_match_metadata(df, data_dir):
    meta = json.loads((data_dir / "bill_metadata.json").read_text())
    assert df["type"].value_counts().to_dict() == meta["bill_types"]
    assert df["origin_chamber"].value_counts().to_dict() == meta["chambers"]


# ---- fetcher unit tests (real trimmed Congress.gov fixture) ----
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import fetch_bills

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "bill_list_sample.json"


def test_parse_page_real_fixture():
    page = json.loads(FIXTURE.read_text())
    rows = fetch_bills.parse_page(page, "2026-11-14T00:00:00+00:00")
    assert len(rows) == 4
    assert list(rows[0].keys()) == fetch_bills.COLUMNS
    assert rows[0]["type"] == "HR" and rows[0]["congress"] == 119
    assert rows[0]["url"].startswith("https://api.congress.gov/v3/bill/119/")
    assert rows[0]["title"] and rows[0]["latest_action_date"]


def test_dedupe_regression_fixture():
    rows = fetch_bills.parse_page(json.loads(FIXTURE.read_text()), "t")
    unique = fetch_bills.dedupe_bills(rows)
    assert len(unique) == 3
    assert fetch_bills.dedupe_bills(rows + rows) == unique


def test_select_fails_instead_of_padding():
    rows = fetch_bills.parse_page(json.loads(FIXTURE.read_text()), "t")
    with pytest.raises(RuntimeError):
        fetch_bills.select_bills(rows, 119, 500, 400)
    with pytest.raises(RuntimeError):
        fetch_bills.select_bills(rows, 118, 500, 1)


def test_missing_api_key_fails(monkeypatch):
    monkeypatch.delenv("CONGRESS_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="CONGRESS_API_KEY"):
        fetch_bills.fetch_bills()


def test_metrics_consistent_with_data(df, project_root):
    m = json.loads((project_root / "reports" / "metrics.json").read_text())
    assert m["n_records"] == len(df)
    assert m["congress"] == int(df["congress"].iloc[0]) and df["congress"].nunique() == 1
    assert m["date_min"] == df["latest_action_date"].min() and m["date_max"] == df["latest_action_date"].max()
    assert f"{len(df)} unique bills" in (project_root / "DATA_SOURCES.md").read_text()
    assert f"{len(df)} unique bills" in (project_root / "README.md").read_text()

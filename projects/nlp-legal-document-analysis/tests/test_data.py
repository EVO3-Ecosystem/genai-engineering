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

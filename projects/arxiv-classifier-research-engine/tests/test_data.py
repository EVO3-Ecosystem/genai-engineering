import json

import pandas as pd
import pytest

REQUIRED_COLUMNS = ["title", "abstract", "primary_category"]
ALL_COLUMNS = ["title", "authors", "abstract", "published", "primary_category", "categories"]


@pytest.fixture
def papers_csv(data_dir):
    return data_dir / "arxiv_papers.csv"


@pytest.fixture
def df(papers_csv):
    return pd.read_csv(papers_csv)


def test_data_file_exists(papers_csv):
    assert papers_csv.exists(), "Data file missing"


def test_data_has_records(df):
    assert len(df) >= 400, f"Expected >=400 papers, got {len(df)}"


def test_required_columns(df):
    for col in REQUIRED_COLUMNS:
        assert col in df.columns, f"Missing column: {col}"


def test_data_quality(df):
    assert df["title"].notna().all(), "All papers must have titles"


def test_figures_exist(figures_dir):
    for fig in ["category_distribution.png", "publication_timeline.png", "top_keywords.png"]:
        assert (figures_dir / fig).exists(), f"Missing figure: {fig}"


def test_schema_all_columns_present(df):
    missing = [c for c in ALL_COLUMNS if c not in df.columns]
    assert not missing, f"Missing columns: {missing}"


def test_no_fully_null_required_column(df):
    for col in ALL_COLUMNS:
        assert df[col].notna().any(), f"Column {col} is entirely null"


def test_csv_matches_json_export(df, data_dir):
    records = json.loads((data_dir / "arxiv_papers.json").read_text())
    assert len(records) > 0, "arxiv_papers.json is empty"
    assert len(df) == len(records), f"CSV rows {len(df)} != JSON records {len(records)}"
    assert set(records[0].keys()) == set(df.columns), "CSV/JSON columns differ"


def test_figure_base64_json_schema(data_dir):
    blob = json.loads((data_dir / "figure_base64.json").read_text())
    assert isinstance(blob, dict) and blob, "figure_base64.json must be a non-empty object"
    for name in ["category_distribution", "abstract_length_distribution", "top_keywords", "publication_timeline"]:
        assert name in blob, f"figure_base64.json missing key {name}"
        assert blob[name], f"figure_base64.json key {name} is empty"

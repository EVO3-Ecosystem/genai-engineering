import pandas as pd
import pytest

SAMPLE_COLUMNS = ["doc_id", "source", "category", "title", "text", "date"]


@pytest.fixture
def parquet_path(data_dir):
    return data_dir / "processed" / "cleaned_documents.parquet"


@pytest.fixture
def sample_df(data_dir):
    return pd.read_csv(data_dir / "sample" / "demo_100.csv")


def test_data_file_exists(parquet_path):
    assert parquet_path.exists(), "Data file missing"


def test_data_has_records(parquet_path):
    df = pd.read_parquet(parquet_path)
    assert len(df) >= 400, f"Expected >=400 docs, got {len(df)}"


def test_required_columns(parquet_path):
    df = pd.read_parquet(parquet_path)
    assert "category" in df.columns, "Missing category column"
    assert "text" in df.columns, "Missing text column"


def test_figures_exist(figures_dir):
    pngs = [f for f in figures_dir.iterdir() if f.suffix == ".png"] if figures_dir.exists() else []
    assert len(pngs) >= 2, f"Expected >=2 figures, got {len(pngs)}"


def test_sample_schema_columns_present(sample_df):
    missing = [c for c in SAMPLE_COLUMNS if c not in sample_df.columns]
    assert not missing, f"Missing columns: {missing}"


def test_sample_no_fully_null_column(sample_df):
    for col in SAMPLE_COLUMNS:
        assert sample_df[col].notna().any(), f"Column {col} is entirely null"


def test_sample_required_fields_populated(sample_df):
    for col in ["doc_id", "category", "text"]:
        assert sample_df[col].notna().all(), f"Column {col} has nulls"


def test_sample_doc_ids_unique(sample_df):
    assert sample_df["doc_id"].is_unique, "doc_id must be unique"


def test_sample_row_count(sample_df):
    # demo_100.csv: the filename claims 100 rows
    assert len(sample_df) == 100, f"demo_100.csv should have 100 rows, got {len(sample_df)}"

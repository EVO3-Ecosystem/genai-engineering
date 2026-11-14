import json

import pandas as pd
import pytest

REQUIRED_COLUMNS = ["median_income", "population", "bachelors_degree", "labor_force", "median_rent"]
ALL_COLUMNS = ["county_name", "median_income", "population", "bachelors_degree", "labor_force",
               "median_rent", "commute_time", "owner_occupied", "renter_occupied",
               "state_fips", "county_fips"]


@pytest.fixture
def csv_path(data_dir):
    return data_dir / "acs_county_data.csv"


@pytest.fixture
def df(csv_path):
    return pd.read_csv(csv_path)


@pytest.fixture
def models_dir(project_root):
    return project_root / "models"


def test_data_file_exists(csv_path):
    assert csv_path.exists(), "Data file missing"


def test_data_has_records(df):
    assert len(df) >= 3000, f"Expected >=3000 counties, got {len(df)}"


def test_required_columns(df):
    for col in REQUIRED_COLUMNS:
        assert col in df.columns, f"Missing column: {col}"


def test_data_quality(df):
    assert (df["median_income"] > 0).sum() > 1000, "Too few valid income records"


def test_model_metadata_and_cards_exist(models_dir):
    for name in ("random_forest_v1", "ridge_v1"):
        assert (models_dir / f"{name}_meta.json").exists(), f"{name} metadata missing"
        assert (models_dir / "model_cards" / f"{name}.md").exists(), f"{name} model card missing"


def test_no_committed_model_binaries(models_dir):
    assert not list(models_dir.glob("*.joblib")), "binaries belong in gitignored artifacts/"


def test_metrics_report_consistent(project_root, df):
    report = json.loads((project_root / "reports" / "metrics.json").read_text())
    assert report["n_records"] == len(df)
    assert report["vintage"] and report["endpoint"] and report["fetched_at_utc"]
    assert set(report["models"]) == {"random_forest_v1", "ridge_v1"}


def test_manifest_exists(models_dir):
    assert (models_dir / "registry_manifest.json").exists(), "Manifest missing"


def test_figures_exist(figures_dir):
    required = ["01_registry_versions.png", "02_drift_detection.png", "03_ab_testing.png",
                "04_monitoring_overview.png"]
    for fig in required:
        assert (figures_dir / fig).exists(), f"Missing figure: {fig}"


def test_schema_all_columns_present(df):
    missing = [c for c in ALL_COLUMNS if c not in df.columns]
    assert not missing, f"Missing columns: {missing}"


def test_no_fully_null_column(df):
    for col in ALL_COLUMNS:
        assert df[col].notna().any(), f"Column {col} is entirely null"


def test_geoid_unique_five_digit(csv_path):
    geoid = pd.read_csv(csv_path, dtype={"geoid": str})["geoid"]
    assert geoid.is_unique and (geoid.str.len() == 5).all()


def test_county_ids_unique(df):
    key = df[["state_fips", "county_fips"]]
    assert not key.duplicated().any(), f"{key.duplicated().sum()} duplicate (state_fips, county_fips)"


def test_row_count_matches_metadata(df, data_dir):
    meta = json.loads((data_dir / "acs_metadata.json").read_text())
    assert len(df) > 0
    assert len(df) == meta["total_records"], f"CSV rows {len(df)} != metadata total_records {meta['total_records']}"


def test_metadata_variables_cover_columns(data_dir):
    meta = json.loads((data_dir / "acs_metadata.json").read_text())
    for col in REQUIRED_COLUMNS:
        assert col in meta["variables"], f"metadata missing variable {col}"


def test_manifest_is_valid_json(models_dir):
    manifest = json.loads((models_dir / "registry_manifest.json").read_text())
    assert manifest, "registry_manifest.json is empty"

import json

import pandas as pd
import pytest

REQUIRED_COLUMNS = ["nct_id", "title", "condition", "phase", "sponsor_class", "enrollment_count"]
ALL_COLUMNS = [
    "nct_id", "title", "condition", "phase", "overall_status", "enrollment_count",
    "lead_sponsor", "sponsor_class", "start_date", "completion_date", "study_type",
    "intervention_type", "locations",
]
# phase and intervention_type are legitimately sparse; all others must be populated
SPARSE_OK = {"phase", "intervention_type"}
VALID_PHASES = ["PHASE1", "PHASE2", "PHASE3", "PHASE4", "EARLY_PHASE1", "NA",
                "PHASE1, PHASE2", "PHASE2, PHASE3"]


@pytest.fixture
def csv_path(data_dir):
    return data_dir / "clinical_trials.csv"


@pytest.fixture
def df(csv_path):
    return pd.read_csv(csv_path)


def test_data_file_exists(csv_path):
    assert csv_path.exists(), "Data file missing"


def test_data_has_records(df):
    assert len(df) >= 400, f"Expected >=400 trials, got {len(df)}"


def test_required_columns(df):
    for col in REQUIRED_COLUMNS:
        assert col in df.columns, f"Missing column: {col}"


def test_nct_ids_start_with_nct(df):
    assert df["nct_id"].str.startswith("NCT").all(), "All NCT IDs must start with NCT"


def test_nct_ids_are_11_chars(df):
    assert df["nct_id"].str.len().eq(11).all(), "NCT IDs must be 11 characters"


def test_figures_exist(figures_dir):
    required_figs = [
        "phase_distribution.png", "sponsor_distribution.png", "enrollment_analysis.png",
        "condition_frequency.png", "study_intervention.png", "geographic_spread.png",
    ]
    for fig in required_figs:
        assert (figures_dir / fig).exists(), f"Missing figure: {fig}"


def test_phases_are_valid(df):
    phases = df["phase"].dropna().replace("", pd.NA).dropna()
    for phase in phases.unique():
        assert phase in VALID_PHASES, f"Unexpected phase: {phase}"


def test_schema_all_columns_present(df):
    missing = [c for c in ALL_COLUMNS if c not in df.columns]
    assert not missing, f"Missing columns: {missing}"


def test_no_fully_null_column(df):
    for col in ALL_COLUMNS:
        assert df[col].notna().any(), f"Column {col} is entirely null"


def test_required_columns_have_no_nulls(df):
    for col in set(ALL_COLUMNS) - SPARSE_OK:
        assert df[col].notna().all(), f"Column {col} has {df[col].isna().sum()} nulls"


def test_nct_ids_unique(df):
    dups = df.loc[df["nct_id"].duplicated(), "nct_id"].tolist()
    assert not dups, f"Duplicate nct_id values: {dups[:5]}"


def test_enrollment_non_negative(df):
    assert (df["enrollment_count"] >= 0).all(), "enrollment_count must be >= 0"


def test_row_count_matches_metadata(df, data_dir):
    meta = json.loads((data_dir / "trial_metadata.json").read_text())
    assert len(df) > 0
    assert len(df) == meta["total_records"], f"CSV rows {len(df)} != metadata total_records {meta['total_records']}"


def test_nct_id_format(df):
    bad = df.loc[~df["nct_id"].str.match(r"^NCT\d{8}$"), "nct_id"].tolist()
    assert not bad, f"Malformed NCT ids: {bad[:5]}"


def test_parse_study_real_fixture():
    """Parser test on a real (location-list-trimmed) ClinicalTrials.gov v2 response."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    from fetch_trials import COLUMNS, is_valid, parse_study

    payload = json.loads((Path(__file__).parent / "fixtures" / "ct_sample.json").read_text())
    rows = [parse_study(s, "2026-01-01T00:00:00+00:00") for s in payload["studies"]]
    assert len(rows) == 3
    first = rows[0]
    assert list(first) == COLUMNS
    assert first["nct_id"] == "NCT06805825"
    assert first["overall_status"] == "RECRUITING"
    assert first["phase"] == "PHASE1"
    assert first["sponsor_class"] == "INDUSTRY"
    assert first["enrollment_count"] == 67
    assert first["countries"] == "United States"
    assert rows[1]["phase"] == "PHASE1, PHASE2"
    assert all(is_valid(r) for r in rows)


def test_metrics_report_matches_data(df, project_root):
    m = json.loads((project_root / "reports" / "metrics.json").read_text())
    assert m["n_records"] == len(df)
    assert m["endpoint"].startswith("https://clinicaltrials.gov/api/v2")


def test_breakdowns_match_csv():
    import json
    import os

    import pandas as pd

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "reports", "metrics.json")) as fh:
        m = json.load(fh)
    df = pd.read_csv(os.path.join(root, "data", "clinical_trials.csv"))
    b = m["breakdowns"]
    assert sum(b["phase"].values()) == len(df)
    assert b["phase"]["(none)"] == int(df["phase"].isna().sum())
    assert b["phase"]["PHASE2"] == int((df["phase"] == "PHASE2").sum())
    assert b["intervention_type"]["DRUG"] == int((df["intervention_type"] == "DRUG").sum())
    assert b["study_type"]["INTERVENTIONAL"] == int((df["study_type"] == "INTERVENTIONAL").sum())

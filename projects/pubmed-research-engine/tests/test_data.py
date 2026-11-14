import sys
from pathlib import Path

import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from fetch_pubmed import build_metrics, parse_articles

CSV = PROJECT_ROOT / "data" / "pubmed_abstracts.csv"


@pytest.fixture(scope="module")
def df():
    assert CSV.exists(), "Data file missing"
    return pd.read_csv(CSV)


def test_data_has_records(df):
    assert len(df) >= 400, f"Expected >=400 abstracts, got {len(df)}"


def test_required_columns(df):
    for col in ["pmid", "title", "abstract", "journal", "year", "fetched_at"]:
        assert col in df.columns, f"Missing column: {col}"


def test_data_quality(df):
    assert df["title"].notna().all(), "All abstracts must have titles"
    assert df["abstract"].notna().sum() > 100, "Too few abstracts with text"
    assert df["abstract"].notna().all()
    assert df["pmid"].is_unique


def test_figures_exist():
    for fig in [
        "publication_timeline.png", "journal_distribution.png",
        "abstract_length_distribution.png", "author_count_distribution.png",
        "mesh_terms.png", "title_keywords.png",
    ]:
        assert (PROJECT_ROOT / "figures" / fig).exists(), f"Missing figure: {fig}"


def test_metrics_match_csv(df):
    import json

    m = json.loads((PROJECT_ROOT / "reports" / "metrics.json").read_text())
    assert m["n_records"] == len(df)
    assert m["date_min"] == df["pub_date"].min()
    assert m["date_max"] == df["pub_date"].max()


def test_parse_real_efetch_xml():
    xml = (PROJECT_ROOT / "tests" / "fixtures" / "pubmed_sample.xml").read_bytes()
    recs = parse_articles(xml, "T")
    assert len(recs) == 3
    for r in recs:
        assert r["pmid"].isdigit() and r["title"] and r["abstract"] and r["journal"]
        assert r["year"].isdigit() and r["pub_date"].startswith(r["year"])
        assert r["author_count"] >= 0 and r["fetched_at"] == "T"
    assert len({r["pmid"] for r in recs}) == 3
    assert build_metrics(recs, "q")["n_records"] == 3

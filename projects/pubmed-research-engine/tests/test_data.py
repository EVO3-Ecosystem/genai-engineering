import sys
from pathlib import Path

import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from fetch_pubmed import (
    build_metrics,
    month_windows,
    parse_articles,
    select_sample,
    window_quotas,
)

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


def test_no_journal_exceeds_five_percent(df):
    assert df["journal"].value_counts().max() <= max(1, int(0.05 * 500))


def test_sample_spans_several_months(df):
    assert df["pub_date"].str[:7].nunique() >= 5


def test_window_quotas_equal_and_exact():
    q = window_quotas(500, 6)
    assert sum(q) == 500 and max(q) - min(q) <= 1


def test_month_windows_are_contiguous():
    from datetime import date, timedelta
    from itertools import pairwise

    wins = month_windows(6, today=date(2026, 11, 14))
    assert len(wins) == 6 and wins[-1][1] == date(2026, 11, 14)
    for (_, e1), (s2, _) in pairwise(wins):
        assert s2 - e1 == timedelta(days=1)


def test_select_sample_caps_journals_and_fills_shortfall():
    def rec(i, j):
        return {"pmid": str(i), "journal": j}

    w1 = [rec(i, "A") for i in range(10)] + [rec(100 + i, "B") for i in range(10)]
    w2 = [rec(200 + i, "C") for i in range(3)]
    out = select_sample([w1, w2], [6, 6], journal_cap=4)
    from collections import Counter

    c = Counter(r["journal"] for r in out)
    assert max(c.values()) <= 4
    assert len(out) == 11  # 4 A + 4 B (cap) + 3 C; no padding beyond available candidates
    assert len({r["pmid"] for r in out}) == len(out)


def test_mesh_count_claim_backed_by_metrics(df):
    import json

    m = json.loads((PROJECT_ROOT / "reports" / "metrics.json").read_text())
    assert m["n_with_mesh_headings"] == int((df["mesh_count"] > 0).sum())
    assert m["n_unique_journals"] == df["journal"].nunique()

import json

import pandas as pd
import pytest

REQUIRED_COLUMNS = ["title", "abstract", "primary_category"]
ALL_COLUMNS = ["id", "title", "authors", "abstract", "published", "updated", "primary_category", "categories", "fetched_at"]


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


def test_ids_unique(df):
    assert df["id"].is_unique, "duplicate arXiv ids"


def test_dates_parse_and_not_future(df):
    pub = pd.to_datetime(df["published"], utc=True)
    assert pub.notna().all()
    assert pub.max() <= pd.Timestamp.now(tz="UTC") + pd.Timedelta(days=1)


def test_abstracts_nonempty(df):
    assert (df["abstract"].str.len() > 50).all()


def test_metrics_match_data(df, project_root):
    m = json.loads((project_root / "reports" / "metrics.json").read_text())
    assert m["n_records"] == len(df)
    assert m["category_counts"] == df["primary_category"].value_counts().to_dict()
    assert m["date_min"] == pd.to_datetime(df["published"], utc=True).min().strftime("%Y-%m-%d")


def _load_fetcher(project_root):
    """Load this project's src/fetch_arxiv.py under a unique module name.

    The RAG project also ships a src/fetch_arxiv.py; importing both by their bare name
    would share one sys.modules entry and make the tests order-dependent.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "arxiv_classifier_fetch_arxiv", project_root / "src" / "fetch_arxiv.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_parse_feed_fixture(project_root):
    fetcher = _load_fetcher(project_root)
    COLUMNS, parse_feed = fetcher.COLUMNS, fetcher.parse_feed

    xml = (project_root / "tests" / "fixtures" / "arxiv_sample.xml").read_bytes()
    recs = parse_feed(xml, "2026-01-01T00:00:00Z")
    assert len(recs) == 3
    for r in recs:
        assert list(r) == COLUMNS
        assert r["id"] and "arxiv.org" not in r["id"]
        assert r["title"] and r["abstract"] and r["primary_category"]
        assert r["categories"].split(";")[0]
        assert r["published"].endswith("Z")
        assert "\n" not in r["title"]


def test_sample_spans_about_four_weeks_with_equal_daily_quota(df):
    days = pd.to_datetime(df["published"], utc=True).dt.strftime("%Y-%m-%d")
    counts = days.value_counts()
    assert counts.index.nunique() >= 20
    assert counts.max() <= 20
    span = (pd.to_datetime(days.max()) - pd.to_datetime(days.min())).days
    assert span >= 20


def test_day_query_uses_submitted_date_window(project_root):
    from datetime import date

    fetcher = _load_fetcher(project_root)
    day_query, recent_days = fetcher.day_query, fetcher.recent_days

    q = day_query(date(2026, 11, 12))
    assert "submittedDate:[202611120000 TO 202611122359]" in q and "cat:cs.LG" in q
    days = recent_days(28, date(2026, 11, 12))
    assert len(days) == 28 and days[-1] == date(2026, 11, 12) and days[0] == date(2026, 10, 16)

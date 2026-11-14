"""Contract tests for the live arXiv corpus (data/corpus.csv) and the generated figures."""

import re

import pandas as pd
import pytest

COLUMNS = ["id", "title", "abstract", "categories", "published", "fetched_at"]
# Thresholds from the real 2026-11-14 fetch: 2746 papers over 54 days. Margins: fetch can return
# fewer on quiet days, so 1500 papers / 21 days still prove a multi-week, non-trivial corpus.
MIN_PAPERS = 1500
MIN_SPAN_DAYS = 21


@pytest.fixture
def corpus(data_dir):
    path = data_dir / "corpus.csv"
    assert path.exists(), "data/corpus.csv missing: run `python src/fetch_arxiv.py`"
    return pd.read_csv(path, dtype=str).fillna("")


def test_columns(corpus):
    assert list(corpus.columns) == COLUMNS


def test_enough_unique_papers(corpus):
    assert corpus["id"].is_unique, "duplicate arXiv ids"
    assert len(corpus) >= MIN_PAPERS, f"only {len(corpus)} papers"


def test_no_empty_fields(corpus):
    for col in COLUMNS:
        assert (corpus[col].str.strip() != "").all(), f"empty values in {col}"


def test_id_and_category_format(corpus):
    assert corpus["id"].str.fullmatch(r"\d{4}\.\d{4,5}|[a-z\-]+(\.[A-Z]{2})?/\d{7}").all()
    wanted = {"cs.CL", "cs.IR", "cs.LG", "cs.AI"}
    assert all(wanted & set(c.split(";")) for c in corpus["categories"]), "paper outside the queried categories"


def test_date_span_is_weeks_not_days(corpus):
    pub = pd.to_datetime(corpus["published"])
    assert (pub.max() - pub.min()).days >= MIN_SPAN_DAYS
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", corpus["fetched_at"].iloc[0])


def test_abstract_lengths_plausible(corpus):
    words = corpus["abstract"].str.split().str.len()
    assert words.median() > 80 and words.min() >= 5


def test_figures_exist(figures_dir):
    for fig in ["abstract_length_distribution.png", "category_distribution.png", "papers_per_day.png",
                "eval_retrieval.png", "latency.png"]:
        assert (figures_dir / fig).stat().st_size > 1000, f"Missing figure: {fig}"

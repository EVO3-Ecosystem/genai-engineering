import json

import pytest


@pytest.fixture
def stats(data_dir):
    path = data_dir / "corpus_stats.json"
    assert path.exists(), "Data file missing"
    return json.loads(path.read_text())


def test_data_file_exists(data_dir):
    assert (data_dir / "corpus_stats.json").exists(), "Data file missing"


def test_data_has_records(stats):
    assert stats.get("total_docs", 0) > 100, f"Expected >100 docs, got {stats.get('total_docs', 0)}"


def test_data_quality(stats):
    assert "top_categories" in stats, "Corpus stats must have top_categories"


def test_figures_exist(figures_dir):
    for fig in ["tsne_embeddings.png", "category_distribution.png"]:
        assert (figures_dir / fig).exists(), f"Missing figure: {fig}"


def test_corpus_stats_schema(stats):
    required = ["total_docs", "unique_categories", "avg_length", "median_length", "std_length",
                "min_length", "max_length", "top_categories", "year_distribution"]
    missing = [k for k in required if k not in stats]
    assert not missing, f"corpus_stats.json missing keys: {missing}"
    assert stats["min_length"] <= stats["median_length"] <= stats["max_length"]


def test_corpus_stats_consistent(stats):
    cats = stats["top_categories"]
    assert len(cats) > 0
    # docs can carry several categories, so only each single count is bounded by total_docs
    assert all(c <= stats["total_docs"] for _, c in cats), "a top_categories count exceeds total_docs"
    assert len(cats) <= stats["unique_categories"]
    assert sum(stats["year_distribution"].values()) == stats["total_docs"], \
        "year_distribution does not sum to total_docs"


def test_latency_stats_schema(data_dir):
    lat = json.loads((data_dir / "latency_stats.json").read_text())
    for key in ["p50", "p95", "p99", "all"]:
        assert key in lat, f"latency_stats.json missing {key}"
    assert len(lat["all"]) > 0
    assert lat["p50"] <= lat["p95"] <= lat["p99"], "latency percentiles not monotonic"


def test_query_benchmarks_schema(data_dir):
    rows = json.loads((data_dir / "query_benchmarks.json").read_text())
    assert isinstance(rows, list) and len(rows) > 0, "query_benchmarks.json must be a non-empty list"
    required = ["query", "retrieval_ms", "rerank_ms", "total_ms", "top_doc", "top_confidence"]
    for i, row in enumerate(rows):
        for key in required:
            assert key in row, f"benchmark row {i} missing {key}"
        assert row["query"], f"benchmark row {i} has empty query"
    queries = [r["query"] for r in rows]
    assert len(queries) == len(set(queries)), "duplicate benchmark queries"

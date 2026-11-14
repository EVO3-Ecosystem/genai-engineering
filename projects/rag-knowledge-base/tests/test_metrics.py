"""reports/metrics.json must describe the real corpus, pinned models, and honest eval results."""

import json

import pandas as pd
import pytest
from config import ARTIFACTS, CORPUS_CSV, EMBEDDING_REVISION, METRICS, RERANK_REVISION

REQUIRED = ["n_records", "endpoint", "query", "fetched_at_utc", "date_min", "date_max", "models",
            "headline", "eval"]


@pytest.fixture
def metrics():
    assert METRICS.exists(), "reports/metrics.json missing: run `make eval`"
    return json.loads(METRICS.read_text(encoding="utf-8"))


@pytest.fixture
def corpus():
    return pd.read_csv(CORPUS_CSV, dtype=str).fillna("")


def test_schema(metrics):
    assert [k for k in REQUIRED if k not in metrics] == []
    assert metrics["endpoint"].startswith("https://export.arxiv.org/")


def test_matches_corpus(metrics, corpus):
    assert metrics["n_records"] == len(corpus)
    assert metrics["date_min"] == corpus["published"].min()[:10]
    assert metrics["date_max"] == corpus["published"].max()[:10]
    assert metrics["fetched_at_utc"] == corpus["fetched_at"].max()


def test_model_revisions_pinned(metrics):
    assert metrics["models"]["embedding"]["revision"] == EMBEDDING_REVISION
    assert metrics["models"]["reranker"]["revision"] == RERANK_REVISION
    assert metrics["models"]["reranker"]["id"] == "cross-encoder/ms-marco-MiniLM-L6-v2"


# Thresholds set from the real 2026-11-14 run (observed in brackets) with margin; do not loosen,
# raise them if retrieval improves.
def test_eval_thresholds(metrics):
    res = metrics["eval"]["results"]
    assert res["title"]["dense"]["recall@10"] >= 0.95            # observed 1.000
    assert res["sentence"]["dense"]["recall@10"] >= 0.55         # observed 0.680
    assert res["all"]["dense"]["recall@5"] >= 0.70               # observed 0.817
    assert res["all"]["dense+rerank"]["mrr"] >= 0.70             # observed 0.809
    assert res["all"]["dense+rerank"]["recall@1"] >= res["all"]["dense"]["recall@1"] - 0.02
    assert res["all"]["dense"]["latency_ms_p95"] < 100           # observed 8.6 ms
    assert res["all"]["dense+rerank"]["latency_ms_p95"] < 5000   # observed 869 ms on CPU
    for mode in res.values():
        for r in mode.values():
            assert r["recall@1"] <= r["recall@5"] <= r["recall@10"] <= 1
            assert r["latency_ms_p50"] <= r["latency_ms_p95"]


def test_readme_block_matches_metrics(metrics):
    from pathlib import Path

    readme = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")
    assert f"{metrics['n_records']} unique arXiv papers" in readme
    assert metrics["headline"] in readme


@pytest.mark.skipif(not (ARTIFACTS / "faiss.index").exists(),
                    reason="artifacts/ not built (run `make index`); CI builds it before tests")
def test_run_evals_reproduces_metrics(metrics, tmp_path, monkeypatch):
    """Re-run run_evals on the first 40 golden queries; ranks must equal those stored in metrics.json."""
    import run_evals

    out = tmp_path / "metrics.json"
    monkeypatch.setattr(run_evals, "METRICS", out)
    assert run_evals.main(limit=40) == 0
    fresh = json.loads(out.read_text())
    for key in ("n_records", "date_min", "date_max", "fetched_at_utc", "models"):
        assert fresh[key] == metrics[key]
    for mode, ranks in fresh["eval"]["per_query_rank"].items():
        assert len(ranks) == 40
        for qid, rank in ranks.items():
            assert metrics["eval"]["per_query_rank"][mode][qid] == rank, f"{mode} {qid}"
    # aggregate metrics recompute from the stored per-query ranks
    stored = metrics["eval"]["per_query_rank"]["dense+rerank"]
    recall5 = sum(1 for r in stored.values() if r is not None and r <= 5) / len(stored)
    assert metrics["eval"]["results"]["all"]["dense+rerank"]["recall@5"] == pytest.approx(recall5, abs=1e-4)

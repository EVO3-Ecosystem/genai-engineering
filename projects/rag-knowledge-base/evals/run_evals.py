"""Evaluate retrieval on the golden set and write reports/metrics.json.

Metrics (self-retrieval benchmark: query = title or held-out abstract sentence,
relevant = its own paper): recall@1/5/10, MRR, category-consistency@k, p50/p95
end-to-end latency (query embedding + FAISS [+ rerank]), each with and without
cross-encoder reranking (top-20 candidates).

For "sentence" queries the held-out sentence is removed from that paper's indexed
text. The eval index therefore reuses artifacts/embeddings.npy for all other papers
and re-embeds only the masked papers; it is held in memory and not saved.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import faiss
import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from build_index import embed, load_embedder
from config import (
    ARTIFACTS,
    CORPUS_CSV,
    EMBEDDING_MODEL,
    EMBEDDING_REVISION,
    GOLDEN,
    METRICS,
    RERANK_CANDIDATES,
    RERANK_MODEL,
    RERANK_REVISION,
    doc_text,
)
from fetch_arxiv import CAT_QUERY, ENDPOINT
from retriever import Retriever

KS = (1, 5, 10)


def load_golden() -> list[dict]:
    if not GOLDEN.exists():
        raise SystemExit(f"{GOLDEN} missing; run `python evals/build_golden.py`")
    return [json.loads(line) for line in GOLDEN.read_text(encoding="utf-8").splitlines() if line.strip()]


def pct(values: list[float], q: float) -> float:
    return float(np.percentile(values, q))


def summarize(ranks: list[int | None], cat_hits: dict[int, list[float]], lat_ms: list[float]) -> dict:
    n = len(ranks)
    out = {"n_queries": n}
    for k in KS:
        out[f"recall@{k}"] = round(sum(1 for r in ranks if r is not None and r <= k) / n, 4)
    out["mrr"] = round(sum(1 / r for r in ranks if r is not None) / n, 4)
    for k in KS:
        out[f"category_consistency@{k}"] = round(float(np.mean(cat_hits[k])), 4)
    out["latency_ms_p50"] = round(pct(lat_ms, 50), 2)
    out["latency_ms_p95"] = round(pct(lat_ms, 95), 2)
    return out


def main(limit: int | None = None) -> int:
    corpus = pd.read_csv(CORPUS_CSV, dtype=str).fillna("")
    golden = load_golden()
    pos = {pid: i for i, pid in enumerate(corpus["id"])}
    missing = {g["expected_doc_ids"][0] for g in golden} - set(pos)
    if missing:
        raise SystemExit(f"{len(missing)} golden ids not in corpus; rerun evals/build_golden.py")
    meta = json.loads((ARTIFACTS / "index_meta.json").read_text())
    if meta["n_vectors"] != len(corpus) or meta["ids"] != corpus["id"].tolist():
        raise SystemExit("artifacts index does not match corpus.csv; rebuild with `python src/build_index.py`")

    embeddings = np.load(ARTIFACTS / "embeddings.npy")
    embedder = load_embedder()
    masked = {}
    for g in golden:
        if g["query_type"] == "sentence":
            i = pos[g["expected_doc_ids"][0]]
            abstract = corpus.at[i, "abstract"].replace(g["held_out_sentence"], "").strip()
            masked[i] = doc_text(corpus.at[i, "title"], abstract)
    idx_list = sorted(masked)
    embeddings[idx_list] = embed(embedder, [masked[i] for i in idx_list])
    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    r = Retriever(index=index, corpus=corpus, use_reranker=True)
    r.embedder = embedder
    primary = corpus["categories"].str.split(";").str[0].tolist()
    r.dense("warm-up", RERANK_CANDIDATES)
    r.rerank("warm-up", [(0, 0.0)], masked)

    queries = golden[:limit] if limit else golden
    per_query: dict[str, dict[str, int | None]] = {}
    raw: dict[str, list[dict]] = {}
    for mode in ("dense", "dense+rerank"):
        raw[mode] = []
        for g in queries:
            target = pos[g["expected_doc_ids"][0]]
            t0 = time.perf_counter()
            hits = r.dense(g["query"], RERANK_CANDIDATES)
            if mode == "dense+rerank":
                hits = r.rerank(g["query"], hits, masked)
            lat = (time.perf_counter() - t0) * 1000
            order = [i for i, _ in hits]
            rank = order.index(target) + 1 if target in order[:10] else None
            others = [i for i in order if i != target]
            cat = {k: float(np.mean([primary[i] == g["primary_category"] for i in others[:k]])) if others else 0.0
                   for k in KS}
            raw[mode].append({"qtype": g["query_type"], "rank": rank, "lat": lat, "cat": cat})
            per_query.setdefault(mode, {})[g["id"]] = rank

    results: dict[str, dict] = {}
    for qtype in ("title", "sentence", "all"):
        for mode, rows in raw.items():
            sub = [x for x in rows if qtype == "all" or x["qtype"] == qtype]
            if not sub:
                continue
            results.setdefault(qtype, {})[mode] = summarize(
                [x["rank"] for x in sub], {k: [x["cat"][k] for x in sub] for k in KS}, [x["lat"] for x in sub])
            print(f"{qtype:9s} {mode:13s} {results[qtype][mode]}", file=sys.stderr)

    fetched = corpus["fetched_at"].max()
    published = corpus["published"]
    all_rr = results["all"]["dense+rerank"]
    all_d = results["all"]["dense"]
    headline = (f"Self-retrieval recall@5 {all_d['recall@5']:.3f} dense -> {all_rr['recall@5']:.3f} reranked "
                f"on {all_d['n_queries']} queries over {len(corpus)} arXiv papers")
    metrics = {
        "n_records": len(corpus),
        "endpoint": ENDPOINT,
        "query": f"{CAT_QUERY} AND submittedDate window, one-day windows, newest first",
        "fetched_at_utc": fetched,
        "date_min": published.min()[:10],
        "date_max": published.max()[:10],
        "models": {
            "embedding": {"id": EMBEDDING_MODEL, "revision": EMBEDDING_REVISION, "dim": int(embeddings.shape[1]),
                          "index": "faiss.IndexFlatIP over L2-normalised vectors (cosine)"},
            "reranker": {"id": RERANK_MODEL, "revision": RERANK_REVISION, "candidates": RERANK_CANDIDATES},
        },
        "headline": headline,
        "eval": {
            "benchmark": "self-retrieval benchmark: query = title (or held-out abstract sentence), "
                         "relevant = its own paper; category-consistency@k is a secondary proxy",
            "golden_file": "evals/golden.jsonl",
            "n_golden_papers": len({g["expected_doc_ids"][0] for g in golden}),
            "evaluated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "environment": {"python": platform.python_version(), "torch": torch.__version__,
                            "faiss": faiss.__version__, "device": "cpu", "cpu_threads": torch.get_num_threads()},
            "results": results,
            "per_query_rank": per_query,
        },
    }
    METRICS.parent.mkdir(parents=True, exist_ok=True)
    METRICS.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {METRICS}\n{headline}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=None, help="only evaluate the first N golden rows")
    sys.exit(main(ap.parse_args().limit))

"""Shared paths and pinned model identifiers for the RAG knowledge base."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS_CSV = ROOT / "data" / "corpus.csv"
ARTIFACTS = ROOT / "artifacts"  # gitignored; rebuilt by `make index`
GOLDEN = ROOT / "evals" / "golden.jsonl"
METRICS = ROOT / "reports" / "metrics.json"
FIGURES = ROOT / "figures"

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
# Commit SHA of the model repo on the Hugging Face Hub (resolved 2026-11-14, pinned for reproducibility).
EMBEDDING_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L6-v2"
RERANK_REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
RERANK_CANDIDATES = 20


def doc_text(title: str, abstract: str) -> str:
    """Text that is embedded and reranked for one paper."""
    return f"{title}. {abstract}"

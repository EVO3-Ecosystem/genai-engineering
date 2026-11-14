"""Embed title+abstract of every paper and build a FAISS inner-product index.

Embeddings are L2-normalised, so inner product equals cosine similarity.
Outputs go to artifacts/ (gitignored, rebuilt by `make index`):
    faiss.index, embeddings.npy, index_meta.json
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

import faiss
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

from config import ARTIFACTS, CORPUS_CSV, EMBEDDING_MODEL, EMBEDDING_REVISION, doc_text


def load_corpus() -> pd.DataFrame:
    if not CORPUS_CSV.exists():
        raise SystemExit(f"{CORPUS_CSV} missing; run `python src/fetch_arxiv.py` first")
    df = pd.read_csv(CORPUS_CSV, dtype=str).fillna("")
    if df.empty:
        raise SystemExit("corpus.csv is empty")
    return df


def load_embedder() -> SentenceTransformer:
    return SentenceTransformer(EMBEDDING_MODEL, revision=EMBEDDING_REVISION, device="cpu")


def embed(model: SentenceTransformer, texts: list[str]) -> np.ndarray:
    vecs = model.encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vecs, dtype="float32")


def main() -> int:
    df = load_corpus()
    model = load_embedder()
    texts = [doc_text(t, a) for t, a in zip(df["title"], df["abstract"], strict=True)]
    print(f"Embedding {len(texts)} papers with {EMBEDDING_MODEL}@{EMBEDDING_REVISION[:8]}", file=sys.stderr)
    vecs = embed(model, texts)
    index = faiss.IndexFlatIP(vecs.shape[1])
    index.add(vecs)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(ARTIFACTS / "faiss.index"))
    np.save(ARTIFACTS / "embeddings.npy", vecs)
    (ARTIFACTS / "index_meta.json").write_text(json.dumps({
        "n_vectors": int(index.ntotal),
        "dim": int(vecs.shape[1]),
        "embedding_model": EMBEDDING_MODEL,
        "embedding_revision": EMBEDDING_REVISION,
        "built_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ids": df["id"].tolist(),
    }) + "\n", encoding="utf-8")
    print(f"Index: {index.ntotal} vectors, dim={vecs.shape[1]} -> {ARTIFACTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

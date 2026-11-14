"""Dense retrieval over the FAISS index, with optional cross-encoder reranking."""

from __future__ import annotations

import json

import faiss
import numpy as np
import pandas as pd
from sentence_transformers import CrossEncoder, SentenceTransformer

from config import (
    ARTIFACTS,
    CORPUS_CSV,
    EMBEDDING_MODEL,
    EMBEDDING_REVISION,
    RERANK_CANDIDATES,
    RERANK_MODEL,
    RERANK_REVISION,
    doc_text,
)


class Retriever:
    def __init__(self, index: faiss.Index | None = None, corpus: pd.DataFrame | None = None,
                 use_reranker: bool = True):
        if corpus is None:
            corpus = pd.read_csv(CORPUS_CSV, dtype=str).fillna("")
        self.corpus = corpus
        if index is None:
            path = ARTIFACTS / "faiss.index"
            if not path.exists():
                raise FileNotFoundError(f"{path} missing; run `python src/build_index.py`")
            index = faiss.read_index(str(path))
            n = json.loads((ARTIFACTS / "index_meta.json").read_text())["n_vectors"]
            if n != len(corpus):
                raise RuntimeError(f"index has {n} vectors but corpus has {len(corpus)} rows; rebuild the index")
        self.index = index
        self.embedder = SentenceTransformer(EMBEDDING_MODEL, revision=EMBEDDING_REVISION, device="cpu")
        self.reranker = (CrossEncoder(RERANK_MODEL, revision=RERANK_REVISION, device="cpu")
                         if use_reranker else None)

    def dense(self, query: str, k: int) -> list[tuple[int, float]]:
        q = self.embedder.encode([query], normalize_embeddings=True, show_progress_bar=False)
        scores, idx = self.index.search(np.asarray(q, dtype="float32"), k)
        return [(int(i), float(s)) for i, s in zip(idx[0], scores[0], strict=True) if i >= 0]

    def rerank(self, query: str, hits: list[tuple[int, float]], texts: dict[int, str] | None = None
               ) -> list[tuple[int, float]]:
        if self.reranker is None:
            raise RuntimeError("reranker not loaded")
        rows = self.corpus
        pairs = [(query, (texts or {}).get(i) or doc_text(rows.at[i, "title"], rows.at[i, "abstract"]))
                 for i, _ in hits]
        scores = self.reranker.predict(pairs, show_progress_bar=False)
        order = np.argsort(-np.asarray(scores))
        return [(hits[j][0], float(scores[j])) for j in order]

    def search(self, query: str, k: int = 5, rerank: bool = True) -> list[dict]:
        hits = self.dense(query, max(k, RERANK_CANDIDATES) if rerank else k)
        if rerank:
            hits = self.rerank(query, hits)
        out = []
        for rank, (i, score) in enumerate(hits[:k], 1):
            row = self.corpus.iloc[i]
            out.append({"rank": rank, "score": score, "id": row["id"], "title": row["title"],
                        "abstract": row["abstract"], "categories": row["categories"],
                        "published": row["published"], "url": f"https://arxiv.org/abs/{row['id']}"})
        return out

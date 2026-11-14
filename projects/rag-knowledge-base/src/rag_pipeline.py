"""End-to-end CLI: query -> dense retrieve -> cross-encoder rerank -> cited extractive answer.

    python src/rag_pipeline.py --query "retrieval augmented generation" --k 5
"""

from __future__ import annotations

import argparse

from generator import generate_answer
from retriever import Retriever


def run(query: str, k: int = 5, retriever: Retriever | None = None) -> str:
    retriever = retriever or Retriever()
    return generate_answer(query, retriever.search(query, k=k, rerank=True))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--query", required=True)
    ap.add_argument("--k", type=int, default=5)
    args = ap.parse_args()
    print(run(args.query, args.k))


if __name__ == "__main__":
    main()

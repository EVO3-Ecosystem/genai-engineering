"""Derive the golden set from the corpus itself (no hand-written queries).

BENCHMARK DEFINITION (self-retrieval benchmark: query = title / held-out sentence,
relevant = its own paper). For N papers sampled with a fixed seed, two queries each:
  * query_type "title":    the paper title; relevant doc = that paper.
  * query_type "sentence": the last abstract sentence; that sentence is removed from the
    indexed text of its paper at eval time (see run_evals.py), so it is a held-out query.
Optional secondary metric, category-consistency@k, uses the paper's primary category.
These are proxy tasks: they measure whether retrieval can recover a paper from its own
words, not human-judged topical relevance.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from config import CORPUS_CSV, GOLDEN  # noqa: E402

MIN_SENTENCE_WORDS = 10
MIN_SENTENCES = 3


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text) if s.strip()]


def build(df: pd.DataFrame, n_papers: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    eligible = []
    for row in df.itertuples():
        sents = split_sentences(row.abstract)
        if len(sents) >= MIN_SENTENCES and len(sents[-1].split()) >= MIN_SENTENCE_WORDS and row.title:
            eligible.append((row, sents))
    if len(eligible) < n_papers:
        raise SystemExit(f"only {len(eligible)} eligible papers, need {n_papers}")
    rows = []
    for row, sents in rng.sample(eligible, n_papers):
        primary = row.categories.split(";")[0]
        base = {"expected_doc_ids": [row.id], "primary_category": primary}
        rows.append({"id": f"{row.id}#title", "query_type": "title", "query": row.title, **base})
        rows.append({"id": f"{row.id}#sentence", "query_type": "sentence", "query": sents[-1],
                     "held_out_sentence": sents[-1], **base})
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n-papers", type=int, default=300)
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args(argv)
    df = pd.read_csv(CORPUS_CSV, dtype=str).fillna("")
    rows = build(df, args.n_papers, args.seed)
    GOLDEN.parent.mkdir(parents=True, exist_ok=True)
    GOLDEN.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"Wrote {len(rows)} golden queries ({args.n_papers} papers x 2) -> {GOLDEN}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

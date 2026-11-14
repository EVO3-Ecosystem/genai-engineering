"""The golden set must be derived from the corpus, and reproducible from it."""

import json

import pandas as pd
from build_golden import build
from config import CORPUS_CSV, GOLDEN


def _golden():
    return [json.loads(line) for line in GOLDEN.read_text(encoding="utf-8").splitlines()]


def test_golden_rows_come_from_corpus():
    corpus = pd.read_csv(CORPUS_CSV, dtype=str).fillna("").set_index("id")
    rows = _golden()
    assert len(rows) >= 400
    for g in rows:
        (pid,) = g["expected_doc_ids"]
        assert pid in corpus.index
        if g["query_type"] == "title":
            assert g["query"] == corpus.at[pid, "title"]
        else:
            assert g["query_type"] == "sentence" and g["query"] in corpus.at[pid, "abstract"]


def test_golden_is_reproducible():
    corpus = pd.read_csv(CORPUS_CSV, dtype=str).fillna("")
    assert build(corpus, 300, 13) == _golden()

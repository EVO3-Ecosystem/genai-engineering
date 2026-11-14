"""Train and evaluate document classifiers on data/processed/cleaned_documents.parquet.

Models (same stratified split, fixed seed):
  1. TF-IDF (1-2 grams) + logistic regression
  2. sentence-transformers/all-MiniLM-L6-v2 embeddings (from the Hugging Face Hub) + logistic regression

Writes reports/metrics.json (all numbers computed here), reports/predictions.csv
and reports/split.json.  Fails loudly when the dataset is missing or too small.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

PROJECT = Path(__file__).resolve().parent.parent
DATA = PROJECT / "data" / "processed" / "cleaned_documents.parquet"
MANIFEST = PROJECT / "data" / "dataset_manifest.json"
REPORTS = PROJECT / "reports"
MODELS = PROJECT / "models"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
SEED = 42
TEST_SIZE = 0.2


def split_ids(df: pd.DataFrame, seed: int = SEED, test_size: float = TEST_SIZE):
    """Stratified split by label; returns (train_df, test_df)."""
    return train_test_split(df, test_size=test_size, random_state=seed, stratify=df["label"])


def score(y_true, y_pred, labels: list[str], sources) -> dict:
    per_class = f1_score(y_true, y_pred, labels=labels, average=None, zero_division=0)
    yt = np.asarray(y_true)
    yp = np.asarray(y_pred)
    src = np.asarray(sources)
    return {
        "accuracy": round(float(accuracy_score(yt, yp)), 4),
        "macro_f1": round(float(f1_score(yt, yp, labels=labels, average="macro", zero_division=0)), 4),
        "per_class_f1": {l: round(float(v), 4) for l, v in zip(labels, per_class)},
        "per_source_accuracy": {s: round(float(accuracy_score(yt[src == s], yp[src == s])), 4) for s in sorted(set(src))},
        "labels": labels,
        "confusion_matrix": confusion_matrix(yt, yp, labels=labels).tolist(),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-records", type=int, default=400)
    args = ap.parse_args()
    if not DATA.exists():
        print(f"ERROR: {DATA} missing; run src/fetch_documents.py first", file=sys.stderr)
        return 1
    df = pd.read_parquet(DATA)
    if len(df) < args.min_records:
        print(f"ERROR: only {len(df)} records (< {args.min_records})", file=sys.stderr)
        return 1
    train, test = split_ids(df)
    labels = sorted(df["label"].unique())
    assert not set(train["doc_id"]) & set(test["doc_id"])

    REPORTS.mkdir(exist_ok=True)
    MODELS.mkdir(exist_ok=True)
    models, preds = {}, {}

    tfidf = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, stop_words="english")),
        ("lr", LogisticRegression(max_iter=2000, C=10.0, random_state=SEED)),
    ]).fit(train["text"], train["label"])
    p = tfidf.predict(test["text"])
    preds["tfidf_logreg"] = p
    models["tfidf_logreg"] = {"description": "TF-IDF (1-2 grams, sublinear, English stop words) + logistic regression (C=10)",
                              **score(test["label"], p, labels, test["source"])}
    joblib.dump(tfidf, MODELS / "tfidf_logreg.joblib")

    from sentence_transformers import SentenceTransformer

    enc = SentenceTransformer(EMBEDDING_MODEL)
    emb_train = enc.encode(train["text"].tolist(), batch_size=32, normalize_embeddings=True, show_progress_bar=False)
    emb_test = enc.encode(test["text"].tolist(), batch_size=32, normalize_embeddings=True, show_progress_bar=False)
    lr = LogisticRegression(max_iter=2000, C=10.0, random_state=SEED).fit(emb_train, train["label"])
    p = lr.predict(emb_test)
    preds["minilm_logreg"] = p
    models["minilm_logreg"] = {"description": f"{EMBEDDING_MODEL} sentence embeddings (384-d, normalised) + logistic regression (C=10)",
                               "embedding_model": EMBEDDING_MODEL, **score(test["label"], p, labels, test["source"])}
    joblib.dump(lr, MODELS / "minilm_logreg.joblib")

    manifest = json.loads(MANIFEST.read_text())
    best = max(models, key=lambda m: models[m]["macro_f1"])
    metrics = {
        "n_records": int(len(df)),
        "n_train": int(len(train)),
        "n_test": int(len(test)),
        "n_classes": len(labels),
        "endpoint": manifest["endpoints"],
        "query": manifest["queries"],
        "fetched_at_utc": manifest["fetched_at_utc"],
        "split": {"method": "stratified train_test_split on label", "test_size": TEST_SIZE, "seed": SEED},
        "models": models,
        "headline": (f"{best}: accuracy {models[best]['accuracy']:.3f}, macro-F1 {models[best]['macro_f1']:.3f} "
                     f"on {len(test)} held-out documents ({len(labels)} classes, {len(df)} live-fetched records)"),
    }
    (REPORTS / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    out = test[["doc_id", "source", "label"]].rename(columns={"label": "true_label"}).copy()
    for m, p in preds.items():
        out[f"pred_{m}"] = p
    out.to_csv(REPORTS / "predictions.csv", index=False)
    (REPORTS / "split.json").write_text(json.dumps(
        {"seed": SEED, "train_doc_ids": sorted(train["doc_id"]), "test_doc_ids": sorted(test["doc_id"])}) + "\n")
    print(metrics["headline"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

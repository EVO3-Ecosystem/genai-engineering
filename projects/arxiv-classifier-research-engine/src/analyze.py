"""Regenerate figures and reports/metrics.json from data/arxiv_papers.csv.

All numbers are computed from the fetched data; nothing is hand-typed.
Includes the README's classifier: TF-IDF (title + abstract) + logistic regression
predicting the arXiv primary category on a stratified hold-out split.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.feature_extraction.text import (
    ENGLISH_STOP_WORDS,
    CountVectorizer,
    TfidfVectorizer,
)
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "arxiv_papers.csv"
FIG_DIR = ROOT / "figures"
METRICS = ROOT / "reports" / "metrics.json"
ENDPOINT = "https://export.arxiv.org/api/query"
MIN_CLASS_SUPPORT = 20  # classes with fewer papers are excluded from the classifier
EXTRA_STOP = {"model", "models", "method", "methods", "approach", "paper", "results", "propose",
              "proposed", "based", "using", "use", "show", "new", "work", "performance", "data"}


def classifier_metrics(df: pd.DataFrame) -> dict:
    counts = df["primary_category"].value_counts()
    keep = counts[counts >= MIN_CLASS_SUPPORT].index
    sub = df[df["primary_category"].isin(keep)]
    text = sub["title"] + ". " + sub["abstract"]
    x_tr, x_te, y_tr, y_te = train_test_split(
        text, sub["primary_category"], test_size=0.25, random_state=42, stratify=sub["primary_category"])
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    clf = LogisticRegression(max_iter=1000, class_weight="balanced")
    clf.fit(vec.fit_transform(x_tr), y_tr)
    pred = clf.predict(vec.transform(x_te))
    majority = float((y_te == y_te.value_counts().idxmax()).mean())
    return {
        "model": "TF-IDF(1-2gram) + LogisticRegression(class_weight=balanced)",
        "classes": sorted(keep),
        "n_train": len(x_tr), "n_test": len(x_te),
        "accuracy": round(float(accuracy_score(y_te, pred)), 4),
        "macro_f1": round(float(f1_score(y_te, pred, average="macro")), 4),
        "majority_baseline_accuracy": round(majority, 4),
    }


def update_readme(m: dict) -> None:
    """Write the generated summary between the README markers."""
    h, c = m["headline"], m["headline"]["classifier"]
    top = ", ".join(f"{k} {v}" for k, v in list(m["category_counts"].items())[:5])
    block = (
        f"Snapshot: **{m['n_records']}** unique papers fetched {m['fetched_at_utc']} "
        f"(submitted {m['date_min']} to {m['date_max']}).\n\n"
        f"- Top primary categories: {top}. {h['top_primary_category']} is "
        f"{h['top_primary_category_share']:.1%} of the sample.\n"
        f"- Mean abstract length {h['mean_abstract_words']} words (std {h['std_abstract_words']}).\n"
        f"- {h['share_mentioning_llm']:.1%} of abstracts mention LLMs; "
        f"{h['share_mentioning_transformer']:.1%} mention transformers. "
        f"Most common abstract term: \"{h['top_keyword']}\" ({h['top_keyword_doc_share']:.1%} of abstracts).\n"
        f"- Classifier ({c['model']}) on primary category {', '.join(c['classes'])}: "
        f"accuracy {c['accuracy']:.1%}, macro-F1 {c['macro_f1']:.2f} on a {c['n_test']}-paper hold-out "
        f"(majority-class baseline {c['majority_baseline_accuracy']:.1%}).\n"
        f"- Sampling: one query per UTC day over {len(h['daily_counts'])} days with an equal daily "
        f"quota (newest submissions first within each day), so the sample is balanced across days "
        f"but is not a random sample of all papers."
    )
    path = ROOT / "README.md"
    text = path.read_text()
    start, end = "<!-- METRICS:START -->", "<!-- METRICS:END -->"
    i, j = text.index(start) + len(start), text.index(end)
    path.write_text(text[:i] + "\n" + block + "\n" + text[j:])


def main() -> int:
    df = pd.read_csv(DATA)
    if df.empty:
        print("data/arxiv_papers.csv is empty", file=sys.stderr)
        return 1
    df["published_dt"] = pd.to_datetime(df["published"], utc=True)
    df["abstract_len_words"] = df["abstract"].str.split().str.len()
    FIG_DIR.mkdir(exist_ok=True)

    cat_counts = df["primary_category"].value_counts()
    top_cats = cat_counts.head(10)
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar(top_cats.index, top_cats.values, color="#2E86AB", edgecolor="black")
    for i, v in enumerate(top_cats.values):
        ax.text(i, v + 1, str(v), ha="center")
    ax.set_title(f"Primary category of the {len(df)} newest cs.LG/cs.AI/cs.CL papers (top 10)")
    ax.set_ylabel("Papers")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "category_distribution.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(12, 7))
    for cat in cat_counts.head(3).index:
        ax.hist(df.loc[df["primary_category"] == cat, "abstract_len_words"], bins=25, alpha=0.6, label=cat)
    mean_len = float(df["abstract_len_words"].mean())
    ax.axvline(mean_len, color="red", linestyle="--", label=f"overall mean {mean_len:.0f}")
    ax.set_xlabel("Abstract length (words)")
    ax.set_ylabel("Papers")
    ax.set_title("Abstract length by primary category")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "abstract_length_distribution.png", dpi=150)
    plt.close(fig)

    stop = list(ENGLISH_STOP_WORDS | EXTRA_STOP)
    cv = CountVectorizer(stop_words=stop, binary=True, token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z\-]{3,}\b")
    mat = cv.fit_transform(df["abstract"])
    doc_freq = pd.Series(mat.sum(axis=0).A1, index=cv.get_feature_names_out()).sort_values(ascending=False)
    top_kw = doc_freq.head(20)
    fig, ax = plt.subplots(figsize=(12, 8))
    ax.barh(top_kw.index[::-1], top_kw.values[::-1], color="#2E86AB")
    ax.set_xlabel("Abstracts containing the term")
    ax.set_title("Top 20 abstract terms by document frequency")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "top_keywords.png", dpi=150)
    plt.close(fig)

    daily = df.groupby(df["published_dt"].dt.strftime("%Y-%m-%d")).size()
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.bar(daily.index, daily.values, color="#A23B72")
    for i, v in enumerate(daily.values):
        ax.text(i, v + 1, str(v), ha="center")
    ax.set_xlabel("Submission date (UTC)")
    ax.set_ylabel("Papers in sample")
    ax.set_title("Submissions per day in the fetched sample")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "publication_timeline.png", dpi=150)
    plt.close(fig)

    lower = df["abstract"].str.lower()

    def share(pat: str) -> float:
        return round(float(lower.str.contains(pat, regex=True).mean()), 4)

    metrics = {
        "n_records": len(df),
        "n_unique_ids": int(df["id"].nunique()),
        "source": "arXiv API (export.arxiv.org), Atom XML",
        "endpoint": ENDPOINT,
        "query": "(cat:cs.LG OR cat:cs.AI OR cat:cs.CL) AND submittedDate daily windows (28 days x 20 papers/day, newest first within day)",
        "fetched_at_utc": str(df["fetched_at"].max()),
        "date_min": df["published_dt"].min().strftime("%Y-%m-%d"),
        "date_max": df["published_dt"].max().strftime("%Y-%m-%d"),
        "category_counts": {k: int(v) for k, v in cat_counts.items()},
        "headline": {
            "top_primary_category": cat_counts.index[0],
            "top_primary_category_share": round(float(cat_counts.iloc[0] / len(df)), 4),
            "mean_abstract_words": round(mean_len, 1),
            "std_abstract_words": round(float(df["abstract_len_words"].std()), 1),
            "top_keyword": top_kw.index[0],
            "top_keyword_doc_share": round(float(top_kw.iloc[0] / len(df)), 4),
            "share_mentioning_llm": share(r"\bllms?\b|large language model"),
            "share_mentioning_transformer": share(r"transformer"),
            "daily_counts": {k: int(v) for k, v in daily.items()},
            "classifier": classifier_metrics(df),
        },
    }
    update_readme(metrics)
    METRICS.parent.mkdir(exist_ok=True)
    METRICS.write_text(json.dumps(metrics, indent=2) + "\n")
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

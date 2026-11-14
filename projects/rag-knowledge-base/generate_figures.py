"""Regenerate figures (and, if stale, the index, golden set and metrics) from the live corpus.

Called by scripts/run_refresh.py after a successful fetch (cwd = this directory).
Steps: if reports/metrics.json does not match data/corpus.csv, rebuild index -> golden -> evals;
then plot from data/corpus.csv and reports/metrics.json and refresh the README/DATA_SOURCES blocks.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from config import CORPUS_CSV, FIGURES, METRICS  # noqa: E402


def metrics_fresh(corpus: pd.DataFrame) -> bool:
    if not METRICS.exists():
        return False
    m = json.loads(METRICS.read_text(encoding="utf-8"))
    return m.get("n_records") == len(corpus) and m.get("fetched_at_utc") == corpus["fetched_at"].max()


def run(script: str) -> None:
    subprocess.run([sys.executable, str(ROOT / script)], check=True, cwd=ROOT)


def savefig(fig, name: str) -> None:
    FIGURES.mkdir(exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIGURES / name, dpi=130)
    plt.close(fig)


def main() -> int:
    corpus = pd.read_csv(CORPUS_CSV, dtype=str).fillna("")
    if not metrics_fresh(corpus):
        run("src/build_index.py")
        run("evals/build_golden.py")
        run("evals/run_evals.py")
    metrics = json.loads(METRICS.read_text(encoding="utf-8"))

    words = corpus["abstract"].str.split().str.len()
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(words, bins=40, color="#2a6f97")
    ax.axvline(words.median(), color="#c1121f", ls="--", label=f"median {words.median():.0f}")
    ax.set(xlabel="abstract length (words)", ylabel="papers",
           title=f"Abstract length, n={len(corpus)}")
    ax.legend()
    savefig(fig, "abstract_length_distribution.png")

    cats = corpus["categories"].str.split(";").explode().value_counts().head(15)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.barh(cats.index[::-1], cats.values[::-1], color="#2a6f97")
    ax.set(xlabel="papers carrying the category (multi-label)", title="Top 15 arXiv categories")
    savefig(fig, "category_distribution.png")

    days = pd.to_datetime(corpus["published"]).dt.date.value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.bar([str(d) for d in days.index], days.values, color="#2a6f97")
    ax.set(ylabel="papers", title=f"Papers per submission day ({metrics['date_min']} to {metrics['date_max']})")
    step = max(1, len(days) // 12)
    ax.set_xticks(range(0, len(days), step))
    ax.set_xticklabels([str(d) for d in days.index][::step], rotation=45, ha="right")
    savefig(fig, "papers_per_day.png")

    res = metrics["eval"]["results"]
    labels = ["recall@1", "recall@5", "recall@10", "mrr"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, qtype in zip(axes, ("title", "sentence"), strict=True):
        for off, (mode, color) in enumerate((("dense", "#8d99ae"), ("dense+rerank", "#2a6f97"))):
            vals = [res[qtype][mode][k] for k in labels]
            ax.bar([i + 0.4 * off for i in range(len(labels))], vals, 0.38, label=mode, color=color)
        ax.set_xticks([i + 0.2 for i in range(len(labels))])
        ax.set_xticklabels(labels)
        ax.set_title(f"query = {qtype}")
    axes[0].set_ylabel("score")
    axes[0].legend()
    fig.suptitle("Self-retrieval benchmark (query derived from the paper, relevant = its own paper)")
    savefig(fig, "eval_retrieval.png")

    fig, ax = plt.subplots(figsize=(5.5, 4))
    for i, mode in enumerate(("dense", "dense+rerank")):
        r = res["all"][mode]
        ax.bar([i - 0.2, i + 0.2], [r["latency_ms_p50"], r["latency_ms_p95"]], 0.38, color=["#2a6f97", "#c1121f"])
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["dense", "dense+rerank"])
    ax.set(ylabel="ms per query (CPU)", title="Latency p50 (blue) / p95 (red)")
    savefig(fig, "latency.png")

    run("src/update_readme.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())

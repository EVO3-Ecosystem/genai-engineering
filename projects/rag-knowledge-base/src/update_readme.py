"""Fill the <!-- METRICS:START/END --> blocks of README.md and DATA_SOURCES.md from reports/metrics.json.

No number in those blocks is typed by hand: everything is read from the metrics file
and data/corpus.csv.   Usage: python src/update_readme.py
"""

from __future__ import annotations

import json
import re
import sys

import pandas as pd
from config import CORPUS_CSV, METRICS, ROOT

START, END = "<!-- METRICS:START -->", "<!-- METRICS:END -->"


def corpus_summary(corpus: pd.DataFrame) -> dict:
    words = corpus["abstract"].str.split().str.len()
    primary = corpus["categories"].str.split(";").str[0].value_counts()
    return {"words_mean": float(words.mean()), "words_median": float(words.median()),
            "primary_top": primary.head(5).to_dict(), "n_primary": int(primary.size)}


def render(metrics: dict, summary: dict) -> str:
    res = metrics["eval"]["results"]
    m = metrics["models"]
    rows = ["| Query set | Mode | recall@1 | recall@5 | recall@10 | MRR | cat-consistency@5 | p50 ms | p95 ms |",
            "|---|---|---|---|---|---|---|---|---|"]
    for qtype in ("title", "sentence", "all"):
        for mode in ("dense", "dense+rerank"):
            r = res[qtype][mode]
            rows.append(f"| {qtype} ({r['n_queries']}) | {mode} | {r['recall@1']:.3f} | {r['recall@5']:.3f} | "
                        f"{r['recall@10']:.3f} | {r['mrr']:.3f} | {r['category_consistency@5']:.3f} | "
                        f"{r['latency_ms_p50']:.1f} | {r['latency_ms_p95']:.1f} |")
    top = ", ".join(f"{c} ({n})" for c, n in summary["primary_top"].items())
    return "\n".join([
        (
            f"- **Corpus**: {metrics['n_records']} unique arXiv papers submitted {metrics['date_min']} to "
            f"{metrics['date_max']}, fetched {metrics['fetched_at_utc']} from `{metrics['endpoint']}`"
        ),
        f"- **Query**: `{metrics['query']}`",
        f"- **Abstract length**: mean {summary['words_mean']:.1f} words, median {summary['words_median']:.0f}",
        f"- **Top primary categories**: {top}",
        (
            f"- **Embedding model**: `{m['embedding']['id']}` @ `{m['embedding']['revision'][:12]}` "
            f"(dim {m['embedding']['dim']}, {m['embedding']['index']})"
        ),
        (
            f"- **Reranker**: `{m['reranker']['id']}` @ `{m['reranker']['revision'][:12]}` "
            f"(top-{m['reranker']['candidates']} candidates)"
        ),
        f"- **Headline**: {metrics['headline']}",
        "",
        (
            f"Benchmark: {metrics['eval']['benchmark']}. Evaluated {metrics['eval']['evaluated_at_utc']} on CPU "
            f"(torch {metrics['eval']['environment']['torch']}, {metrics['eval']['environment']['cpu_threads']} threads)."
        ),
        "",
        *rows,
    ])


def splice(text: str, block: str) -> str:
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(text):
        raise SystemExit("METRICS markers not found")
    return pattern.sub(lambda _: f"{START}\n{block}\n{END}", text)


def main() -> int:
    metrics = json.loads(METRICS.read_text(encoding="utf-8"))
    corpus = pd.read_csv(CORPUS_CSV, dtype=str).fillna("")
    if metrics["n_records"] != len(corpus):
        raise SystemExit("metrics.json is stale relative to corpus.csv; rerun evals")
    block = render(metrics, corpus_summary(corpus))
    for name in ("README.md", "DATA_SOURCES.md"):
        path = ROOT / name
        path.write_text(splice(path.read_text(encoding="utf-8"), block), encoding="utf-8")
        print(f"updated {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

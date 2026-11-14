"""Build notebooks/01_arxiv_classifier_research_engine.ipynb.

The notebook holds no hardcoded numbers: every count, date and plot is computed when it runs.
Run: python build_nb1.py   (then: jupyter nbconvert --execute --to notebook notebooks/01_*.ipynb)
"""

from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "notebooks" / "01_arxiv_classifier_research_engine.ipynb"

CELLS = [
    (
        "md",
        """# arXiv Classifier Research Engine

Exploratory analysis of the recent arXiv papers fetched by
`projects/arxiv-classifier-research-engine/src/fetch_arxiv.py`
(arXiv API, `export.arxiv.org/api/query`).

Nothing is typed into this notebook: dataset size, categories and dates are computed from
`data/arxiv_papers.csv` when it runs. Provenance (query, fetch time) is in the CSV's
`fetched_at` column and in the project's `reports/metrics.json`.""",
    ),
    (
        "code",
        """import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

PROJECT = Path("../projects/arxiv-classifier-research-engine")
df = pd.read_csv(PROJECT / "data" / "arxiv_papers.csv")
df["published"] = pd.to_datetime(df["published"], utc=True)
df["abstract_words"] = df["abstract"].fillna("").str.split().str.len()

metrics_path = PROJECT / "reports" / "metrics.json"
metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else {}

print(f"Loaded {len(df)} papers, {df['primary_category'].nunique()} primary categories")
print(f"Published {df['published'].min():%Y-%m-%d} to {df['published'].max():%Y-%m-%d}")
print(f"Fetched at: {df['fetched_at'].iloc[0]}")
print(f"Endpoint: {metrics.get('endpoint', 'see DATA_SOURCES.md')}")""",
    ),
    (
        "code",
        """# Data quality
print("Shape:", df.shape)
print("\\nMissing values per column:")
print(df.isnull().sum().to_string())
print("\\nDuplicate ids:", int(df["id"].duplicated().sum()))
print("\\nAbstract length in words:")
print(df["abstract_words"].describe().round(1).to_string())""",
    ),
    ("md", "## Category distribution (primary category)"),
    (
        "code",
        """counts = df["primary_category"].value_counts()
top = counts.head(12)
fig, ax = plt.subplots(figsize=(9, 5))
ax.barh(top.index[::-1], top.values[::-1], color="#2563eb")
for i, v in enumerate(top.values[::-1]):
    ax.text(v, i, f" {v}", va="center")
ax.set_xlabel("Papers")
ax.set_title(f"Primary categories (top {len(top)} of {len(counts)})")
fig.tight_layout()
plt.show()""",
    ),
    ("md", "## Abstract length by category"),
    (
        "code",
        """fig, ax = plt.subplots(figsize=(9, 5))
for cat in counts.index[:4]:
    ax.hist(df.loc[df["primary_category"] == cat, "abstract_words"], bins=20, alpha=0.6, label=cat)
ax.set_xlabel("Words per abstract")
ax.set_ylabel("Papers")
ax.set_title("Abstract length, four most frequent categories")
ax.legend()
fig.tight_layout()
plt.show()""",
    ),
    ("md", "## Publication timeline"),
    (
        "code",
        """daily = df.set_index("published").resample("D").size()
fig, ax = plt.subplots(figsize=(9, 4))
ax.bar(daily.index, daily.values, width=0.8, color="#059669")
ax.set_ylabel("Papers per day")
ax.set_title("Submissions per day in the fetched window")
fig.autofmt_xdate()
fig.tight_layout()
plt.show()""",
    ),
    (
        "md",
        "---\nThe record count and dates above come from the live API fetch; re-run "
        "`fetch_arxiv.py` to refresh them.",
    ),
]


def build() -> Path:
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nb.cells = [
        nbf.v4.new_markdown_cell(src) if kind == "md" else nbf.v4.new_code_cell(src)
        for kind, src in CELLS
    ]
    OUT.parent.mkdir(exist_ok=True)
    nbf.write(nb, OUT)
    return OUT


if __name__ == "__main__":
    print(f"wrote {build()}")

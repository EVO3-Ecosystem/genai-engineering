# Notebooks

## `01_arxiv_classifier_research_engine.ipynb`

Exploratory analysis of the arXiv papers fetched by `projects/arxiv-classifier-research-engine`.

- **Data**: `projects/arxiv-classifier-research-engine/data/arxiv_papers.csv`
  (columns `id, title, authors, abstract, published, updated, primary_category, categories, fetched_at`)
- **Provenance**: arXiv API (`export.arxiv.org/api/query`); query and fetch time are in the
  project's `reports/metrics.json` and `DATA_SOURCES.md`.
- **No hardcoded numbers**: counts, categories and dates are computed when the notebook runs, and
  figures render inline (no committed PNGs).
- **Regenerate**: `python build_nb1.py` (repo root), then execute with
  `jupyter nbconvert --execute --to notebook notebooks/01_arxiv_classifier_research_engine.ipynb`
  (the `python3` kernel; needs `nbconvert` and `ipykernel`).

Other notebooks live inside each project's own `notebooks/` directory.

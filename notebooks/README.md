# GenAI Engineering Portfolio — Notebooks

This directory holds the top-level EDA notebook for the arXiv classifier research engine. It loads data from `projects/arxiv-classifier-research-engine/data/`, performs exploratory data analysis, and saves its figures next to the notebook.

## Notebooks

### `01_arxiv_classifier_research_engine.ipynb`
**Domain**: Academic NLP
**Data**: 450 arXiv papers (150 each from cs.LG, cs.AI, cs.CL), one pull on 2026-05-06/07
**Source**: `export.arxiv.org/api/query`
**Analysis**:
- Data quality check (shape, dtypes, nulls, duplicates)
- Descriptive statistics (abstract lengths)
- Category distribution
- Publication timeline
- Abstract length distribution by category

`build_nb1.py` (repo root) regenerates this notebook.

## Data Paths

```python
df = pd.read_csv('../projects/arxiv-classifier-research-engine/data/arxiv_papers.csv')
```

## Quarantined notebooks

The former top-level PubMed and SCOTUS notebooks, their builders and figures read data that is not API-verified. They were moved, unchanged, to:

- `projects/pubmed-research-engine/data/_unverified/pubmed_trials_biomarkers/top_level_notebooks/`
- `projects/nlp-supreme-court-opinion-analysis/data/_unverified/scotus_landmark_cases/top_level_notebooks/`

See the `README.md` in each `_unverified/` directory.

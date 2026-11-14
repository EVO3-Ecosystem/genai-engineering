# arXiv Classifier Research Engine

**Context:** Academic paper classification and research trend analysis using arXiv's open access repository — the premier preprint server for physics, mathematics, computer science, and quantitative biology.

**Dataset:**
- [arXiv API](https://export.arxiv.org/api/query) — open access academic papers, fetched live by `src/fetch_arxiv.py`
- **Query:** `cat:cs.LG OR cat:cs.AI OR cat:cs.CL`, newest submissions first (cross-listed papers keep their true primary category)
- Counts, dates and findings below are generated from `data/arxiv_papers.csv` into `reports/metrics.json` by `src/analyze.py`

**Objective:** Automatically classify research papers by primary category, track trending topics, and surface relevant papers for literature review.

**Techniques:**
- TF-IDF vectorization of paper abstracts
- Logistic regression multi-class classification
- Title + abstract feature engineering
- Category distribution analysis

**Business Impact:**
- Automated literature review filtering
- Research trend monitoring
- Citation network analysis foundation
- Academic recommendation engine

---

## Key Figures

<!-- METRICS:START -->
<!-- METRICS:END -->

![Publication Timeline](figures/publication_timeline.png)
![Category Distribution](figures/category_distribution.png)
![Top Keywords](figures/top_keywords.png)
![Abstract Length Distribution](figures/abstract_length_distribution.png)

---

**Files:**
- `src/fetch_arxiv.py` — live arXiv fetcher (`--dry-run`, `--max-results`; exits 1 rather than pad)
- `src/analyze.py` — figures, classifier and `reports/metrics.json`
- `notebooks/` — Classification and analysis notebooks
- `data/arxiv_papers.csv` — Fetched paper metadata and abstracts
- `reports/metrics.json` — Counts and headline metrics (source of every number above)
- `figures/` — Generated visualizations

Refresh: `python src/fetch_arxiv.py && python src/analyze.py`

---

**About the Author:** Sierra Napier, MPA/MPH — AI Architect & Data Science Leader.

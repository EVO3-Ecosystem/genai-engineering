# arXiv Classifier Research Engine

**Context:** Academic paper classification and research trend analysis using arXiv's open access repository — the premier preprint server for physics, mathematics, computer science, and quantitative biology.

**Dataset:**
- [arXiv API](https://export.arxiv.org/api/query) — open access academic papers, fetched live by `src/fetch_arxiv.py`
- **Query:** `cat:cs.LG OR cat:cs.AI OR cat:cs.CL`, one query per UTC day over the last 28 days with an equal quota of 20 papers per day, `submittedDate:[YYYYMMDD0000 TO YYYYMMDD2359]` (cross-listed papers keep their true primary category)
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
Snapshot: **560** unique papers fetched 2026-11-14T17:21:43Z (submitted 2026-10-16 to 2026-11-12).

- Top primary categories: cs.LG 200, cs.AI 115, cs.CL 85, cs.CV 27, stat.ML 17. cs.LG is 35.7% of the sample.
- Mean abstract length 198.8 words (std 45.1).
- 30.0% of abstracts mention LLMs; 6.8% mention transformers. Most common abstract term: "training" (30.4% of abstracts).
- Classifier (TF-IDF(1-2gram) + LogisticRegression(class_weight=balanced)) on primary category cs.AI, cs.CL, cs.CV, cs.LG: accuracy 63.5%, macro-F1 0.52 on a 107-paper hold-out (majority-class baseline 46.7%).
- Sampling: one query per UTC day over 28 days with an equal daily quota (newest submissions first within each day), so the sample is balanced across days but is not a random sample of all papers.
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

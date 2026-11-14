# PubMed Research Engine

**Context:** Medical and health sciences abstract analysis using the NCBI PubMed database — the world's largest biomedical literature repository with 35+ million citations.

**Dataset:**
- [NCBI E-utilities API](https://www.ncbi.nlm.nih.gov/books/NBK25500/) — PubMed search and retrieval
- **Coverage:** the 500 most recent PubMed articles with abstracts matching "machine learning"
- **Fields:** PMID, title, abstract, journal, year, month, pub_date, authors, MeSH terms, author count, DOI, fetched_at

**Objective:** Build a research engine that demonstrates PubMed data extraction, medical text NLP, journal impact analysis, and MeSH term classification — serving as a template for biomedical literature mining pipelines.

**Techniques:**
- NCBI E-utilities XML parsing
- Medical text length and structure analysis
- Journal distribution analysis
- MeSH (Medical Subject Headings) term frequency extraction
- Author collaboration pattern analysis
- Publication timeline tracking

**Business Impact:**
- **Pharma R&D:** Literature monitoring for drug discovery pipelines
- **Clinical research:** Systematic review automation and evidence synthesis
- **Academic institutions:** Research trend tracking and collaboration network mapping
- **Healthcare AI:** Training data curation for medical NLP models

---

## Key Figures

All numbers below are computed from `data/pubmed_abstracts.csv` and `reports/metrics.json` (fetched 2026-11-14 UTC, 500 records, publication dates 2026-03-27 to 2026-11-10). Re-run `python src/fetch_pubmed.py && python src/generate_figures.py` to refresh them.

![Publication Timeline](figures/publication_timeline.png)
*The 500 most recent matching articles cluster in recent months: 179 in 2026-09, 128 in 2026-10 and 121 in 2026-08. A few earlier-dated records are late indexing of older publications.*

![Journal Distribution](figures/journal_distribution.png)
*64 unique journals. "Neural networks" contributes 175 articles (35%), followed by Spectrochimica Acta Part A (51) and Talanta (41). Because results are sorted by publication date, a journal that publishes many articles on the same day can dominate the most recent slice.*

![Abstract Length](figures/abstract_length_distribution.png)
*Median abstract length is 1,726 characters.*

![Author Count](figures/author_count_distribution.png)
*Median 6 authors per article.*

![MeSH Terms](figures/mesh_terms.png)
*463 of 500 records carry MeSH headings. Top terms: Humans (351), Algorithms (164), Machine Learning (143), Neural Networks, Computer (102), Deep Learning (97).*

![Title Keywords](figures/title_keywords.png)
*Most frequent title keywords (after stop-word removal): multi (59), detection (46), framework (34), aware (34), prediction (33).*

---

**Files:**
- `src/fetch_pubmed.py` - live fetch from NCBI E-utilities (`--dry-run`, `--max-results`; exits 1 on too few results; honors `NCBI_API_KEY`)
- `src/generate_figures.py` - figure generation
- `src/dashboard.py` - interactive Streamlit dashboard
- `data/pubmed_abstracts.csv` - 500 real PubMed records (see `DATA_SOURCES.md`)
- `reports/metrics.json` - record count, query, fetch time, date range
- `tests/` - data-contract tests and an efetch XML parser test on a real fixture
- `figures/` - generated visualizations

---

**About the Author:** Sierra Napier, MPA/MPH — AI Architect & Data Science Leader.

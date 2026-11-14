# PubMed Research Engine

**Context:** Medical and health sciences abstract analysis using the NCBI PubMed database — the world's largest biomedical literature repository with 35+ million citations.

**Dataset:**
- [NCBI E-utilities API](https://www.ncbi.nlm.nih.gov/books/NBK25500/) — PubMed search and retrieval
- **Coverage:** 500 PubMed articles with abstracts matching "machine learning", sampled evenly over the last ~6 months (see *Sampling rule* below)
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

**Sampling rule:** six consecutive 30-day publication-date windows ending on the fetch date, one `esearch` per window, equal quota per window (500 / 6, remainder to the earliest windows), newest first within the window (4x oversampled candidates), with at most 5% of records (25) from any single journal. Shortfalls from a window or the journal cap are filled from unused candidates of other windows under the same cap. Nothing is padded; the fetcher exits 1 if fewer than 80% of the records arrive.

---

## Key Figures

All numbers below are computed from `data/pubmed_abstracts.csv` and `reports/metrics.json` (fetched 2026-11-14 UTC, 500 records, publication dates 2026-05-20 to 2026-11-13). Re-run `python src/fetch_pubmed.py && python src/generate_figures.py` to refresh them.

![Publication Timeline](figures/publication_timeline.png)
*Records per publication month: 10 (2026-05), 93, 80, 101, 76, 120 (2026-10) and 20 (2026-11, partial). Each of six 30-day search windows contributes about 83 records; calendar months differ slightly from the windows.*

![Journal Distribution](figures/journal_distribution.png)
*149 unique journals. No journal exceeds the 5% cap (25 records): Spectrochimica Acta Part A, Neural Networks and Talanta each reach it.*

![Abstract Length](figures/abstract_length_distribution.png)
*Median abstract length is 1,816 characters.*

![Author Count](figures/author_count_distribution.png)
*Median 6 authors per article.*

![MeSH Terms](figures/mesh_terms.png)
*420 of 500 records carry MeSH headings. Top terms: Humans (313), Machine Learning (166), Female (100), Male (85), Deep Learning (70).*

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

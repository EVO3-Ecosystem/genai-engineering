# Data Sources

## Primary Data Sources

| Source | Type | Description | URL |
|--------|------|-------------|-----|
| NCBI E-utilities (PubMed) | Government API | Biomedical literature search and retrieval | https://eutils.ncbi.nlm.nih.gov/entrez/eutils/ |

## Data Provenance

- 500 biomedical abstracts fetched live from PubMed E-utilities API on 2026-05-21
- Query: "machine learning" (sorted by date, most recent first)
- API: esearch.fcgi (ID lookup) + efetch.fcgi (XML metadata retrieval)
- No API key required for basic access; rate limit: ~3 requests/second
- Fields extracted: PMID, ArticleTitle, AbstractText, Journal/Title, PubDate/Year, AuthorList, MeshHeadingList
- XML parsed with Python ElementTree; structured into flat CSV

## Data Files

| File | Description | Size |
|------|-------------|------|
| pubmed_abstracts.csv | 500 abstracts with 10 columns | ~1.2 MB |
| pubmed_metadata.json | Fetch metadata with journal and year breakdown | ~5 KB |

## Refresh Strategy

- Re-run `python src/fetch_pubmed.py` to fetch updated abstracts
- PubMed updates daily; machine learning in biomedicine is a high-growth area
- For systematic reviews, register for NCBI API key to increase rate limits
- Alternative queries: "deep learning", "natural language processing", "artificial intelligence"

## Merged from the former `pubmed-research` project

That project's `DATA_SOURCES.md` described the same source (PubMed E-utilities, plus PubMed Central
and the MeSH database as reference resources) and stated that no local data file existed. Its
`drug_trials.json`, `biomarkers.json` and `epidemiology.json` datasets could not be traced to API
output (no PMIDs; values match hardcoded fallback lists) and are quarantined under
`data/_unverified/`; see `data/_unverified/README.md`. They are not part of the verified datasets
documented above.

| Dataset | Source / endpoint | Fetch date | Records | Status |
|---------|-------------------|------------|---------|--------|
| `pubmed_abstracts.csv` | NCBI E-utilities `esearch.fcgi` + `efetch.fcgi`, query "machine learning" | 2026-05-21 | 500 | Verified |
| `pubmed_metadata.json` | Derived from the fetch above | 2026-05-21 | 1 | Verified |
| `_unverified/pubmed_trials_biomarkers/drug_trials.json` | Unknown (matches hardcoded fallback) | Unknown | 20 | Unverified |
| `_unverified/pubmed_trials_biomarkers/biomarkers.json` | Unknown (matches hardcoded fallback) | Unknown | 12 | Unverified |
| `_unverified/pubmed_trials_biomarkers/epidemiology.json` | Unknown (matches hardcoded fallback) | Unknown | 10 | Unverified |

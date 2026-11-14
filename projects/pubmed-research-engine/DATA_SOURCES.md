# Data Sources

## Primary Data Source

| Source | Type | Description | URL |
|--------|------|-------------|-----|
| NCBI E-utilities (PubMed) | Government API | Biomedical literature search and retrieval | https://eutils.ncbi.nlm.nih.gov/entrez/eutils/ |

## Data Provenance

- 500 records fetched live from PubMed on 2026-11-14 (UTC); exact timestamp in `reports/metrics.json` and in the `fetched_at` column.
- Query: `(machine learning) AND hasabstract AND ("<start>"[dp] : "<end>"[dp])`, one `esearch` per window, `sort=pub_date`, `usehistory=y`.
- Sampling rule: six consecutive 30-day windows ending on the fetch date, equal quota per window (500 / 6, remainder to earliest windows), newest first within a window from 4x oversampled candidates, at most 5% of records (25) per journal; unfilled quota is filled from unused candidates of other windows under the same cap.
- Endpoints: `esearch.fcgi` (db=pubmed) then `efetch.fcgi` (rettype=xml) in batches of 200.
- Publication dates in the data span 2026-05-20 to 2026-11-13 (`reports/metrics.json`).
- Throttled to under 3 requests/second; `NCBI_API_KEY` is used if set. Requests send `tool=genai-engineering-research`.
- Parsed with Python ElementTree: PMID, ArticleTitle, AbstractText (sections joined), Journal/Title, ArticleDate or PubDate, AuthorList, MeshHeadingList, DOI. De-duplicated by PMID.
- No record is synthesized or padded; the fetcher exits 1 if fewer than 80% of requested records arrive.

## Data Files

| File | Description | Records |
|------|-------------|---------|
| `data/pubmed_abstracts.csv` | Flat PubMed records (13 columns) | 500 |
| `reports/metrics.json` | n_records, endpoint, query, fetched_at_utc, date_min, date_max, headline | 1 |
| `tests/fixtures/pubmed_sample.xml` | Raw efetch XML for 3 real PMIDs, used by the parser test | 3 |

## Refresh Strategy

- Re-run `python src/fetch_pubmed.py`, then `python src/generate_figures.py`; README figures captions should be re-checked against `reports/metrics.json`.
- For heavier use, set `NCBI_API_KEY` (10 requests/second).
- Alternative queries via `--query`: "deep learning", "natural language processing".

## Known Caveats

- Per-journal cap (5%) limits single-journal dominance; a few journals (Spectrochimica Acta Part A, Neural Networks, Talanta) sit exactly at the cap, so the sample is still weighted toward high-volume ML-adjacent journals.
- Windows are 30-day blocks, so calendar months are not exactly equal in the sample; the earliest and latest months are partial.

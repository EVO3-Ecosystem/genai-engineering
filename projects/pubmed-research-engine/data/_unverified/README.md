# Unverified / quarantined data

Nothing in this directory is verified API output. It was moved here from the former
`projects/pubmed-research/` project during consolidation so that it is not presented as real data.
Do not cite it, plot it as real, or add it to project claims until its provenance is established.

## `pubmed_trials_biomarkers/`

| File | Records | Why it is unverified |
|------|---------|----------------------|
| `drug_trials.json` | 20 | No PMIDs or citations on any record. The first 10 records are identical to the hand-typed `fallback_drug_trials()` list in `fetch_pubmed_data.py` (e.g. KEYNOTE-024, CheckMate-037); the `source_pattern` field is a trial name typed by hand, not a fetched identifier. The old notebook describes the data as "real clinical trial patterns". |
| `biomarkers.json` | 12 | No PMIDs. Values for BRCA1, TP53, EGFR, KRAS, HER2 match the hardcoded `fallback_biomarkers()` list exactly. |
| `epidemiology.json` | 10 | No PMIDs or source. Values for Diabetes, Hypertension, COPD, Asthma, Heart Disease match the hardcoded `fallback_epidemiology()` list exactly. |
| `figure_base64.json`, `figures/`, `notebooks/` | - | Derived from the three files above, so they inherit the same status. |
| `fetch_pubmed_data.py` | - | Real NCBI E-utilities client, but it silently substitutes the hardcoded fallback lists when API calls fail (writing a `fallback_used` flag only to a separate report), and it extracts fields with regexes. The committed files carry no fetch report, so there is no evidence they were produced by a live run. |

To promote any of this to real data: re-run the script with network access, confirm `fallback_used`
is false for every dataset, add PMIDs to each record, record the fetch date and query in
`../../DATA_SOURCES.md`, and then move the files out of `_unverified/`.

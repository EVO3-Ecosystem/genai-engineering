# Unverified / quarantined data

Nothing in this directory is verified API output. It was moved here from the former
`projects/scotus-opinions/` project during consolidation so that it is not presented as real data.

## `scotus_landmark_cases/`

| File | Records | Why it is unverified |
|------|---------|----------------------|
| `scotus_cases.json` | 15 | Hand-typed landmark cases (Brown, Miranda, Roe, ...). No `source` field on any record. `fetch_scotus_data.py` labels the same material "Preserved landmark data (original synthetic data)", and `API_INTEGRATION_REPORT.md` calls it "original synthetic but historically accurate". `word_count` values do not match the length of the stored `opinion_text` (e.g. Brown: 3900 vs about 390 words), so the counts are not computed from the text. Vote counts and topics are manually assigned. |
| `figure_base64.json`, `figures/`, `notebooks/` | - | Derived from `scotus_cases.json`. |
| `fetch_scotus_data.py` | - | Real CourtListener/Oyez client, but it fills remaining slots with the embedded synthetic "preserved" cases. The report shows only 3 of 15 cases came from a live API in its test run. |
| `API_INTEGRATION_REPORT.md` | - | Source of the statements above. |
| `test_data.py`, `dashboard.py` | - | Tests and Streamlit app of the old project. The dashboard reads `scotus_opinions.csv`, which never existed. |

Do not cite this as real SCOTUS data. The verified dataset for this project is `../scotus_cases.csv`
(Oyez API, 2022 term).

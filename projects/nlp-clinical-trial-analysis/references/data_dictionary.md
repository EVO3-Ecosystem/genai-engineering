# Data dictionary: ClinicalTrials.gov recruiting cancer trials

Source file: `data/clinical_trials.csv` (provenance, query and fetch time: `DATA_SOURCES.md`, `reports/metrics.json`).

| Column | Type | Description |
|---|---|---|
| `nct_id` | string | ClinicalTrials.gov identifier (`NCT` + 8 digits); unique. |
| `title` | string | Brief title. |
| `condition` | string | Conditions studied, comma-joined. |
| `phase` | string | Phase code(s), e.g. `PHASE2`, `PHASE1, PHASE2`; empty (null) when the registry lists none (mostly observational studies). |
| `overall_status` | string | Recruitment status; always `RECRUITING` by query filter. |
| `enrollment_count` | integer | Enrollment target or actual count. |
| `lead_sponsor` | string | Lead sponsor name. |
| `sponsor_class` | string | Registry sponsor class: `INDUSTRY`, `NIH`, `OTHER`, ... |
| `start_date` | string | Study start date (`YYYY-MM[-DD]`). |
| `completion_date` | string | Completion date (`YYYY-MM[-DD]`); required, records lacking it were dropped. |
| `study_type` | string | `INTERVENTIONAL` or `OBSERVATIONAL`. |
| `intervention_type` | string | Intervention type(s), comma-joined (`DRUG`, `BIOLOGICAL`, ...); null when none listed. |
| `locations` | integer | Number of study locations. |
| `countries` | string | Location countries, joined. |
| `enrollment_type` | string | `ESTIMATED` or `ACTUAL`. |
| `fetched_at` | datetime (UTC) | Time the fetch started. |

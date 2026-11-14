# Data Sources

## Primary Data Sources

| Source | Type | Description | URL |
|--------|------|-------------|-----|
| ClinicalTrials.gov API v2 | Government API | Live clinical trial registry data | https://clinicaltrials.gov/api/v2/studies |

## Data Provenance

- 500 unique trials fetched live from the ClinicalTrials.gov API v2 on 2026-11-14 (UTC); exact timestamp in `reports/metrics.json`
- Endpoint: `https://clinicaltrials.gov/api/v2/studies`
- Query: `query.cond=cancer`, `filter.overallStatus=RECRUITING`, `sort=LastUpdatePostDate:desc`, `pageSize=100`, `pageToken` pagination, field subset (see `reports/metrics.json`)
- 6 paginated requests; 19 records lacking a required field (e.g. completion date) were dropped, not filled
- Deduplicated by `nct_id`; all ids match `^NCT\d{8}$`
- Start dates in the sample range from 1996-06 to 2032-02
- No synthetic, placeholder or fallback records; the fetcher exits with status 1 if too few valid records are returned

## Data Files

| File | Description |
|------|-------------|
| data/clinical_trials.csv | 500 recruiting cancer trial records (+ `countries`, `enrollment_type`, `fetched_at`) |
| data/trial_metadata.json | Fetch date, API and record count (consistent with `reports/metrics.json`) |
| reports/metrics.json | Record count, endpoint, query, fetch time, date range, headline |

## Refresh Strategy

- Re-run `python src/fetch_trials.py` to fetch fresh trial data
- ClinicalTrials.gov updates in real-time as sponsors register new trials
- API is free with no key required for reasonable usage
- Full documentation: https://clinicaltrials.gov/data-api/api

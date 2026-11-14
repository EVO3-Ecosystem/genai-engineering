# Data Sources

## Primary Data Source

| Source | Type | Description | URL |
|--------|------|-------------|-----|
| Congress.gov API v3 | Government API | Official U.S. legislative data (Library of Congress) | https://api.congress.gov/ |

## Data Provenance (generated from `reports/metrics.json`)

- Records: 500 unique bills, deduplicated on (congress, type, number)
- Congress: 119th (2025-2027); the current Congress is taken from the API (`/v3/congress`, first entry), never hardcoded
- Endpoint: `https://api.congress.gov/v3/bill`, `limit=250`, offset pagination, `sort=updateDate desc` (newest-updated first)
- Fetched: 2026-11-14 (UTC); latest-action dates span 2025-01-03 to 2026-11-13
- Types: HR 332, S 110, HRES 39, SRES 15, HCONRES 2, SCONRES 1, HJRES 1; chambers: House 374, Senate 126
- Columns: congress, number, type, origin_chamber, title, latest_action_date, latest_action_text, update_date, url, fetched_at
- Selection caveat: the 500 are the most recently *updated* 119th-Congress bills, not a random sample of all introduced bills

### Route used for the committed snapshot

The direct route (`python src/fetch_bills.py`, header `X-Api-Key` from env `CONGRESS_API_KEY`) returned `API_KEY_INVALID`
from the sandbox on 2026-11-14 (also after a 60 s retry), so the committed snapshot was retrieved through the
**USAFacts Government Data Connector, source `congress`, tool `listBills`** (a pass-through of the same Congress.gov
`/v3/bill` list endpoint; `limit=250`, offsets 0, 250, 500, 750, `sort=updateDate desc`). The raw pages were filtered to
congress 119, deduplicated (712 rows -> 707 unique; 5 bills shifted between pages as they were updated mid-pagination),
and the newest 500 kept via `python src/fetch_bills.py --from-pages ... --congress 119`. The scheduled refresh uses the
direct route with a real key.

## Data Files

| File | Description |
|------|-------------|
| data/congress_bills.csv | 500 legislative records |
| data/bill_metadata.json | Fetch metadata: route, types, chambers, counts |
| reports/metrics.json | n_records, endpoint, query, fetched_at_utc, congress, date range, headline |

## Refresh Strategy

- `CONGRESS_API_KEY=<key> python src/fetch_bills.py` re-fetches, then `python src/generate_figures.py`
- The fetcher fails (non-zero exit) if the key is missing, the API errors, or fewer than 400 unique bills come back; it never pads or substitutes data
- Request a key at https://api.congress.gov/sign-up/
- `src/fetch_opinions.py` (CourtListener circuit opinions) is a real-API fetcher requiring `COURTLISTENER_API_TOKEN`; it has not been run for this project and no opinion data is committed

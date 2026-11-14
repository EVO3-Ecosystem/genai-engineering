# Data Sources

Real data only: no synthetic, placeholder or fallback records. The fetcher fails loudly if the
API is unreachable or returns fewer than 3,000 counties.

| Source | Endpoint | Vintage | Records | Fetched (UTC) |
|---|---|---|---|---|
| U.S. Census Bureau ACS 5-Year Estimates, detailed tables, county level | `https://api.census.gov/data/2024/acs/acs5?get=...&for=county:*&in=state:*` | 2024 | 3,222 counties (unique 5-digit GEOID) | 2026-11-14T17:09:24+00:00 |

## Route used for this fetch
Direct calls to api.census.gov returned the "Missing Key" page (HTTP 302) for every county
query because no `CENSUS_API_KEY` is configured in this environment. The data was therefore
retrieved live through the USAFacts Government Data Connector, source `census_acs`, tool
`getAcs5` (it proxies the same endpoint; accessed 2026-11-14), and loaded with
`python src/fetch_acs_data.py --connector-payload <raw.json> --vintage 2024`.
With `CENSUS_API_KEY` set, `python src/fetch_acs_data.py` calls the API directly, tries vintages
2024, 2023, 2022 in order and records the first that responds. The weekly refresh must provide the key.

## Variables
- `median_income`: B19013_001E Median household income (past 12 months, inflation-adjusted $)
- `population`: B01003_001E Total population
- `bachelors_degree`: Sum of B15003_022E..025E: population 25+ with bachelor's, master's, professional or doctorate degree
- `labor_force`: B23025_003E Civilian labor force, population 16+
- `median_rent`: B25064_001E Median gross rent ($)
- `commute_time`: Derived: B08013_001E aggregate travel time to work (minutes) / B08303_001E workers 16+ not working from home
- `owner_occupied`: B25003_002E Owner-occupied housing units
- `renter_occupied`: B25003_003E Renter-occupied housing units
- `median_income_moe`: B19013_001M margin of error (90% confidence)
- `population_moe`: B01003_001M margin of error (90% confidence)
- `median_rent_moe`: B25064_001M margin of error (90% confidence)

Note: the earlier version of this project mislabelled B23027_002E (16-19 year-old full-time
workers) as labor force and B08303_001E (count of commuters) as mean commute time. Both are
corrected here.

## Quality handling
- Census sentinel codes (e.g. -666666666, -555555555) are stored as null, never zero. Nulls per column: {'geoid': 0, 'county_name': 0, 'median_income': 1, 'population': 0, 'bachelors_degree': 0, 'labor_force': 0, 'median_rent': 7, 'commute_time': 1, 'owner_occupied': 0, 'renter_occupied': 0, 'median_income_moe': 1, 'population_moe': 3090, 'median_rent_moe': 7, 'state_fips': 0, 'county_fips': 0}.
- `population_moe` is null for 3,090 counties because ACS reports population as a controlled estimate (no margin of error).
- Modeling drops rows with null target or features (8 of 3,222); no imputation.
- CSV SHA-256: `6e18d68d500e17e959b6de8bef65895af6ffdc1360b1cac69960b26852609b8a`.

## Files
| File | Description |
|---|---|
| data/acs_county_data.csv | 3,222 county rows |
| data/acs_metadata.json | endpoint, vintage, route, fetch time, hash, null counts |
| reports/metrics.json | counts, vintage, endpoint, model metrics (written by src/train_model.py) |
| tests/fixtures/acs5_2024_county_sample.json | real trimmed API response (3 Alabama counties) used by the parser test |

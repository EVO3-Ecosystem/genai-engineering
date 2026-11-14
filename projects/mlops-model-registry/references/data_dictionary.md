# Data dictionary: ACS 5-year county estimates

Source file: `data/acs_county_data.csv` (provenance, query and fetch time: `DATA_SOURCES.md`, `reports/metrics.json`).

| Column | Type | Description |
|---|---|---|
| `geoid` | string | 5-digit county FIPS (state + county); unique. Read as text to keep leading zeros. |
| `county_name` | string | Census `NAME`, e.g. `Autauga County, Alabama`. |
| `median_income` | float | B19013_001E median household income, inflation-adjusted dollars; null for Census sentinel/suppressed. |
| `population` | float | B01003_001E total population. |
| `bachelors_degree` | float | Sum of B15003_022E..025E: population 25+ with a bachelor's or higher degree. |
| `labor_force` | float | B23025_003E civilian labor force, 16+. |
| `median_rent` | float | B25064_001E median gross rent, dollars; null where suppressed. |
| `commute_time` | float | Derived: B08013_001E aggregate travel minutes / B08303_001E workers; mean minutes. |
| `owner_occupied` | float | B25003_002E owner-occupied housing units. |
| `renter_occupied` | float | B25003_003E renter-occupied housing units. |
| `median_income_moe` | float | B19013_001M margin of error (90% confidence). |
| `population_moe` | float | B01003_001M margin of error; null where the Census reports none (e.g. controlled counts). |
| `median_rent_moe` | float | B25064_001M margin of error (90% confidence). |
| `state_fips` | string | 2-digit state FIPS. |
| `county_fips` | string | 3-digit county FIPS. |

Census sentinel codes (values <= -1000, e.g. -666666666) are stored as null, never zero.

# Data Sources

Status: reference implementation on real BLS data. No dataset is fabricated, padded or filled.

| Item | Value |
|------|-------|
| Publisher | U.S. Bureau of Labor Statistics |
| Endpoint | https://api.bls.gov/publicAPI/v2/timeseries/data/ |
| Retrieved via | GovBot get_bls_series connector (reads BLS Public Data API v2 live) |
| Fetched (UTC) | 2026-11-14T17:20:01Z |
| Records | 120 monthly rows, 2016-01 to 2025-12 |
| Local copy | `data/bls_series.csv`, provenance in `data/bls_fetch_meta.json` |

## Series

| BLS id | Column | Description |
|--------|--------|-------------|
| LNS14000000 | unemployment_rate | Unemployment rate, 16+, seasonally adjusted (percent) |
| LNS11300000 | labor_force_participation | Labor force participation rate, seasonally adjusted |
| LNS12000000 | civilian_employment | Civilian employment level, thousands, seasonally adjusted |
| CES0000000001 | nonfarm_payrolls | All employees, total nonfarm, thousands, seasonally adjusted |
| CES0500000003 | avg_hourly_earnings | Average hourly earnings, total private, dollars, seasonally adjusted |
| CUUR0000SA0 | cpi_u | CPI-U all items, 1982-84=100, not seasonally adjusted |

## Missing months

BLS published no October 2025 value for unemployment rate, participation, civilian employment and CPI-U (footnote: lapse in appropriations). They are stored as empty cells, and the affected feature and target rows are dropped from modeling. Payrolls and earnings have no gaps. Recent values may be preliminary and revised by BLS.

## Refresh

`python src/fetch_bls.py` re-pulls the full range (exit code 1 on any failure; `BLS_API_KEY` honored; unauthenticated API allows 25 requests per day), then `python -m src.retrain_pipeline` and `python generate_figures.py` recompute every reported number. The committed snapshot was ingested with `--from-connector-json` from the GovBot `get_bls_series` connector (same BLS v2 endpoint) because the direct daily quota was exhausted in the build sandbox. `tests/fixtures/bls_connector_sample.json` is a trimmed excerpt of that real response.

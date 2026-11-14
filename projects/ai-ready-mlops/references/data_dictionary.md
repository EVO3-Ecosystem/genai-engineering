# Data dictionary: BLS series and monitoring reports

Provenance, endpoint and refresh steps: `DATA_SOURCES.md`. Series ids and windows: `config.json`. Types are as read by pandas; `date` is stored as an ISO string (`YYYY-MM-DD`, first of month). Null counts and ranges were computed from the committed files. `tests/test_data_dictionary.py` fails if a column or key below is added, removed or renamed in the real file.

## `data/bls_series.csv`

120 rows, one per month, 2016-01 to 2025-12, no duplicate months.

| Column | Type | Nullable | Observed constraint | Description |
|---|---|---|---|---|
| `date` | string | no (0 null) | unique; 2016-01-01 to 2025-12-01 | Reference month (first day). |
| `unemployment_rate` | float | yes (1 null: 2025-10) | 3.4 to 14.8; unit percent | BLS `LNS14000000`, unemployment rate 16+, seasonally adjusted. Peak 14.8 is April 2020. |
| `labor_force_participation` | float | yes (1 null: 2025-10) | 60.1 to 63.3; unit percent | BLS `LNS11300000`, labor force participation rate, seasonally adjusted. |
| `civilian_employment` | float | yes (1 null: 2025-10) | 133185 to 163992; unit thousands of persons | BLS `LNS12000000`, civilian employment level, seasonally adjusted. |
| `nonfarm_payrolls` | float | no (0 null) | 130426 to 158548; unit thousands of jobs | BLS `CES0000000001`, all employees, total nonfarm, seasonally adjusted. |
| `avg_hourly_earnings` | float | no (0 null) | 25.37 to 37.02; unit US dollars per hour | BLS `CES0500000003`, average hourly earnings of all employees, total private, seasonally adjusted. |
| `cpi_u` | float | yes (1 null: 2025-10) | 236.916 to 324.8; index 1982-84=100 | BLS `CUUR0000SA0`, CPI-U all items, U.S. city average, NOT seasonally adjusted. |

Known gap: BLS published no October 2025 value for four series (lapse in appropriations); the cells are left empty, never imputed. Recent months may be preliminary and later revised by BLS.

## `data/bls_fetch_meta.json`

Top-level keys of the fetch provenance record.

| Key | Type | Nullable | Observed value | Description |
|---|---|---|---|---|
| `endpoint` | string | no | `https://api.bls.gov/publicAPI/v2/timeseries/data/` | BLS Public Data API v2 endpoint. |
| `retrieved_via` | string | no | GovBot `get_bls_series` connector | How the snapshot was actually pulled. |
| `series` | object | no | 6 entries | Map of BLS series id to column name in `bls_series.csv`. |
| `fetched_at_utc` | string | no | `2026-11-14T17:20:01Z` | UTC time the snapshot was fetched. |
| `n_records` | integer | no | 120 | Number of monthly rows in `bls_series.csv`. |
| `date_min` | string | no | `2016-01` | First month covered. |
| `date_max` | string | no | `2025-12` | Last month covered. |
| `unpublished_months_left_as_nan` | object | no | 4 series, each `["2025-10"]` | Months BLS did not publish, per column; left empty in the CSV. |

## `reports/ab_errors.csv`

44 rows: champion vs candidate absolute forecast error on the A/B holdout (2022-01 to 2025-11, months with a published target). Errors are in percentage points of unemployment rate.

| Column | Type | Nullable | Observed constraint | Description |
|---|---|---|---|---|
| `date` | string | no | unique; 2022-01-01 to 2025-08-01 | Forecast target month. |
| `control_abs_error` | float | no | 0.0095 to 0.2912 | Absolute error of the control (current) model. |
| `candidate_abs_error` | float | no | 0.0055 to 1.1104 | Absolute error of the candidate model. |

## `reports/monitor_replay.csv`

68 rows: month-by-month replay of the production model from 2020-01 to 2025-08 (unemployment rate, percent).

| Column | Type | Nullable | Observed constraint | Description |
|---|---|---|---|---|
| `date` | string | no | unique; 2020-01-01 to 2025-08-01 | Month being predicted. |
| `prediction` | float | no | 3.37 to 13.57 | Model forecast of the unemployment rate (percent). |
| `actual` | float | no | 3.4 to 14.8 | Observed BLS unemployment rate (percent). |
| `abs_error` | float | no | 0.0034 to 10.81 | `abs(prediction - actual)`, percentage points. |
| `latency_ms` | float | no | 0.95 to 1.40 | Measured inference latency per prediction, milliseconds. |
| `rolling_mae` | float | yes (5 null) | 0.064 to 3.594 | Rolling mean absolute error over the configured window (6 months); empty until the window fills. |

## `reports/promotions.csv`

Model-registry promotion audit log (1 row).

| Column | Type | Nullable | Observed constraint | Description |
|---|---|---|---|---|
| `id` | integer | no | unique; 1 | Promotion event id. |
| `experiment_name` | string | no | `bls-unemployment-forecast` | Registry experiment name. |
| `from_run_id` | float | yes (1 null) | empty on the initial promotion | Run previously in production; empty when there was none. |
| `to_run_id` | integer | no | 1 | Run promoted to production. |
| `promoted_by` | string | no | `initial_gate` | Actor or gate that promoted the run. |
| `reason` | string | no | `lowest time-series CV MAE` | Promotion rationale. |
| `metrics_at_promotion` | string (JSON) | no | keys `cv_mae`, `persistence_cv_mae_same_rows` | Metrics snapshot at promotion time; MAE in percentage points. |
| `promoted_at` | string (ISO-8601 UTC) | no | `2026-11-14T17:21:33+00:00` | When the promotion happened. |

## `reports/psi_timeline.csv`

106 rows: population stability index of feature distributions against the training reference, by month (2017-01 to 2025-12). Thresholds in `config.json`: warning 0.1, critical 0.25 (all observed values exceed critical).

| Column | Type | Nullable | Observed constraint | Description |
|---|---|---|---|---|
| `date` | string | no | unique; 2017-01-01 to 2025-12-01 | Month evaluated. |
| `mean_psi` | float | no | 0.7703 to 4.7094 | PSI averaged across features (dimensionless). |
| `max_psi` | float | no | 3.6142 to 7.756 | Largest per-feature PSI that month (dimensionless). |

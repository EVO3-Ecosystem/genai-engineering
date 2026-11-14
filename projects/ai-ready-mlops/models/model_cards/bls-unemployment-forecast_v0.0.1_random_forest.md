# Model card: bls-unemployment-forecast v0.0.1 (random_forest)

- Task: forecast the U.S. unemployment rate (BLS LNS14000000, seasonally adjusted) one month ahead from features at month t.
- Features: unemployment_rate, ur_chg_1m, labor_force_participation, payroll_mom_pct, avg_hourly_earnings_mom_pct, cpi_mom_pct (all derived from real BLS monthly series; see DATA_SOURCES.md).
- Training window: 2016-02 to 2019-12 (47 monthly rows). Seed: 42.
- Time-series cross-validation MAE (5 splits, training window only): 0.2451 percentage points.
- MAE on held-out window 2022-01 to 2025-11: 0.1216 percentage points.
- Final registry stage: staging/archived.
- Data fetched: 2026-11-14T17:20:01Z via GovBot get_bls_series connector (reads BLS Public Data API v2 live).

## Limitations
- Trained on very few rows (tens of months); a model trained before 2020 has never seen a recession.
- Not a forecast product. It exists to exercise registry, drift, monitoring and A/B logic on real data.
- BLS published no October 2025 value for several series; those months are excluded, not filled.

# AI-Ready MLOps Framework
## Reference implementation on real BLS data

**Status:** reference implementation on real BLS data. Every number below is computed by the code in this repo from live Bureau of Labor Statistics series and stored in `reports/metrics.json`. It is infrastructure (registry, drift detection, monitoring, A/B comparison, retraining gate) demonstrated on one real forecasting problem, not a forecasting product.

**Data:** 120 monthly records, 2016-01 to 2025-12, six BLS series (LNS14000000, LNS11300000, LNS12000000, CES0000000001, CES0500000003, CUUR0000SA0), fetched 2026-11-14T17:20:01Z via GovBot get_bls_series connector (reads BLS Public Data API v2 live). BLS published no October 2025 value for four series (lapse in appropriations); those months are left empty and excluded from modeling, never filled. See `DATA_SOURCES.md`.

**Problem:** forecast next month's U.S. unemployment rate (LNS14000000) from month-t features: level, 1-month change, labor-force participation, and month-over-month % change in payrolls, hourly earnings and CPI-U.

**Pipeline:** Train (2016-02..2019-12) -> Register -> Replay/monitor 2020-2025 -> PSI + KS drift -> Retrain on 2016-2021 -> A/B on held-out 2022-01..2025-11 -> Promote only if the config rule passes. All windows and thresholds are in `config.json`.

## Results (from `reports/metrics.json`)

- **Drift:** mean PSI against the 2016-2019 baseline is **3.6438** in the COVID window (2020-03..2021-12) versus **2.1385** between 2016-17 and 2018-19 inside the training era; max PSI 7.756 (labor-force participation) versus 7.2554 (unemployment level). Payroll growth PSI is 5.2851 in the COVID window and KS rejects equality (p<0.001). The post-COVID window (2022-2025) is still critical (mean PSI 1.6885), driven by lower participation. Caveat: windows hold only 17 to 71 monthly points, so PSI is noisy; even the training era is flagged on the slow downward trend of the unemployment level.
- **Registry:** 3 versions registered. Ridge v0.0.1 had the lower time-series CV MAE (0.1323 vs 0.2451 pp) and was promoted; production is v0.0.1.
- **Monitor:** replaying the production model over 2020-2025 breaches the rolling-MAE alert (>0.2646 pp) in 13 of 68 months, first on 2020-06; peak rolling MAE 3.5941 pp. Measured predict latency p50/p95 0.99/1.133 ms.
- **A/B (44 held-out months):** control v0.0.1 MAE 0.1141 pp vs candidate v0.0.2 (retrained through 2021) 0.3941 pp. Candidate **not promoted** (rule: at least 5% lower MAE and Wilcoxon p<0.05). Retraining on the COVID-era months made the linear model worse, and a naive persistence baseline (0.0909 pp) beats both models; these models are deliberately simple and exist to exercise the MLOps machinery.

![Registry Versions](figures/01_registry_versions.png)
![Drift Detection](figures/02_drift_detection.png)
![A/B Testing](figures/03_ab_testing.png)
![Monitoring Overview](figures/04_monitoring_overview.png)

## How to run

```bash
pip install -r requirements.txt
python src/fetch_bls.py            # live BLS pull -> data/bls_series.csv (exit 1 on failure; --dry-run available)
python -m src.retrain_pipeline     # registry, drift, monitor, A/B -> reports/metrics.json, models/model_cards/
python generate_figures.py         # figures/ from the reports
streamlit run dashboard.py
pytest tests
```

BLS_API_KEY is honored when set. The unauthenticated API v2 allows 25 requests a day; if the quota is spent, fetch_bls.py fails loudly. `--from-connector-json FILE` ingests a saved response from the GovBot `get_bls_series` connector, which reads the same endpoint (this is how the committed snapshot was obtained, because the direct quota was exhausted from the build sandbox).

## Repository structure

```
src/fetch_bls.py        real BLS fetch + parser
src/bls_data.py         CSV loader, feature engineering, window helpers
src/model_registry.py   SQLite registry (versions, tags, promotions)
src/drift_detector.py   PSI + KS between real windows, thresholds from config
src/monitor.py          month-by-month replay monitor, rolling-MAE alerts
src/ab_test.py          paired held-out comparison with promotion rule
src/retrain_pipeline.py end-to-end run, writes reports and model cards
src/deploy.py           promote / rollback CLI
config.json             series, windows, thresholds, seed
models/model_cards/     one card per registered version
tests/                  includes a trimmed real BLS JSON fixture
```

**License:** MIT. **About the Author:** Sierra Napier, MPA/MPH, AI Architect and Data Science Leader.

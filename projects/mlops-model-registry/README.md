# MLOps Model Registry

**Context:** Production-grade machine learning operations infrastructure — model versioning, automated retraining, A/B testing, and drift detection — demonstrated on real U.S. Census demographic data.

**Dataset:**
- [U.S. Census ACS API](https://www.census.gov/data/developers/data-sets/acs-5year.html) — American Community Survey 5-Year Estimates
- **Coverage:** 3,222 U.S. counties with demographic and economic features
- **Features:** Population, bachelor's-or-higher rate, labor force participation, median rent, mean commute time, homeownership rate
- **Target:** Median household income (regression)

**Objective:** Build a reproducible MLOps pipeline that demonstrates model registry, automated drift detection, A/B testing, and performance monitoring on real government data.

**Techniques:**
- Census API data ingestion
- Feature engineering (rates, ratios, log transforms)
- Random Forest and Ridge regression models
- Model versioning with JSON metadata registry
- Population Stability Index (PSI) for drift detection
- A/B testing framework for model comparison
- Performance monitoring dashboard

**Business Impact:**
- Production ML pipeline template for any tabular regression task
- Automated model comparison prevents regression in production
- Drift detection catches data distribution shifts before they degrade predictions
- Registry audit trail for compliance and reproducibility

---

## Key Figures

All numbers are computed by `src/train_model.py` and `src/generate_figures.py` and stored in `reports/metrics.json` (ACS 2024 5-year, 3,214 counties modeled, 643 held out).

![Registry Versions](figures/01_registry_versions.png)
*random_forest_v1 has 3% lower RMSE than ridge_v1 ($7,605 vs $7,875; R2 0.838 vs 0.826) on 643 held-out counties, ACS 2024 5-year.*

![Drift Detection](figures/02_drift_detection.png)
*PSI between the train and held-out splits is below 0.1 for every feature (max 0.029), as expected for a random split. It is a baseline for the mechanism, not evidence of real-world drift. Alert thresholds: >0.1 watch, >0.25 retrain.*

![A/B Testing](figures/03_ab_testing.png)
*Both models scored on the same held-out counties: MAE $5,567 (Random Forest) vs $5,748 (Ridge).*

![Monitoring Overview](figures/04_monitoring_overview.png)
*Feature importance (top: median_rent), residuals, income distribution (median $65,356) and error by county population quintile, all computed from the real data.*

---

**Files:**
- `notebooks/` — Analysis notebooks
- `src/fetch_acs_data.py` — Live Census API data fetch
- `src/train_model.py` — Model training and registry
- `src/generate_figures.py` — Figure generation
- `src/drift_detector.py` — PSI-based drift detection
- `src/ab_test.py` — A/B testing framework
- `src/monitor.py` — Performance monitoring
- `data/acs_county_data.csv` — 3,222 real county records (see reports/metrics.json)
- `models/` — Registry manifest, per-model metadata and model cards (`models/model_cards/`). Binaries are not committed: `python src/train_model.py` reproduces them into gitignored `artifacts/`
- `reports/metrics.json` — Counts, vintage, endpoint and metrics from the last run
- `DATA_SOURCES.md` — Endpoint, route, fetch date and data-quality notes
- `figures/` — Generated visualizations

**Status:** Complete. Reproduce: `python src/fetch_acs_data.py && python src/train_model.py && python src/generate_figures.py`.

---

**About the Author:** Sierra Napier, MPA/MPH — AI Architect & Data Science Leader.

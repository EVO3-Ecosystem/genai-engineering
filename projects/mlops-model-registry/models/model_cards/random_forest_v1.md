# Model card: random_forest_v1

## Summary
RandomForestRegressor regressor predicting county median household income from other ACS 5-year
county indicators. Trained by `src/train_model.py` (seed 42); the binary is not committed
and is reproduced into the gitignored `artifacts/` directory.

## Intended use
Demonstrating model registry, drift monitoring and A/B comparison mechanics on real public
data. Exploratory analysis of how county socio-economic indicators relate to income.

## Out-of-scope use
Not for individual-level income prediction, eligibility, credit, hiring or any decision about
people or places. Not a causal model. Not validated for any vintage other than ACS 2024.

## Data
U.S. Census Bureau ACS 5-year estimates, vintage 2024, county level
(`https://api.census.gov/data/2024/acs/acs5`), fetched 2026-11-14T17:09:24+00:00. 3214 counties used after dropping rows with
suppressed values (3222 fetched). Data SHA-256 `6e18d68d500e17e959b6de8bef65895af6ffdc1360b1cac69960b26852609b8a`.
Features: population, college_rate, labor_force_rate, median_rent, commute_time, owner_rate, pop_density_proxy. Target: `median_income`. Split: 80/20 random, seed 42
(2571 train / 643 test). Estimates carry sampling error (margins of error are in the data file);
the models ignore it.

## Metrics (held-out test set, real run)
| Metric | Value |
|---|---|
| RMSE | $7,605 |
| MAE | $5,567 |
| R2 | 0.838 |

## Limitations
- Random county split; spatial autocorrelation means neighbouring counties leak across the
  split, so test scores are optimistic for genuinely new regions.
- Median rent is a strong proxy for income, so the model largely learns the rent-income
  relationship rather than independent drivers.
- Survey estimates for small counties are noisy; no weighting by margin of error.
- Single train/test split; no confidence intervals on the metrics.

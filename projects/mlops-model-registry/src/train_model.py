"""Train and register models on real ACS county data. Fully reproducible (fixed seeds).

Model binaries go to the gitignored artifacts/ directory; metadata, manifest, model
cards and reports/metrics.json are written from the real run and committed.
"""
import hashlib
import json
import os
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED = 42
FEATURES = ["population", "college_rate", "labor_force_rate", "median_rent",
            "commute_time", "owner_rate", "pop_density_proxy"]
TARGET = "median_income"


def get_path(*parts):
    return os.path.join(PROJECT_ROOT, *parts)


def file_sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load_and_clean_data():
    """Load ACS data; rows with null (suppressed) target or features are dropped, not imputed."""
    df = pd.read_csv(get_path("data", "acs_county_data.csv"), dtype={"geoid": str})
    df["college_rate"] = df["bachelors_degree"] / df["population"]
    df["labor_force_rate"] = df["labor_force"] / df["population"]
    df["owner_rate"] = df["owner_occupied"] / (df["owner_occupied"] + df["renter_occupied"])
    df["pop_density_proxy"] = np.log1p(df["population"])
    df = df.replace([np.inf, -np.inf], np.nan).dropna(subset=FEATURES + [TARGET])
    df = df[df[TARGET] > 0].copy()
    return df, FEATURES, TARGET


def split(df):
    return train_test_split(df[FEATURES], df[TARGET], test_size=0.2, random_state=SEED)


def make_models():
    return {
        "random_forest_v1": RandomForestRegressor(n_estimators=100, random_state=SEED, n_jobs=-1),
        "ridge_v1": Ridge(alpha=1.0),
    }


MODEL_CARD = """# Model card: {name}

## Summary
{algorithm} regressor predicting county median household income from other ACS 5-year
county indicators. Trained by `src/train_model.py` (seed {seed}); the binary is not committed
and is reproduced into the gitignored `artifacts/` directory.

## Intended use
Demonstrating model registry, drift monitoring and A/B comparison mechanics on real public
data. Exploratory analysis of how county socio-economic indicators relate to income.

## Out-of-scope use
Not for individual-level income prediction, eligibility, credit, hiring or any decision about
people or places. Not a causal model. Not validated for any vintage other than ACS {vintage}.

## Data
U.S. Census Bureau ACS 5-year estimates, vintage {vintage}, county level
(`{endpoint}`), fetched {fetched}. {n_records} counties used after dropping rows with
suppressed values ({n_total} fetched). Data SHA-256 `{data_hash}`.
Features: {features}. Target: `{target}`. Split: 80/20 random, seed {seed}
({n_train} train / {n_test} test). Estimates carry sampling error (margins of error are in the data file);
the models ignore it.

## Metrics (held-out test set, real run)
| Metric | Value |
|---|---|
| RMSE | ${rmse:,.0f} |
| MAE | ${mae:,.0f} |
| R2 | {r2:.3f} |

## Limitations
- Random county split; spatial autocorrelation means neighbouring counties leak across the
  split, so test scores are optimistic for genuinely new regions.
- Median rent is a strong proxy for income, so the model largely learns the rent-income
  relationship rather than independent drivers.
- Survey estimates for small counties are noisy; no weighting by margin of error.
- Single train/test split; no confidence intervals on the metrics.
"""


def train_and_register_models():
    df_all = pd.read_csv(get_path("data", "acs_county_data.csv"))
    df, features, target = load_and_clean_data()
    X_train, X_test, y_train, y_test = split(df)
    data_path = get_path("data", "acs_county_data.csv")
    data_hash = file_sha256(data_path)
    with open(get_path("data", "acs_metadata.json")) as f:
        data_meta = json.load(f)

    artifacts = get_path("artifacts")
    registry_dir = get_path("models")
    cards_dir = os.path.join(registry_dir, "model_cards")
    for d in (artifacts, cards_dir, get_path("reports")):
        os.makedirs(d, exist_ok=True)

    trained_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    results = {}
    for name, model in make_models().items():
        print(f"Training {name}...")
        model.fit(X_train, y_train)
        pred = model.predict(X_test)
        metrics = {
            "rmse": float(np.sqrt(mean_squared_error(y_test, pred))),
            "mae": float(mean_absolute_error(y_test, pred)),
            "r2": float(r2_score(y_test, pred)),
            "n_test": int(len(y_test)),
        }
        joblib.dump(model, os.path.join(artifacts, f"{name}.joblib"))
        algorithm = type(model).__name__
        meta = {
            "model_name": name, "version": "1.0.0", "trained_at_utc": trained_at,
            "features": features, "target": target, "metrics": metrics,
            "n_train": int(len(X_train)), "n_test": int(len(X_test)),
            "algorithm": algorithm, "hyperparameters": model.get_params(),
            "seed": SEED, "data_sha256": data_hash, "data_vintage": data_meta["vintage"],
            "artifact_path": f"artifacts/{name}.joblib (gitignored; reproduce with src/train_model.py)",
        }
        with open(os.path.join(registry_dir, f"{name}_meta.json"), "w") as f:
            json.dump(meta, f, indent=2)
        with open(os.path.join(cards_dir, f"{name}.md"), "w") as f:
            f.write(MODEL_CARD.format(
                name=name, algorithm=algorithm, seed=SEED, vintage=data_meta["vintage"],
                endpoint=data_meta["endpoint"], fetched=data_meta["fetched_at_utc"],
                n_records=len(df), n_total=len(df_all), data_hash=data_hash,
                features=", ".join(features), target=target, n_train=len(X_train),
                n_test=len(X_test), rmse=metrics["rmse"], mae=metrics["mae"], r2=metrics["r2"]))
        results[name] = metrics
        print(f"  RMSE: ${metrics['rmse']:,.0f}, MAE: ${metrics['mae']:,.0f}, R2: {metrics['r2']:.3f}")

    best = min(results, key=lambda k: results[k]["rmse"])
    others = [k for k in results if k != best]
    rmse_gain = 100 * (1 - results[best]["rmse"] / results[others[0]]["rmse"])
    manifest = {
        "registry_version": "1.0", "last_updated_utc": trained_at,
        "models": list(results), "best_model": best, "all_metrics": results,
        "data_sha256": data_hash, "data_vintage": data_meta["vintage"],
    }
    with open(os.path.join(registry_dir, "registry_manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)

    report = {
        "n_records": int(len(df_all)), "n_modeled": int(len(df)),
        "vintage": data_meta["vintage"], "endpoint": data_meta["endpoint"],
        "route": data_meta["route"], "fetched_at_utc": data_meta["fetched_at_utc"],
        "data_sha256": data_hash, "models": results,
        "headline": (f"{best} has {rmse_gain:.0f}% lower RMSE than {others[0]} "
                     f"(${results[best]['rmse']:,.0f} vs ${results[others[0]]['rmse']:,.0f}; "
                     f"R2 {results[best]['r2']:.3f} vs {results[others[0]]['r2']:.3f}) "
                     f"on {len(y_test)} held-out counties, ACS {data_meta['vintage']} 5-year."),
    }
    with open(get_path("reports", "metrics.json"), "w") as f:
        json.dump(report, f, indent=2)
    print(f"Best model: {best}\n{report['headline']}")
    return results


if __name__ == "__main__":
    train_and_register_models()

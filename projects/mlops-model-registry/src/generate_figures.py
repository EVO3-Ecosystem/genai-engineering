"""Generate figures from the real run. Models are reproduced via src/train_model.py first."""
import json
import os

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from train_model import FEATURES, get_path, load_and_clean_data, split

plt.style.use("seaborn-v0_8-whitegrid")
os.makedirs(get_path("figures"), exist_ok=True)
MODELS = ["random_forest_v1", "ridge_v1"]


def calculate_psi(expected, actual, buckets=10):
    """Population Stability Index using shared quantile bin edges of the expected sample."""
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, buckets + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.clip(np.histogram(expected, edges)[0] / len(expected), 1e-4, None)
    a = np.clip(np.histogram(actual, edges)[0] / len(actual), 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))


def main():
    with open(get_path("reports", "metrics.json")) as f:
        report = json.load(f)
    vintage = report["vintage"]
    df, _, target = load_and_clean_data()
    X_train, X_test, _y_train, y_test = split(df)
    loaded = {}
    for m in MODELS:
        path = get_path("artifacts", f"{m}.joblib")
        if not os.path.exists(path):
            raise SystemExit(f"{path} missing: run src/train_model.py first")
        loaded[m] = joblib.load(path)

    # 1. Registry versions: separate panels (different units)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.5))
    for ax, key, label in zip(axes, ["rmse", "mae", "r2"], ["RMSE ($)", "MAE ($)", "R2"]):
        vals = [report["models"][m][key] for m in MODELS]
        ax.bar(MODELS, vals, color=["coral", "steelblue"])
        ax.set_title(label)
        for i, v in enumerate(vals):
            ax.text(i, v, f"{v:,.3f}" if key == "r2" else f"{v:,.0f}", ha="center", va="bottom")
        ax.tick_params(axis="x", rotation=15)
    fig.suptitle(f"Model registry comparison, ACS {vintage} 5-year, {len(y_test)} held-out counties",
                 fontweight="bold")
    plt.tight_layout()
    plt.savefig(get_path("figures", "01_registry_versions.png"), dpi=150, bbox_inches="tight")
    plt.close()

    # 2. Drift: PSI between train and held-out test sets (random split baseline, expected stable)
    psi = {f: calculate_psi(X_train[f].values, X_test[f].values) for f in FEATURES}
    fig, ax = plt.subplots(figsize=(10, 6))
    colors = ["seagreen" if v < 0.1 else "gold" if v < 0.25 else "crimson" for v in psi.values()]
    bars = ax.barh(list(psi), list(psi.values()), color=colors)
    ax.axvline(0.1, color="green", linestyle="--", label="Stable (<0.1)")
    ax.axvline(0.25, color="red", linestyle="--", label="Significant (>0.25)")
    ax.set_xlabel("Population Stability Index (PSI)")
    ax.set_title("Feature drift: train vs held-out split (random-split baseline)", fontweight="bold")
    ax.legend()
    for bar, val in zip(bars, psi.values()):
        ax.text(val + 0.001, bar.get_y() + bar.get_height() / 2, f"{val:.3f}", va="center", fontsize=9)
    plt.tight_layout()
    plt.savefig(get_path("figures", "02_drift_detection.png"), dpi=150, bbox_inches="tight")
    plt.close()

    # 3. A/B on the held-out test set
    preds = {m: loaded[m].predict(X_test) for m in MODELS}
    err = {m: np.abs(y_test.values - preds[m]) for m in MODELS}
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    axes[0].scatter(y_test, preds["random_forest_v1"], alpha=0.3, label="Random Forest", color="coral")
    axes[0].scatter(y_test, preds["ridge_v1"], alpha=0.3, label="Ridge", color="steelblue")
    axes[0].plot([y_test.min(), y_test.max()], [y_test.min(), y_test.max()], "k--", label="Perfect")
    axes[0].set_xlabel("Actual median income ($)")
    axes[0].set_ylabel("Predicted ($)")
    axes[0].set_title("Held-out counties: prediction vs actual")
    axes[0].legend()
    axes[1].hist(err["random_forest_v1"], bins=30, alpha=0.5, color="coral",
                 label=f"RF (MAE=${err['random_forest_v1'].mean():,.0f})")
    axes[1].hist(err["ridge_v1"], bins=30, alpha=0.5, color="steelblue",
                 label=f"Ridge (MAE=${err['ridge_v1'].mean():,.0f})")
    axes[1].set_xlabel("Absolute error ($)")
    axes[1].set_title("Error distribution")
    axes[1].legend()
    plt.tight_layout()
    plt.savefig(get_path("figures", "03_ab_testing.png"), dpi=150, bbox_inches="tight")
    plt.close()

    # 4. Monitoring overview (all panels computed from the data)
    rf = loaded["random_forest_v1"]
    resid = y_test.values - preds["random_forest_v1"]
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    imp = pd.Series(rf.feature_importances_, index=FEATURES).sort_values()
    axes[0, 0].barh(imp.index, imp.values, color="steelblue")
    axes[0, 0].set_title("Feature importance (Random Forest)")
    axes[0, 1].hist(resid, bins=40, color="coral", edgecolor="white")
    axes[0, 1].axvline(0, color="black", linestyle="--")
    axes[0, 1].set_title(f"RF residuals (mean={resid.mean():,.0f}, sd={resid.std():,.0f})")
    axes[1, 0].hist(df[target], bins=50, color="seagreen", edgecolor="white")
    axes[1, 0].axvline(df[target].median(), color="red", linestyle="--",
                       label=f"Median: ${df[target].median():,.0f}")
    axes[1, 0].set_title("County median income distribution")
    axes[1, 0].legend()
    deciles = pd.qcut(X_test["population"], 5, duplicates="drop")
    mae_by_pop = pd.Series(err["random_forest_v1"], index=X_test.index).groupby(deciles, observed=True).mean()
    axes[1, 1].bar([str(i) for i in range(len(mae_by_pop))], mae_by_pop.values, color="steelblue")
    axes[1, 1].set_xlabel("Population quintile (small to large)")
    axes[1, 1].set_ylabel("RF MAE ($)")
    axes[1, 1].set_title("RF error by county population quintile")
    plt.tight_layout()
    plt.savefig(get_path("figures", "04_monitoring_overview.png"), dpi=150, bbox_inches="tight")
    plt.close()

    imp_top = imp.index[-1]
    report["psi_train_vs_test"] = psi
    report["top_feature"] = imp_top
    report["median_income_usd"] = float(df[target].median())
    with open(get_path("reports", "metrics.json"), "w") as f:
        json.dump(report, f, indent=2)
    print("Figures written. PSI:", psi, "top feature:", imp_top)


if __name__ == "__main__":
    main()

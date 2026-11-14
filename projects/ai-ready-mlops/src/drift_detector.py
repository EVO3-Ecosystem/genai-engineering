#!/usr/bin/env python3
"""
drift_detector.py - PSI and KS drift detection between real time windows.

Thresholds come from config.json (drift.psi_warning, drift.psi_critical, drift.ks_alpha):
- PSI < warning        : stable
- warning <= PSI <= critical : warning
- PSI > critical       : critical

The baseline distribution stored with a registered model is the actual training
window values of each feature (not a parametric summary).
"""

import json
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

from src.model_registry import ModelRegistry

DEFAULTS = {"psi_warning": 0.1, "psi_critical": 0.25, "ks_alpha": 0.05, "psi_bins": 10}


def calculate_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """PSI with bin edges at quantiles of the expected (baseline) sample.

    Outer bins are open-ended so out-of-range actual values are counted, and empty
    bins are floored at 1e-4 to keep the log finite.
    """
    expected = np.asarray(expected, dtype=float)
    actual = np.asarray(actual, dtype=float)
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        edges = np.array([expected.min() - 1e-9, expected.max() + 1e-9])
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, bins=edges)[0] / len(expected)
    a = np.histogram(actual, bins=edges)[0] / len(actual)
    e, a = np.clip(e, 1e-4, None), np.clip(a, 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))


def ks_test(expected: np.ndarray, actual: np.ndarray) -> tuple[float, float]:
    stat, p_value = ks_2samp(expected, actual)
    return float(stat), float(p_value)


def classify_psi(psi: float, warning: float = 0.1, critical: float = 0.25) -> str:
    if psi < warning:
        return "stable"
    return "warning" if psi <= critical else "critical"


def classify_ks(p_value: float, alpha: float = 0.05) -> str:
    return "drift" if p_value < alpha else "stable"


def compare_windows(
    expected: pd.DataFrame, actual: pd.DataFrame, features: list[str], thresholds: dict | None = None
) -> dict[str, Any]:
    """PSI + KS per feature between a baseline window and a monitored window."""
    t = {**DEFAULTS, **(thresholds or {})}
    out: dict[str, Any] = {"n_expected": len(expected), "n_actual": len(actual), "features": {}}
    worst = "stable"
    rank = {"stable": 0, "warning": 1, "critical": 2}
    for feat in features:
        e, a = expected[feat].dropna().values, actual[feat].dropna().values
        if len(e) == 0 or len(a) == 0:
            raise ValueError(f"empty window for feature {feat}")
        psi = calculate_psi(e, a, int(t["psi_bins"]))
        ks_stat, ks_p = ks_test(e, a)
        psi_status = classify_psi(psi, t["psi_warning"], t["psi_critical"])
        ks_status = classify_ks(ks_p, t["ks_alpha"])
        out["features"][feat] = {
            "psi": round(psi, 4), "psi_status": psi_status,
            "ks_statistic": round(ks_stat, 4), "ks_p_value": round(ks_p, 6), "ks_status": ks_status,
            "expected_mean": round(float(e.mean()), 4), "actual_mean": round(float(a.mean()), 4),
            "expected_std": round(float(e.std()), 4), "actual_std": round(float(a.std()), 4),
        }
        level = psi_status if ks_status == "stable" else "critical"
        if rank[level] > rank[worst]:
            worst = level
    psis = [v["psi"] for v in out["features"].values()]
    out["overall_alert"] = worst
    out["max_psi"] = round(max(psis), 4)
    out["mean_psi"] = round(float(np.mean(psis)), 4)
    return out


class DriftDetector:
    """Drift detection against the baseline stored with the production model."""

    def __init__(self, registry: ModelRegistry, thresholds: dict | None = None) -> None:
        self.registry = registry
        self.thresholds = {**DEFAULTS, **(thresholds or {})}

    def get_production_baseline(self, experiment_name: str) -> dict[str, Any]:
        run = self.registry.get_production_run(experiment_name)
        if not run:
            raise ValueError(f"No production model for {experiment_name}")
        return {
            "run_id": run["id"],
            "version": run["version"],
            "baseline": self.registry.load_json(run["id"], "baseline_distribution.json"),
        }

    def detect_drift_for_experiment(
        self, experiment_name: str, current_data: pd.DataFrame, feature_names: list[str], window_label: str = ""
    ) -> dict[str, Any]:
        info = self.get_production_baseline(experiment_name)
        baseline = pd.DataFrame({f: info["baseline"][f] for f in feature_names})
        result = compare_windows(baseline, current_data, feature_names, self.thresholds)
        result.update({
            "experiment": experiment_name, "baseline_version": info["version"],
            "baseline_run_id": info["run_id"], "window": window_label,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        return result


def main() -> None:
    from src.bls_data import (
        FEATURES,
        build_features,
        load_config,
        load_series,
        window,
        windows,
    )

    cfg = load_config()
    feats = build_features(load_series())
    w = windows(cfg)
    base = window(feats, w["train"])
    for label in ("train_ref_b", "covid_shock", "recovery"):
        res = compare_windows(base, window(feats, w[label]), FEATURES, cfg["drift"])
        print(f"{label} {w[label]} vs train {w['train']}: {res['overall_alert']} (max PSI {res['max_psi']})")
        print(json.dumps({k: v["psi"] for k, v in res["features"].items()}))


if __name__ == "__main__":
    main()

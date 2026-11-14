#!/usr/bin/env python3
"""
retrain_pipeline.py - End-to-end MLOps run on real BLS monthly data.

Steps (all windows and thresholds from config.json):
 1. Train two next-month unemployment-rate forecasters (Ridge, RandomForest) on the
    pre-COVID window, register both, promote the better time-series-CV MAE.
 2. Replay the production model month by month over the monitored window (monitor).
 3. Measure PSI/KS drift of each window against the stored training baseline.
 4. If the COVID window is critical, retrain on the extended window (regression gate),
    register as a candidate.
 5. A/B compare production vs candidate on a held-out window, promote only on the rule.
 6. Write reports/metrics.json, reports/*.csv and models/model_cards/*.md.

Usage:
    python src/fetch_bls.py && python -m src.retrain_pipeline
"""

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.ab_test import ABTestFramework
from src.bls_data import (
    DATA_DIR,
    FEATURES,
    TARGET,
    build_features,
    load_config,
    load_series,
    window,
    windows,
)
from src.drift_detector import DriftDetector, compare_windows
from src.model_registry import ModelRegistry
from src.monitor import ReplayMonitor

BASE = Path(__file__).resolve().parent.parent
REPORTS = BASE / "reports"
CARDS = BASE / "models" / "model_cards"
EXPERIMENT = "bls-unemployment-forecast"


def make_model(kind: str, seed: int):
    if kind == "ridge":
        return make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    if kind == "random_forest":
        return RandomForestRegressor(n_estimators=200, max_depth=6, random_state=seed)
    raise ValueError(kind)


def cv_mae(kind: str, train: pd.DataFrame, seed: int) -> float:
    errs = []
    for tr, te in TimeSeriesSplit(n_splits=5).split(train):
        m = make_model(kind, seed).fit(train.iloc[tr][FEATURES], train.iloc[tr][TARGET])
        errs.append(np.mean(np.abs(m.predict(train.iloc[te][FEATURES]) - train.iloc[te][TARGET])))
    return float(np.mean(errs))


def persistence_mae(df: pd.DataFrame) -> float:
    """Naive baseline: next month's rate equals this month's."""
    return float(np.mean(np.abs(df["unemployment_rate"] - df[TARGET])))


def register(reg: ModelRegistry, kind: str, train: pd.DataFrame, bounds, seed: int, note: str) -> dict[str, Any]:
    model = make_model(kind, seed).fit(train[FEATURES], train[TARGET])
    score = cv_mae(kind, train, seed)
    rid = reg.start_run(EXPERIMENT, kind, {"seed": seed, "train_window": list(bounds), "n_train": len(train)})
    reg.log_metrics(rid, {"cv_mae": score, "persistence_cv_mae_same_rows": persistence_mae(train)})
    reg.save_model(rid, model)
    reg.save_json(rid, {f: train[f].tolist() for f in FEATURES}, "baseline_distribution.json")
    reg.set_tag(rid, "stage", "staging")
    reg.set_tag(rid, "note", note)
    run = reg.get_run(rid)
    return {"run_id": rid, "version": run["version"], "kind": kind, "cv_mae": score, "model": model,
            "train_window": list(bounds), "n_train": len(train)}


def write_card(info: dict[str, Any], stage: str, holdout_mae: float, holdout_bounds, meta: dict) -> None:
    CARDS.mkdir(parents=True, exist_ok=True)
    text = f"""# Model card: {EXPERIMENT} v{info['version']} ({info['kind']})

- Task: forecast the U.S. unemployment rate (BLS LNS14000000, seasonally adjusted) one month ahead from features at month t.
- Features: {', '.join(FEATURES)} (all derived from real BLS monthly series; see DATA_SOURCES.md).
- Training window: {info['train_window'][0]} to {info['train_window'][1]} ({info['n_train']} monthly rows). Seed: 42.
- Time-series cross-validation MAE (5 splits, training window only): {info['cv_mae']:.4f} percentage points.
- MAE on held-out window {holdout_bounds[0]} to {holdout_bounds[1]}: {holdout_mae:.4f} percentage points.
- Final registry stage: {stage}.
- Data fetched: {meta['fetched_at_utc']} via {meta['retrieved_via']}.

## Limitations
- Trained on very few rows (tens of months); a model trained before 2020 has never seen a recession.
- Not a forecast product. It exists to exercise registry, drift, monitoring and A/B logic on real data.
- BLS published no October 2025 value for several series; those months are excluded, not filled.
"""
    (CARDS / f"{EXPERIMENT}_v{info['version']}_{info['kind']}.md").write_text(text)


def psi_timeline(feats: pd.DataFrame, base: pd.DataFrame, cfg: dict, months: int = 12) -> pd.DataFrame:
    """Mean/max PSI of each trailing `months` window versus the training baseline."""
    rows = []
    valid = feats.dropna(subset=FEATURES)
    for end in valid.loc[:"2025-12"].index[months - 1:]:
        cur = valid.loc[:end].iloc[-months:]
        res = compare_windows(base, cur, FEATURES, {**cfg["drift"], "psi_bins": 5})
        rows.append({"date": end, "mean_psi": res["mean_psi"], "max_psi": res["max_psi"]})
    return pd.DataFrame(rows).set_index("date")


def main() -> int:
    cfg = load_config()
    seed = cfg["seed"]
    w = windows(cfg)
    meta = json.loads((DATA_DIR / "bls_fetch_meta.json").read_text())
    feats = build_features(load_series())

    # fresh, reproducible registry
    for p in (DATA_DIR / "registry.db", DATA_DIR / "models"):
        shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
    shutil.rmtree(CARDS, ignore_errors=True)
    reg = ModelRegistry(str(DATA_DIR / "registry.db"))

    train = window(feats, w["train"], need_target=True)
    versions = [register(reg, k, train, w["train"], seed, "pre-COVID training") for k in ("ridge", "random_forest")]
    champion = min(versions, key=lambda v: v["cv_mae"])
    reg.promote(EXPERIMENT, champion["run_id"], promoted_by="initial_gate", reason="lowest time-series CV MAE")

    # monitor: replay production model over the monitored window
    mon_df = window(feats, ("2020-01", "2025-12"), need_target=True)
    monitor = ReplayMonitor(cfg["monitor"]["rolling_window_months"], cfg["monitor"]["mae_alert_multiple"])
    replay = monitor.replay(champion["model"], mon_df)
    mon_summary = monitor.alerts(replay, champion["cv_mae"])

    # drift
    detector = DriftDetector(reg, cfg["drift"])
    drift = {}
    base = window(feats, w["train"])
    drift["train_era"] = compare_windows(window(feats, w["train_ref_a"]), window(feats, w["train_ref_b"]), FEATURES, cfg["drift"])
    drift["train_era"]["window"] = f"{w['train_ref_a']} vs {w['train_ref_b']}"
    for label in ("covid_shock", "recovery"):
        res = detector.detect_drift_for_experiment(EXPERIMENT, window(feats, w[label]), FEATURES, label)
        res["window_bounds"] = list(w[label])
        drift[label] = res

    # retrain on drift
    candidate = None
    if drift["covid_shock"]["overall_alert"] == "critical":
        retrain_df = window(feats, w["retrain"], need_target=True)
        candidate = register(reg, champion["kind"], retrain_df, w["retrain"], seed, "retrained after critical drift")

    # A/B on held-out window
    holdout = window(feats, w["ab_holdout"], need_target=True)
    ab = None
    if candidate is not None:
        framework = ABTestFramework(reg, cfg["ab_test"]["min_relative_improvement"], cfg["ab_test"]["alpha"])
        ab = framework.run_ab_test(EXPERIMENT, candidate["run_id"], holdout)
    final_prod = reg.get_production_run(EXPERIMENT)

    # holdout MAE for every registered version (for cards and figures)
    all_versions = versions + ([candidate] if candidate else [])
    models = {}
    for v in all_versions:
        h = float(np.mean(ABTestFramework.score(v["model"], holdout)))
        stage = "production" if v["run_id"] == final_prod["id"] else "staging/archived"
        models[f"v{v['version']}_{v['kind']}"] = {
            "run_id": v["run_id"], "kind": v["kind"], "train_window": v["train_window"], "n_train": v["n_train"],
            "cv_mae": round(v["cv_mae"], 4), "holdout_mae": round(h, 4), "final_stage": stage,
        }
        write_card(v, stage, h, w["ab_holdout"], meta)

    # outputs
    REPORTS.mkdir(parents=True, exist_ok=True)
    replay.to_csv(REPORTS / "monitor_replay.csv")
    if ab:
        ab.pop("per_month").to_csv(REPORTS / "ab_errors.csv")
    psi_timeline(feats, base, cfg).to_csv(REPORTS / "psi_timeline.csv")
    pd.DataFrame(reg.get_promotion_history(EXPERIMENT)).to_csv(REPORTS / "promotions.csv", index=False)

    ref, cov = drift["train_era"], drift["covid_shock"]
    persistence = persistence_mae(holdout)
    headline = (
        f"{meta['n_records']} real BLS monthly records ({meta['date_min']} to {meta['date_max']}). "
        f"Mean PSI vs the 2016-2019 baseline is {cov['mean_psi']} in the COVID window vs {ref['mean_psi']} within the training era; "
        f"max PSI {cov['max_psi']} vs {ref['max_psi']}."
    )
    if ab:
        headline += (f" A/B on {w['ab_holdout'][0]}..{w['ab_holdout'][1]} (n={ab['n']}): control MAE {ab['control_mae']} vs "
                     f"candidate {ab['candidate_mae']} (naive persistence {round(persistence, 4)}); promoted={ab['promoted']}.")
    metrics = {
        "status": "reference implementation on real BLS data",
        "n_records": meta["n_records"],
        "endpoint": meta["endpoint"],
        "retrieved_via": meta["retrieved_via"],
        "series_ids": meta["series"],
        "unpublished_months_left_as_nan": meta["unpublished_months_left_as_nan"],
        "fetched_at_utc": meta["fetched_at_utc"],
        "date_min": meta["date_min"],
        "date_max": meta["date_max"],
        "windows": cfg["windows"],
        "thresholds": {k: cfg[k] for k in ("drift", "monitor", "ab_test")},
        "drift": {k: {"mean_psi": v["mean_psi"], "max_psi": v["max_psi"], "overall_alert": v["overall_alert"],
                      "n_expected": v["n_expected"], "n_actual": v["n_actual"],
                      "psi": {f: r["psi"] for f, r in v["features"].items()},
                      "ks_p_value": {f: r["ks_p_value"] for f, r in v["features"].items()}} for k, v in drift.items()},
        "monitor": mon_summary,
        "models": models,
        "persistence_baseline_holdout_mae": round(persistence, 4),
        "ab_test": ab,
        "final_production_version": final_prod["version"],
        "run_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "headline": headline,
    }
    (REPORTS / "metrics.json").write_text(json.dumps(metrics, indent=2, default=str))
    print(headline)
    return 0


if __name__ == "__main__":
    sys.exit(main())

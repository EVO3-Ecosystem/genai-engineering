#!/usr/bin/env python3
"""
generate_figures.py - Draw the four README figures from real pipeline outputs.

Reads reports/metrics.json and reports/*.csv (written by `python -m src.retrain_pipeline`)
and data/bls_series.csv. Fails if any input is missing; nothing is hard-coded.

Outputs figures/01_registry_versions.png .. 04_monitoring_overview.png
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE = Path(__file__).resolve().parent
REPORTS, FIG = BASE / "reports", BASE / "figures"
COLORS = {"production": "#2a9d8f", "staging/archived": "#e9c46a"}


def need(path: Path) -> Path:
    if not path.exists():
        sys.exit(f"missing {path}; run src/fetch_bls.py and `python -m src.retrain_pipeline` first")
    return path


def main() -> None:
    m = json.loads(need(REPORTS / "metrics.json").read_text())
    raw = pd.read_csv(need(BASE / "data" / "bls_series.csv"), parse_dates=["date"], index_col="date")
    replay = pd.read_csv(need(REPORTS / "monitor_replay.csv"), parse_dates=["date"], index_col="date")
    ab_err = pd.read_csv(need(REPORTS / "ab_errors.csv"), parse_dates=["date"], index_col="date")
    timeline = pd.read_csv(need(REPORTS / "psi_timeline.csv"), parse_dates=["date"], index_col="date")
    promos = pd.read_csv(need(REPORTS / "promotions.csv"))
    FIG.mkdir(exist_ok=True)
    plt.style.use("seaborn-v0_8-whitegrid")
    src_note = f"Source: BLS Public Data API v2, fetched {m['fetched_at_utc']}"

    # 1 registry versions
    names = list(m["models"])
    fig, ax = plt.subplots(1, 2, figsize=(14, 5))
    x = range(len(names))
    ax[0].bar([i - 0.2 for i in x], [m["models"][n]["cv_mae"] for n in names], 0.4, label="CV MAE (training window)", color="#8ecae6")
    ax[0].bar([i + 0.2 for i in x], [m["models"][n]["holdout_mae"] for n in names], 0.4, label="Holdout MAE",
              color=[COLORS[m["models"][n]["final_stage"]] for n in names], edgecolor="black")
    ax[0].axhline(m["persistence_baseline_holdout_mae"], color="red", ls="--", label="Naive persistence (holdout)")
    ax[0].set_xticks(list(x)); ax[0].set_xticklabels([n.replace("_", "\n", 1) for n in names], fontsize=8)
    ax[0].set_ylabel("MAE (percentage points)"); ax[0].legend(fontsize=8)
    ax[0].set_title("Registered versions: next-month unemployment-rate MAE", fontweight="bold")
    ax[1].axis("off")
    rows = [[n, f"{m['models'][n]['train_window'][0]}..{m['models'][n]['train_window'][1]}", m["models"][n]["n_train"],
             m["models"][n]["final_stage"]] for n in names]
    t = ax[1].table(cellText=rows, colLabels=["version", "train window", "rows", "stage"], loc="center")
    t.auto_set_font_size(False); t.set_fontsize(9); t.scale(1, 1.8)
    ax[1].set_title("Registry lineage", fontweight="bold")
    fig.text(0.01, 0.01, src_note, fontsize=7)
    plt.tight_layout(); plt.savefig(FIG / "01_registry_versions.png", dpi=150); plt.close()

    # 2 drift
    fig, ax = plt.subplots(2, 2, figsize=(14, 10))
    feats = list(m["drift"]["covid_shock"]["psi"])
    pos = range(len(feats))
    ax[0, 0].barh([i + 0.2 for i in pos], [m["drift"]["train_era"]["psi"][f] for f in feats], 0.4, label="within training era (2016-17 vs 2018-19)", color="#8ecae6")
    ax[0, 0].barh([i - 0.2 for i in pos], [m["drift"]["covid_shock"]["psi"][f] for f in feats], 0.4, label="COVID window vs training", color="#e76f51")
    ax[0, 0].set_yticks(list(pos)); ax[0, 0].set_yticklabels(feats, fontsize=8)
    for v, c in ((m["thresholds"]["drift"]["psi_warning"], "orange"), (m["thresholds"]["drift"]["psi_critical"], "red")):
        ax[0, 0].axvline(v, color=c, ls="--")
    ax[0, 0].set_xlabel("PSI"); ax[0, 0].legend(fontsize=7); ax[0, 0].set_title("PSI by feature", fontweight="bold")
    ax[0, 1].barh([i for i in pos], [max(m["drift"]["covid_shock"]["ks_p_value"][f], 1e-6) for f in feats], color="#e76f51")
    ax[0, 1].set_xscale("log")
    ax[0, 1].axvline(m["thresholds"]["drift"]["ks_alpha"], color="red", ls="--", label="alpha")
    ax[0, 1].set_yticks(list(pos)); ax[0, 1].set_yticklabels(feats, fontsize=8)
    ax[0, 1].set_xlabel("KS p-value, log scale (floored at 1e-6)"); ax[0, 1].legend(); ax[0, 1].set_title("KS test", fontweight="bold")
    ur = raw["unemployment_rate"]
    ax[1, 0].plot(ur.index, ur, color="#1f77b4")
    ax[1, 0].axvspan(pd.Timestamp("2016-02-01"), pd.Timestamp("2019-12-31"), color="#8ecae6", alpha=0.3, label="training window")
    ax[1, 0].axvspan(pd.Timestamp("2020-03-01"), pd.Timestamp("2021-12-31"), color="#e76f51", alpha=0.25, label="COVID window")
    ax[1, 0].set_ylabel("Unemployment rate (%)"); ax[1, 0].legend(); ax[1, 0].set_title("BLS LNS14000000, monthly", fontweight="bold")
    ax[1, 1].plot(timeline.index, timeline["mean_psi"], label="mean PSI (trailing 12 months)")
    ax[1, 1].plot(timeline.index, timeline["max_psi"], label="max PSI", alpha=0.7)
    ax[1, 1].axhline(m["thresholds"]["drift"]["psi_critical"], color="red", ls="--")
    ax[1, 1].set_yscale("symlog", linthresh=0.5); ax[1, 1].legend(); ax[1, 1].set_title("Trailing-window PSI vs training baseline", fontweight="bold")
    fig.text(0.01, 0.005, src_note, fontsize=7)
    plt.tight_layout(); plt.savefig(FIG / "02_drift_detection.png", dpi=150); plt.close()

    # 3 A/B
    ab = m["ab_test"]
    fig, ax = plt.subplots(1, 2, figsize=(14, 5))
    ax[0].plot(ab_err.index, ab_err["control_abs_error"], label=f"control v{ab['control_version']}")
    ax[0].plot(ab_err.index, ab_err["candidate_abs_error"], label=f"candidate v{ab['candidate_version']}")
    ax[0].set_ylabel("Absolute error (pp)"); ax[0].legend(); ax[0].set_title(f"Held-out months, n={ab['n']} (same real inputs to both)", fontweight="bold")
    ax[1].bar(["control", "candidate", "naive persistence"], [ab["control_mae"], ab["candidate_mae"], m["persistence_baseline_holdout_mae"]],
              color=["#1f77b4", "#ff7f0e", "#999999"], edgecolor="black")
    ax[1].set_ylabel("MAE (pp)")
    ax[1].set_title(f"Decision: promoted={ab['promoted']} (rel. improvement {ab['relative_improvement']:.2f}, Wilcoxon p={ab['wilcoxon_p_one_sided']:.3f})", fontsize=10, fontweight="bold")
    fig.text(0.01, 0.01, src_note, fontsize=7)
    plt.tight_layout(); plt.savefig(FIG / "03_ab_testing.png", dpi=150); plt.close()

    # 4 monitoring
    mon = m["monitor"]
    fig, ax = plt.subplots(2, 2, figsize=(14, 9))
    ax[0, 0].plot(replay.index, replay["actual"], label="actual (BLS)")
    ax[0, 0].plot(replay.index, replay["prediction"], label="production forecast", alpha=0.8)
    ax[0, 0].set_ylabel("Unemployment rate (%)"); ax[0, 0].legend(); ax[0, 0].set_title("Replay of production model, 2020-2025", fontweight="bold")
    ax[0, 1].plot(replay.index, replay["rolling_mae"], color="#e76f51")
    ax[0, 1].axhline(mon["alert_threshold_mae"], color="red", ls="--", label=f"alert threshold {mon['alert_threshold_mae']}")
    ax[0, 1].set_yscale("log"); ax[0, 1].legend(); ax[0, 1].set_title("Rolling MAE (config window)", fontweight="bold")
    ax[1, 0].hist(replay["latency_ms"], bins=30, color="#2a9d8f")
    ax[1, 0].set_xlabel("measured predict() latency (ms)")
    ax[1, 0].set_title(f"Latency p50/p95/p99 = {mon['latency_ms']['p50']}/{mon['latency_ms']['p95']}/{mon['latency_ms']['p99']} ms", fontweight="bold")
    ax[1, 1].axis("off")
    log = "\n".join(f"#{r.id}: run {'-' if pd.isna(r.from_run_id) else int(r.from_run_id)} -> run {int(r.to_run_id)} by {r.promoted_by}\n     {r.reason}" for r in promos.itertuples())
    ax[1, 1].text(0.0, 0.95, log, va="top", fontsize=9, family="monospace", wrap=True)
    ax[1, 1].text(0.0, 0.5, f"Final production: v{m['final_production_version']}\nAlert months: {mon['n_alert_months']} of {mon['n_months']} (first {mon['first_alert_month']})", fontsize=10)
    ax[1, 1].set_title("Promotion log (registry)", fontweight="bold")
    fig.text(0.01, 0.005, src_note, fontsize=7)
    plt.tight_layout(); plt.savefig(FIG / "04_monitoring_overview.png", dpi=150); plt.close()
    print("Saved 4 figures to", FIG)


if __name__ == "__main__":
    main()

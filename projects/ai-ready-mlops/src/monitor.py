#!/usr/bin/env python3
"""
monitor.py - Replay monitor: score a registered model on real, time-ordered months.

Each month t the production model forecasts the unemployment rate for t+1 from
features known at t; once BLS publishes t+1 the absolute error is recorded. Latency is
measured around the real predict() call. Alert thresholds come from config.json
(monitor.rolling_window_months, monitor.mae_alert_multiple).
"""

import time
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from src.bls_data import FEATURES, TARGET


class ReplayMonitor:
    def __init__(self, rolling_window_months: int = 6, mae_alert_multiple: float = 2.0) -> None:
        self.window = rolling_window_months
        self.multiple = mae_alert_multiple

    def replay(self, model: Any, df: pd.DataFrame) -> pd.DataFrame:
        """One row per month: prediction, actual, abs_error, measured latency_ms."""
        rows: List[Dict[str, Any]] = []
        for date, row in df.iterrows():
            x = row[FEATURES].to_frame().T.astype(float)
            t0 = time.perf_counter()
            pred = float(model.predict(x)[0])
            latency_ms = (time.perf_counter() - t0) * 1000
            rows.append({
                "date": date, "prediction": pred, "actual": float(row[TARGET]),
                "abs_error": abs(pred - float(row[TARGET])), "latency_ms": latency_ms,
            })
        out = pd.DataFrame(rows).set_index("date")
        out["rolling_mae"] = out["abs_error"].rolling(self.window).mean()
        return out

    def alerts(self, replayed: pd.DataFrame, reference_mae: float) -> Dict[str, Any]:
        """Months where rolling MAE exceeds multiple x the reference (training CV) MAE."""
        limit = self.multiple * reference_mae
        breach = replayed[replayed["rolling_mae"] > limit]
        lat = replayed["latency_ms"].to_numpy()
        return {
            "reference_mae": round(reference_mae, 4),
            "alert_threshold_mae": round(limit, 4),
            "n_months": int(len(replayed)),
            "n_alert_months": int(len(breach)),
            "first_alert_month": breach.index[0].strftime("%Y-%m") if len(breach) else None,
            "peak_rolling_mae": round(float(replayed["rolling_mae"].max()), 4),
            "latency_ms": {
                "p50": round(float(np.percentile(lat, 50)), 3),
                "p95": round(float(np.percentile(lat, 95)), 3),
                "p99": round(float(np.percentile(lat, 99)), 3),
            },
        }

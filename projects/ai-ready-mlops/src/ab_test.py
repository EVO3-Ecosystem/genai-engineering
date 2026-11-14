#!/usr/bin/env python3
"""
ab_test.py - Compare two registered model versions on a real held-out window.

Both versions score every month of the window (shadow evaluation on identical real
inputs, so the comparison is paired). Decision rule from config.json (ab_test):
promote the candidate only if its MAE is lower by at least min_relative_improvement
AND a one-sided paired Wilcoxon test on absolute errors has p < alpha.
"""

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

from src.bls_data import FEATURES, TARGET
from src.model_registry import ModelRegistry


class ABTestFramework:
    def __init__(self, registry: ModelRegistry, min_relative_improvement: float = 0.05, alpha: float = 0.05) -> None:
        self.registry = registry
        self.margin = min_relative_improvement
        self.alpha = alpha

    def get_models_for_experiment(self, experiment_name: str, candidate_run_id: int) -> Dict[str, Any]:
        control = self.registry.get_production_run(experiment_name)
        if not control:
            raise ValueError(f"No production model for {experiment_name}")
        if candidate_run_id == control["id"]:
            raise ValueError("candidate is already production")
        return {"control": control, "candidate": self.registry.get_run(candidate_run_id)}

    @staticmethod
    def score(model: Any, df: pd.DataFrame) -> np.ndarray:
        return np.abs(model.predict(df[FEATURES]) - df[TARGET].to_numpy())

    def analyze(self, control_err: np.ndarray, candidate_err: np.ndarray) -> Dict[str, Any]:
        c_mae, k_mae = float(np.mean(control_err)), float(np.mean(candidate_err))
        rel = (c_mae - k_mae) / c_mae if c_mae > 0 else 0.0
        diff = control_err - candidate_err
        p = float(wilcoxon(diff, alternative="greater").pvalue) if np.any(diff != 0) else 1.0
        return {
            "n": int(len(control_err)),
            "control_mae": round(c_mae, 4), "candidate_mae": round(k_mae, 4),
            "relative_improvement": round(rel, 4), "wilcoxon_p_one_sided": round(p, 6),
            "candidate_wins_share": round(float(np.mean(diff > 0)), 4),
            "promote_candidate": bool(rel >= self.margin and p < self.alpha),
        }

    def run_ab_test(
        self, experiment_name: str, candidate_run_id: int, holdout: pd.DataFrame, auto_promote: bool = True
    ) -> Dict[str, Any]:
        m = self.get_models_for_experiment(experiment_name, candidate_run_id)
        control_model = self.registry.load_model(m["control"]["id"])
        candidate_model = self.registry.load_model(candidate_run_id)
        ce, ke = self.score(control_model, holdout), self.score(candidate_model, holdout)
        result = self.analyze(ce, ke)
        result.update({"control_version": m["control"]["version"], "candidate_version": m["candidate"]["version"],
                       "control_run_id": m["control"]["id"], "candidate_run_id": candidate_run_id})
        if auto_promote and result["promote_candidate"]:
            self.registry.promote(experiment_name, candidate_run_id, promoted_by="ab_test",
                                  reason=f"MAE {result['candidate_mae']} vs {result['control_mae']} on holdout")
            result["promoted"] = True
        else:
            result["promoted"] = False
        result["per_month"] = pd.DataFrame(
            {"control_abs_error": ce, "candidate_abs_error": ke}, index=holdout.index
        )
        return result

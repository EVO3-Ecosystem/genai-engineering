"""bls_data.py - Load data/bls_series.csv (real BLS monthly series) and build model features."""

import json
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

BASE = Path(__file__).resolve().parent.parent
DATA_DIR = BASE / "data"
CONFIG_PATH = BASE / "config.json"
CSV_PATH = DATA_DIR / "bls_series.csv"

FEATURES: List[str] = [
    "unemployment_rate",
    "ur_chg_1m",
    "labor_force_participation",
    "payroll_mom_pct",
    "avg_hourly_earnings_mom_pct",
    "cpi_mom_pct",
]
TARGET = "unemployment_rate_next"


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text())


def load_series(path: Path = CSV_PATH) -> pd.DataFrame:
    if not Path(path).exists():
        raise FileNotFoundError(f"{path} not found; run `python src/fetch_bls.py` first (no fallback data is used)")
    return pd.read_csv(path, parse_dates=["date"], index_col="date")


def build_features(raw: pd.DataFrame) -> pd.DataFrame:
    """Month t features -> unemployment rate at t+1. Months BLS did not publish stay NaN and drop out."""
    f = pd.DataFrame(index=raw.index)
    f["unemployment_rate"] = raw["unemployment_rate"]
    f["ur_chg_1m"] = raw["unemployment_rate"].diff()
    f["labor_force_participation"] = raw["labor_force_participation"]
    f["payroll_mom_pct"] = raw["nonfarm_payrolls"].pct_change(fill_method=None) * 100
    f["avg_hourly_earnings_mom_pct"] = raw["avg_hourly_earnings"].pct_change(fill_method=None) * 100
    f["cpi_mom_pct"] = raw["cpi_u"].pct_change(fill_method=None) * 100
    f[TARGET] = raw["unemployment_rate"].shift(-1)
    return f


def window(df: pd.DataFrame, bounds: Tuple[str, str], need_target: bool = False) -> pd.DataFrame:
    """Rows with month in [start, end] (inclusive, 'YYYY-MM'), complete cases only."""
    cols = FEATURES + ([TARGET] if need_target else [])
    out = df.loc[bounds[0]:bounds[1]]
    return out.dropna(subset=cols)


def windows(cfg: dict) -> Dict[str, Tuple[str, str]]:
    return {k: tuple(v) for k, v in cfg["windows"].items()}

#!/usr/bin/env python3
"""dashboard.py - Streamlit view of the real pipeline outputs (reports/metrics.json, reports/*.csv).

Run: streamlit run dashboard.py   (after `python src/fetch_bls.py && python -m src.retrain_pipeline`)
"""

import json
from pathlib import Path

import pandas as pd
import streamlit as st

REPORTS = Path(__file__).resolve().parent / "reports"

st.set_page_config(page_title="AI-Ready MLOps (BLS)", layout="wide")
metrics_path = REPORTS / "metrics.json"
if not metrics_path.exists():
    st.error("reports/metrics.json not found. Run `python src/fetch_bls.py` then `python -m src.retrain_pipeline`.")
    st.stop()
m = json.loads(metrics_path.read_text())

st.title("MLOps monitoring on real BLS data")
st.caption(f"{m['status']} | {m['n_records']} monthly records {m['date_min']}..{m['date_max']} | fetched {m['fetched_at_utc']}")
st.write(m["headline"])

t1, t2, t3, t4 = st.tabs(["Registry", "Drift", "A/B test", "Monitor"])
with t1:
    st.dataframe(pd.DataFrame(m["models"]).T)
    st.dataframe(pd.read_csv(REPORTS / "promotions.csv"))
with t2:
    st.dataframe(pd.DataFrame({k: v["psi"] for k, v in m["drift"].items()}))
    st.line_chart(pd.read_csv(REPORTS / "psi_timeline.csv", index_col="date"))
with t3:
    st.json({k: v for k, v in (m["ab_test"] or {}).items()})
    st.line_chart(pd.read_csv(REPORTS / "ab_errors.csv", index_col="date"))
with t4:
    st.json(m["monitor"])
    st.line_chart(pd.read_csv(REPORTS / "monitor_replay.csv", index_col="date")[["actual", "prediction"]])

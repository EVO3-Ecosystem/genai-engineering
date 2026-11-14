"""Streamlit dashboard over the real fetched corpus and computed metrics.

Run with: streamlit run dashboard.py  (after python src/run_pipeline.py)
"""

import json
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Document Classification", layout="wide")

try:
    df = pd.read_parquet(ROOT / "data" / "processed" / "cleaned_documents.parquet")
    metrics = json.loads((ROOT / "reports" / "metrics.json").read_text())
except FileNotFoundError as exc:
    st.error(f"Missing artifact ({exc}). Run `python src/run_pipeline.py` first.")
    st.stop()

st.title("Document classification on live public sources")
st.caption(f"{metrics['n_records']} documents from arXiv, PubMed and Wikipedia, fetched {metrics['fetched_at_utc']}. "
           f"{metrics['headline']}")

sources = st.sidebar.multiselect("Source", sorted(df["source"].unique()), default=sorted(df["source"].unique()))
view = df[df["source"].isin(sources)]
c1, c2, c3 = st.columns(3)
c1.metric("Documents", len(view))
c2.metric("Labels", view["label"].nunique())
c3.metric("Median length (chars)", int(view["text"].str.len().median()))
st.bar_chart(view["label"].value_counts())

st.subheader("Held-out metrics")
rows = [{"model": n, "accuracy": m["accuracy"], "macro_f1": m["macro_f1"]} for n, m in metrics["models"].items()]
st.dataframe(pd.DataFrame(rows), hide_index=True)
for n, m in metrics["models"].items():
    with st.expander(f"{n}: per-class F1 and confusion matrix"):
        st.json(m["per_class_f1"])
        st.dataframe(pd.DataFrame(m["confusion_matrix"], index=m["labels"], columns=m["labels"]))

st.subheader("Try a document")
model_path = ROOT / "models" / "tfidf_logreg.joblib"
idx = st.number_input("Document index", 0, max(len(view) - 1, 0), 0)
row = view.iloc[int(idx)]
st.write(f"**{row['title']}**  ({row['source']}, true label `{row['label']}`)  [{row['url']}]({row['url']})")
st.write(row["text"][:1500])
if model_path.exists():
    pipe = joblib.load(model_path)
    st.metric("TF-IDF + LR prediction", pipe.predict([row["text"]])[0])
else:
    st.info("Run `python src/train_classifier.py` to create models/tfidf_logreg.joblib.")

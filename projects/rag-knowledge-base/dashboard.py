"""Streamlit dashboard: live search over the arXiv corpus plus corpus and eval statistics.

Run `make data index eval` first. Nothing is shown unless it was computed from real files.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from config import ARTIFACTS, CORPUS_CSV, METRICS  # noqa: E402

st.set_page_config(page_title="RAG Knowledge Base", layout="wide")
st.title("RAG Knowledge Base: arXiv cs.CL / cs.IR / cs.LG / cs.AI search")


@st.cache_data
def load_corpus() -> pd.DataFrame | None:
    return pd.read_csv(CORPUS_CSV, dtype=str).fillna("") if CORPUS_CSV.exists() else None


@st.cache_resource
def load_retriever():
    from retriever import Retriever

    return Retriever()


corpus = load_corpus()
if corpus is None:
    st.error("data/corpus.csv not found. Run: python src/fetch_arxiv.py")
    st.stop()

tab_search, tab_stats, tab_eval = st.tabs(["Search", "Corpus stats", "Eval"])

with tab_search:
    query = st.text_input("Query", "retrieval augmented generation for question answering")
    k = st.slider("Top-K", 1, 10, 5)
    rerank = st.checkbox("Cross-encoder rerank", value=True)
    if st.button("Search"):
        if not (ARTIFACTS / "faiss.index").exists():
            st.error("Index not built. Run: python src/build_index.py")
        else:
            for hit in load_retriever().search(query, k=k, rerank=rerank):
                st.markdown(f"**{hit['rank']}. [{hit['title']}]({hit['url']})**  \n"
                            f"`{hit['categories']}` | {hit['published'][:10]} | score {hit['score']:.3f}")
                st.caption(hit["abstract"][:400] + "...")

with tab_stats:
    words = corpus["abstract"].str.split().str.len()
    st.dataframe(pd.DataFrame({
        "Metric": ["Papers", "Earliest submission", "Latest submission", "Mean abstract words"],
        "Value": [len(corpus), corpus["published"].min()[:10], corpus["published"].max()[:10],
                  round(float(words.mean()), 1)],
    }), width="stretch")
    st.bar_chart(corpus["categories"].str.split(";").explode().value_counts().head(15))

with tab_eval:
    if METRICS.exists():
        m = json.loads(METRICS.read_text(encoding="utf-8"))
        st.write(m["headline"])
        st.caption(m["eval"]["benchmark"])
        rows = [{"query set": q, "mode": mode, **vals}
                for q, modes in m["eval"]["results"].items() for mode, vals in modes.items()]
        st.dataframe(pd.DataFrame(rows), width="stretch")
    else:
        st.info("reports/metrics.json not found. Run: make eval")

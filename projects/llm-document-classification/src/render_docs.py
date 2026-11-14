"""Render README.md and DATA_SOURCES.md from data/dataset_manifest.json and reports/metrics.json.

No figure in the docs is typed by hand: re-run after src/run_pipeline.py.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def table(rows, header):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main() -> None:
    man = json.loads((ROOT / "data" / "dataset_manifest.json").read_text())
    met = json.loads((ROOT / "reports" / "metrics.json").read_text())
    names = list(met["models"])
    labels = met["models"][names[0]]["labels"]
    perf = table([[n, f"{m['accuracy']:.3f}", f"{m['macro_f1']:.3f}",
                   *[f"{m['per_source_accuracy'][s]:.3f}" for s in sorted(m['per_source_accuracy'])]]
                  for n, m in met["models"].items()],
                 ["Model", "Accuracy", "Macro-F1", *[f"{s} acc" for s in sorted(met['models'][names[0]]['per_source_accuracy'])]])
    f1 = table([[l, man["by_label"][l], *[f"{met['models'][n]['per_class_f1'][l]:.3f}" for n in names]] for l in labels],
               ["Label", "Documents", *[f"F1 {n}" for n in names]])
    src = table([[s, c] for s, c in man["by_source"].items()], ["Source", "Documents"])
    readme = f"""# LLM Document Classification

Classify real documents from three live public APIs (arXiv, PubMed, Wikipedia) into {met['n_classes']} labels taken from
source metadata, comparing a TF-IDF baseline with sentence-embedding features. Every number below is computed by the
pipeline (`src/render_docs.py` renders this file from `reports/metrics.json` and `data/dataset_manifest.json`).

**Headline:** {met['headline']}. Corpus fetched {man['fetched_at_utc']}.

## Dataset

{src}

Total: **{man['total_documents']}** documents. Labels: arXiv primary category, PubMed MeSH major-topic group,
Wikipedia category membership (rules in `DATA_SOURCES.md`). No hand labels, no padding.

## Results (held-out {met['n_test']} of {met['n_records']}, stratified, seed {met['split']['seed']})

{perf}

{f1}

Caveats: one split, no confidence intervals. Source identity is easy to detect from style, so most errors are
within-source (arXiv categories overlap, notably cs.LG). Labels are source-derived, not expert annotations.

## Figures

![Class distribution](figures/class_distribution.png)
![Document length](figures/document_length_distribution.png)
![Model comparison](figures/model_comparison.png)
![Per-class F1](figures/per_class_f1.png)
![Confusion matrix, {names[0]}](figures/confusion_matrix_{names[0]}.png)
![Confusion matrix, {names[1]}](figures/confusion_matrix_{names[1]}.png)

## Run

```bash
cd projects/llm-document-classification
pip install -r requirements.txt
python src/run_pipeline.py        # fetch (exits 1 below --min-results) -> train -> figures
python src/render_docs.py         # regenerate this README and DATA_SOURCES.md
python run_notebook.py            # execute notebooks
streamlit run dashboard.py
pytest tests
```

## Layout

- `src/fetch_documents.py` live fetch, label rules, parquet + sample + manifest
- `src/train_classifier.py` TF-IDF + LR and MiniLM + LR, writes `reports/metrics.json`
- `src/run_pipeline.py`, `src/render_docs.py`, `generate_figures.py`, `dashboard.py`, `run_notebook.py`
- `models/model_cards/document_classifier.md`, `tests/` (parser tests use real trimmed API responses in `tests/fixtures/`)
"""
    (ROOT / "README.md").write_text(readme)
    queries = "\n".join(f"  - {q}" for qs in man["queries"].values() for q in qs)
    ds = f"""# Data Sources

All documents are fetched live by `src/fetch_documents.py` (User-Agent `genai-engineering-research/1.0 (portfolio data pipeline)`,
at most about 1 request/s per host, 3 s for arXiv, Retry-After honoured on 429).

| Source | Endpoint | Label rule | Documents |
|---|---|---|---|
| arXiv | {man['endpoints']['arxiv']} | {man['label_rules']['arxiv']} | {man['by_source']['arxiv']} |
| PubMed | {', '.join(man['endpoints']['pubmed'])} | {man['label_rules']['pubmed']} | {man['by_source']['pubmed']} |
| Wikipedia | {man['endpoints']['wikipedia']} | {man['label_rules']['wikipedia']} (lead-section extract) | {man['by_source']['wikipedia']} |

- Fetched at (UTC): {man['fetched_at_utc']}; total {man['total_documents']} documents; file sha256 `{man['sha256']}`
- Queries:
{queries}

## Files

| File | Description |
|---|---|
| data/processed/cleaned_documents.parquet | corpus: doc_id, source, label, title, text, fetched_at, url |
| data/sample/demo_100.csv | at most 100-row stratified sample of the corpus |
| data/dataset_manifest.json | counts, queries, label rules, hash |
| reports/metrics.json | metrics, endpoints, query, fetched_at_utc |

## Refresh

`python src/run_pipeline.py` re-fetches everything; it fails with exit 1 rather than padding if fewer than 900 documents are returned.
"""
    (ROOT / "DATA_SOURCES.md").write_text(ds)


if __name__ == "__main__":
    main()

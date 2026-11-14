# LLM Document Classification

Classify real documents from three live public APIs (arXiv, PubMed, Wikipedia) into 15 labels taken from
source metadata, comparing a TF-IDF baseline with sentence-embedding features. Every number below is computed by the
pipeline (`src/render_docs.py` renders this file from `reports/metrics.json` and `data/dataset_manifest.json`).

**Headline:** minilm_logreg: accuracy 0.917, macro-F1 0.916 on 240 held-out documents (15 classes, 1200 live-fetched records). Corpus fetched 2026-11-14T19:48:54Z.

## Dataset

| Source | Documents |
|---|---|
| arxiv | 400 |
| pubmed | 400 |
| wikipedia | 400 |

Total: **1200** documents. Labels: arXiv primary category, PubMed MeSH major-topic group,
Wikipedia category membership (rules in `DATA_SOURCES.md`). No hand labels, no padding.

## Results (held-out 240 of 1200, stratified, seed 42)

| Model | Accuracy | Macro-F1 | arxiv acc | pubmed acc | wikipedia acc |
|---|---|---|---|---|---|
| tfidf_logreg | 0.883 | 0.882 | 0.762 | 0.887 | 1.000 |
| minilm_logreg | 0.917 | 0.916 | 0.825 | 0.938 | 0.988 |

| Label | Documents | F1 tfidf_logreg | F1 minilm_logreg |
|---|---|---|---|
| arxiv/cs.CL | 80 | 0.824 | 0.941 |
| arxiv/cs.CR | 80 | 0.839 | 0.828 |
| arxiv/cs.CV | 80 | 0.722 | 0.824 |
| arxiv/cs.LG | 80 | 0.500 | 0.581 |
| arxiv/cs.RO | 80 | 0.903 | 0.968 |
| pubmed/Cardiovascular Diseases | 80 | 0.909 | 0.933 |
| pubmed/Diabetes Mellitus | 80 | 0.903 | 0.941 |
| pubmed/Mental Disorders | 80 | 0.882 | 0.909 |
| pubmed/Neoplasms | 80 | 0.867 | 0.938 |
| pubmed/Respiratory Tract Diseases | 80 | 0.875 | 0.938 |
| wikipedia/Chemical elements | 80 | 1.000 | 1.000 |
| wikipedia/Mammals of Europe | 80 | 1.000 | 0.968 |
| wikipedia/Mountains of Switzerland | 80 | 1.000 | 0.970 |
| wikipedia/Operas | 80 | 1.000 | 1.000 |
| wikipedia/Programming languages | 80 | 1.000 | 1.000 |

Caveats: one split, no confidence intervals. Source identity is easy to detect from style, so most errors are
within-source (arXiv categories overlap, notably cs.LG). Labels are source-derived, not expert annotations.

## Figures

![Class distribution](figures/class_distribution.png)
![Document length](figures/document_length_distribution.png)
![Model comparison](figures/model_comparison.png)
![Per-class F1](figures/per_class_f1.png)
![Confusion matrix, tfidf_logreg](figures/confusion_matrix_tfidf_logreg.png)
![Confusion matrix, minilm_logreg](figures/confusion_matrix_minilm_logreg.png)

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

# Model card: document classifiers (TF-IDF + LR, MiniLM embeddings + LR)

All numbers live in `reports/metrics.json`, written by `src/train_classifier.py`; this card does not restate them.

## Models
- `tfidf_logreg`: scikit-learn TF-IDF (1-2 grams) + logistic regression, trained from scratch on this corpus.
- `minilm_logreg`: frozen `sentence-transformers/all-MiniLM-L6-v2` embeddings (384-d) + logistic regression trained here.

## Base model licence (from the Hugging Face model card)
`sentence-transformers/all-MiniLM-L6-v2`: Apache-2.0, 22.7M parameters, BERT architecture, English
(https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). The embedding model is downloaded at run time and not redistributed here.

## Data
Live public APIs (arXiv, PubMed E-utilities, Wikipedia). Labels come from source metadata: arXiv primary category,
PubMed MeSH major-topic query group, Wikipedia category membership. See `DATA_SOURCES.md` and `data/dataset_manifest.json`.

## Intended use and limits
Portfolio demonstration of text classification. Labels are source-derived, not expert-annotated, and source identity is
strongly implied by writing style, so cross-source separation is easy; the informative signal is within-source
confusion (e.g. cs.LG vs cs.CV, Neoplasms vs Respiratory Tract Diseases). Not for clinical or production decisions.
Evaluation is a single stratified 80/20 split with a fixed seed; no cross-validation, so differences of a few
points between models are within noise.

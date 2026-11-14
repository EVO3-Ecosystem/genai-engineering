# Data dictionary: document classification corpus

Provenance, endpoints, queries and label rules: `DATA_SOURCES.md` and `data/dataset_manifest.json`. Types are as read by pandas (string columns are `str`). Null counts and ranges were computed from the committed files. `tests/test_data_dictionary.py` fails if a column or key below is added, removed or renamed in the real file.

## `data/processed/cleaned_documents.parquet`

1200 rows, 7 columns, 15 labels x 80 documents each, 3 sources x 400 documents.

| Column | Type | Nullable | Observed constraint | Description |
|---|---|---|---|---|
| `doc_id` | string | no (0 null) | unique (1200); prefix `<source>:` always equals `source` | Source-qualified id: arXiv id with version, PMID, or Wikipedia page id. |
| `source` | string | no | `arxiv`, `pubmed`, `wikipedia` (400 each) | Corpus the document came from. |
| `label` | string | no | 15 values, 80 rows each, form `<source>/<category>` | Target class, e.g. `arxiv/cs.CL`, `pubmed/Neoplasms`, `wikipedia/Operas`. |
| `title` | string | no | unique (1200) | Document title. |
| `text` | string | no | length 200 to 5446 characters; 1199 distinct | Abstract (arXiv, PubMed) or lead extract (Wikipedia); the classifier input. One text is shared by two documents. A few records retain HTML entities (2 contain `&lt;`). |
| `fetched_at` | string (UTC) | no | single value `2026-11-14T19:48:54Z` | Time the fetch ran. |
| `url` | string | no | unique (1200) | Canonical page URL of the document. |

## `data/sample/demo_100.csv`

100-row stratified demo subset of the corpus (2 to 7 rows per label); same columns and meaning as the parquet file, drawn from it. The `text` column is HTML-escaped for display in one row (entities such as `&lt;b&gt;`), so it is not byte-identical to the parquet text.

| Column | Type | Nullable | Observed constraint | Description |
|---|---|---|---|---|
| `doc_id` | string | no | unique (100) | As in the parquet. |
| `source` | string | no | `arxiv`, `pubmed`, `wikipedia` | As in the parquet. |
| `label` | string | no | 15 values | As in the parquet. |
| `title` | string | no | unique (100) | As in the parquet. |
| `text` | string | no | length 219 to 5446 characters | Document text (may contain HTML entities). |
| `fetched_at` | string (UTC) | no | single value | As in the parquet. |
| `url` | string | no | unique (100) | As in the parquet. |

## `data/dataset_manifest.json`

| Key | Type | Nullable | Observed value | Description |
|---|---|---|---|---|
| `total_documents` | integer | no | 1200 | Row count of the parquet. |
| `fetched_at_utc` | string | no | `2026-11-14T19:48:54Z` | Fetch time. |
| `per_class_target` | integer | no | 80 | Documents requested per label. |
| `by_source` | object | no | 3 entries, 400 each | Document count per source. |
| `by_label` | object | no | 15 entries, 80 each | Document count per label. |
| `endpoints` | object | no | arxiv, pubmed, wikipedia | API endpoints used. |
| `queries` | object | no | 5 queries per source | Exact queries and filters used. |
| `label_rules` | object | no | arxiv, pubmed, wikipedia | How each source's label was assigned (arXiv primary category; PubMed MeSH major-topic subtree, ambiguous PMIDs dropped; Wikipedia direct category member). |
| `sha256` | string | no | 64 hex characters | SHA-256 of the parquet file at fetch time. |

## `reports/predictions.csv`

240 rows: test-set predictions of both classifiers (16 per true label).

| Column | Type | Nullable | Observed constraint | Description |
|---|---|---|---|---|
| `doc_id` | string | no | unique (240); subset of `test_doc_ids` in `split.json` | Test document id. |
| `source` | string | no | `arxiv`, `pubmed`, `wikipedia` | Source of the document. |
| `true_label` | string | no | 15 values | Ground-truth label. |
| `pred_tfidf_logreg` | string | no | 15 values | Label predicted by the TF-IDF + logistic regression baseline. |
| `pred_minilm_logreg` | string | no | 15 values | Label predicted by MiniLM embeddings + logistic regression. |

## `reports/split.json`

| Key | Type | Nullable | Observed value | Description |
|---|---|---|---|---|
| `seed` | integer | no | 42 | Random seed of the stratified split. |
| `train_doc_ids` | list of string | no | 960 ids | Training document ids (80%). |
| `test_doc_ids` | list of string | no | 240 ids, disjoint from train | Held-out test document ids (20%). |

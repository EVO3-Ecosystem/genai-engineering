# Data dictionary: data/corpus.csv

One row per arXiv paper, fetched live by `src/fetch_arxiv.py` from the arXiv API.

| Column | Type | Description |
|---|---|---|
| `id` | string | arXiv identifier without version suffix (for example `2611.17334`); unique |
| `title` | string | Paper title, whitespace-normalised |
| `abstract` | string | Abstract text from the Atom `summary` element, whitespace-normalised |
| `categories` | string | `;`-separated arXiv category terms; the first is the primary category |
| `published` | string | UTC timestamp of the first submission (ISO 8601, `Z` suffix) |
| `fetched_at` | string | UTC timestamp of the fetch run that produced the row |

Other files: `evals/golden.jsonl` (derived from this corpus by `evals/build_golden.py`; fields `id, query_type, query, expected_doc_ids, primary_category, held_out_sentence`) and `reports/metrics.json` (see README).

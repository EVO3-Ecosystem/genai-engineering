# Data dictionary: arXiv papers

Source file: `data/arxiv_papers.csv` (provenance, query and fetch time: `DATA_SOURCES.md`, `reports/metrics.json`).

| Column | Type | Description |
|---|---|---|
| `id` | string | Versioned arXiv identifier from the Atom `<id>` URL (e.g. `2611.17334v1`); unique. |
| `title` | string | Paper title, whitespace-normalised. |
| `authors` | string | Author names, comma-joined, in listed order. |
| `abstract` | string | Abstract text, whitespace-normalised. |
| `published` | datetime (UTC, ISO 8601) | First-version submission time (`atom:published`); the field the daily windows filter on. |
| `updated` | datetime (UTC, ISO 8601) | Time of the latest version (`atom:updated`). |
| `primary_category` | string | arXiv primary category (`arxiv:primary_category`); the classifier target. |
| `categories` | string | All listed categories, semicolon-joined. |
| `fetched_at` | datetime (UTC) | Time the fetch started; identical for all rows in one run. |

# Data Sources

Every record is fetched live from the public arXiv API. No synthetic, placeholder or fallback data is used; the fetcher exits non-zero instead of padding.

## Source

| Field | Value |
|-------|-------|
| Provider | arXiv (Cornell University) |
| Endpoint | `https://export.arxiv.org/api/query` (Atom XML) |
| Query | `search_query=(cat:cs.LG OR cat:cs.AI OR cat:cs.CL) AND submittedDate:[YYYYMMDD0000 TO YYYYMMDD2359]`, one request per UTC day for 28 days ending at the newest day the API serves, equal quota of 20 per day (`max_results=20`, `sortBy=submittedDate` descending within the day) |
| Fetcher | `src/fetch_arxiv.py` (descriptive User-Agent, 3 s between requests, retries with backoff) |
| Last fetch (UTC) | 2026-11-14T17:21:43Z (see `reports/metrics.json` -> `fetched_at_utc`) |
| Records | 560 unique papers (28 days x 20) (see `reports/metrics.json` -> `n_records`) |
| Submission dates | 2026-10-16 to 2026-11-12 |

## Fields (`data/arxiv_papers.csv`)

`id` (versioned arXiv id), `title`, `authors` (comma-joined), `abstract`, `published`, `updated` (ISO UTC), `primary_category` (true arXiv primary category from `arxiv:primary_category`), `categories` (semicolon-joined, all listed categories), `fetched_at`.

## Licence and terms

Metadata is provided by arXiv under its API Terms of Use (https://info.arxiv.org/help/api/tou.html); arXiv metadata is released CC0. Abstracts remain the work of their authors and each paper carries its own licence. This repository stores metadata only, with attribution to arXiv: "Thank you to arXiv for use of its open access interoperability."

## Refresh

`python src/fetch_arxiv.py && python src/analyze.py` re-fetches the newest papers and regenerates figures, `reports/metrics.json` and the README summary. Each refresh replaces the snapshot with the then-latest 28 days. The daily quota gives equal weight to each day regardless of volume (about 240 matching papers/day), so the sample is day-balanced, not a random sample; arXiv's index may lag the calendar date, so the window ends at the newest day served.

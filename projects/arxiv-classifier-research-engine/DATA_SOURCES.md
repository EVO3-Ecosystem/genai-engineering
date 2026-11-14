# Data Sources

Every record is fetched live from the public arXiv API. No synthetic, placeholder or fallback data is used; the fetcher exits non-zero instead of padding.

## Source

| Field | Value |
|-------|-------|
| Provider | arXiv (Cornell University) |
| Endpoint | `https://export.arxiv.org/api/query` (Atom XML) |
| Query | `search_query=cat:cs.LG OR cat:cs.AI OR cat:cs.CL`, `sortBy=submittedDate`, `sortOrder=descending`, 100 per page, paginated with `start` |
| Fetcher | `src/fetch_arxiv.py` (descriptive User-Agent, 3 s between pages, retries with backoff) |
| Last fetch (UTC) | 2026-11-14T17:10:36Z (see `reports/metrics.json` -> `fetched_at_utc`) |
| Records | 480 unique papers (see `reports/metrics.json` -> `n_records`) |
| Submission dates | 2026-11-11 to 2026-11-12 |

## Fields (`data/arxiv_papers.csv`)

`id` (versioned arXiv id), `title`, `authors` (comma-joined), `abstract`, `published`, `updated` (ISO UTC), `primary_category` (true arXiv primary category from `arxiv:primary_category`), `categories` (semicolon-joined, all listed categories), `fetched_at`.

## Licence and terms

Metadata is provided by arXiv under its API Terms of Use (https://info.arxiv.org/help/api/tou.html); arXiv metadata is released CC0. Abstracts remain the work of their authors and each paper carries its own licence. This repository stores metadata only, with attribution to arXiv: "Thank you to arXiv for use of its open access interoperability."

## Refresh

`python src/fetch_arxiv.py && python src/analyze.py` re-fetches the newest papers and regenerates figures, `reports/metrics.json` and the README summary. Each refresh replaces the snapshot with the then-newest papers.

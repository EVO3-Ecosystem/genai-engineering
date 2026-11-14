# Data Sources

Rule: no synthetic, placeholder or hand-typed data. Every dataset comes from a live public API and is re-fetched by the refresh workflow.

| Dataset | Source / endpoint | Fetch date | Records | Status |
|---------|-------------------|------------|---------|--------|
| `data/scotus_cases.csv` | Oyez API `https://api.oyez.org/cases` (term 2022) via `src/fetch_cases.py` | 2026-05-21 (from `case_metadata.json`) | 59 cases, 9 justices | Verified: fetch code reads the API only, no fallback records. Not re-fetchable from the build sandbox (api.oyez.org blocked). |
| `data/case_metadata.json` | Written by the same fetch | 2026-05-21 | 1 | Verified |
| `data/courtlistener_opinions.csv` | CourtListener REST v4 via official SDK `courtlistener-api-client` 1.3.0 (`clusters`, `dockets`, `opinions`; `docket__court=scotus`) via `src/fetch_courtlistener.py` | n/a | n/a | Pending first CI refresh (needs `COURTLISTENER_API_TOKEN` secret). File does not exist yet. |
| `reports/metrics.json` | Computed by `src/compute_metrics.py` from the data above | see `oyez.fetched_at` | n/a | Oyez section real; CourtListener section marked pending |

## CourtListener pipeline

- Env var: `COURTLISTENER_API_TOKEN` (required; the script exits 1 with a clear message if unset).
- Scope: SCOTUS opinion clusters filed since Jan 1 of three years ago, newest first, default 300 clusters (`--max-results`), one row per opinion.
- Kept per row: cluster id (dedupe key), docket number, case name, date filed, citations, judges, SCDB vote fields when present, opinion id/type/author, text length, first 1000 chars of text, and `absolute_url` as provenance.
- Rate limits: HTTP 429 is retried with exponential backoff (honours `Retry-After`); `client.api_usage.get()` exposes live throttle usage.
- Test fixture `tests/fixtures/cl_sample.json` is a schema fixture, not data: it mirrors the documented v4 field shapes for parser tests and is never written to `data/`.
- Dry run: `python src/fetch_courtlistener.py --dry-run`.

## Refresh Strategy

- `python src/fetch_cases.py` (Oyez, no key) and `python src/fetch_courtlistener.py` (CourtListener, token), then `python src/compute_metrics.py`.
- The removed `data/_unverified/` folder held 15 hand-typed landmark cases labeled synthetic in their own fetch script; it was deleted, not used.

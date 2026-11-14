# Data Sources

## Primary Data Sources

| Source | Type | Description | URL |
|--------|------|-------------|-----|
| Oyez API | Legal Research API | Supreme Court case data with justice voting records | https://api.oyez.org/ |

## Data Provenance

- 59 decided SCOTUS cases from the 2022 term fetched live from Oyez API on 2026-05-21
- Each case includes: case name, docket number, question presented, timeline (granted/argued/decided), decision data (majority/minority votes, winning party, decision type), and individual justice votes with opinion types
- Justices observed: John G. Roberts Jr., Clarence Thomas, Samuel A. Alito Jr., Sonia Sotomayor, Elena Kagan, Neil Gorsuch, Brett M. Kavanaugh, Amy Coney Barrett, Ketanji Brown Jackson
- Term: October 2022 – June 2023

## Data Files

| File | Description | Size |
|------|-------------|------|
| scotus_cases.csv | 59 cases with 30+ columns including justice votes | ~45 KB |
| case_metadata.json | Fetch metadata with justice list and date range | ~2 KB |

## Refresh Strategy

- Re-run `python src/fetch_cases.py` to fetch updated cases
- Oyez updates as new terms conclude (typically July each year)
- No API key required for basic access
- Rate limit: ~0.3s between requests (courteous scraping)

## Merged from the former `scotus-opinions` project

That project cited CourtListener, the Supreme Court Database (SCDB) and Justia as sources, but its
`scotus_cases.json` contained 15 hand-typed landmark cases that its own fetch script labels
"original synthetic data". It is quarantined under `data/_unverified/` (see the README there) and is
not part of the verified datasets below. CourtListener requires an API token; SCDB and Justia were
never actually fetched.

| Dataset | Source / endpoint | Fetch date | Records | Status |
|---------|-------------------|------------|---------|--------|
| `scotus_cases.csv` | Oyez API `/cases/{term}/{docket}` | 2026-05-21 | 59 | Verified |
| `case_metadata.json` | Derived from the fetch above | 2026-05-21 | 1 | Verified |
| `_unverified/scotus_landmark_cases/scotus_cases.json` | Hand-typed (labeled synthetic in source) | Unknown | 15 | Unverified |

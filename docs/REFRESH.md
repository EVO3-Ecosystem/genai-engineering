# Data refresh

Every dataset in `projects/` comes from a live public API and is re-fetched weekly by one
workflow, `.github/workflows/data-refresh.yml`. There is no fallback or fabricated data: a
fetcher that cannot reach its API exits non-zero and leaves the existing files untouched.

## How it works

1. **Trigger**: Sundays 06:23 UTC, or manually (Actions > Data refresh > Run workflow; the optional
   `only` input restricts the run to fetchers whose path contains that text).
2. **Discovery**: `scripts/run_refresh.py` globs `projects/*/src/fetch_*.py`. New fetchers are
   picked up with no workflow edit. Each runs with the project directory as cwd.
3. **Isolation**: one failing fetcher never stops the others. A project's `generate_figures.py`
   runs only if all of its fetchers succeeded (figures are never rebuilt from stale data).
4. **Reporting**: `reports/refresh_summary.json` (also uploaded as an artifact) and the job
   summary list every step with its exit code and duration. The script exits 1 if any step fails.
5. **Contract tests**: `python -m pytest -q projects` checks the refreshed data.
6. **Pull request**: `peter-evans/create-pull-request@v6` opens/updates branch `bot/data-refresh`,
   staging only `projects/*/data/**`, `projects/*/figures/**`, `projects/*/reports/**`. The workflow
   never pushes to the default branch. The job finishes red if fetchers or tests failed, even when a
   PR was opened for the fetchers that did succeed; review that diff carefully.

Fetcher contract: accepts `--dry-run` and `--max-results N`, reads keys from environment
variables, writes `data/` files plus `reports/metrics.json` containing `n_records`,
`endpoint` (or `source`) and `fetched_at_utc`, and exits non-zero on any failure.
`scripts/rate.py --phase 1` enforces this (the `P1b.*` checks).

## Secrets to add

Repository **Settings > Secrets and variables > Actions > New repository secret**:

| Secret | Required | Used by | Get it from |
|---|---|---|---|
| `CONGRESS_API_KEY` | yes | nlp-legal-document-analysis | https://api.congress.gov/sign-up/ |
| `COURTLISTENER_API_TOKEN` | yes | nlp-supreme-court-opinion-analysis | CourtListener account > Profile > API |
| `NCBI_API_KEY` | optional | pubmed-research-engine (raises the E-utilities rate limit) | NCBI account settings |
| `CENSUS_API_KEY` | recommended | mlops-model-registry (ACS5) | https://api.census.gov/data/key_signup.html |

Also enable **Settings > Actions > General > Workflow permissions > Allow GitHub Actions to
create and approve pull requests**, or the PR step will fail.

Until `COURTLISTENER_API_TOKEN` exists, the SCOTUS fetcher fails loudly; its
`reports/metrics.json` may carry `"pending_ci_refresh"` and `"pending"` values, which the rating
script accepts only for that project and only with that note.

## Run locally

```bash
pip install -r requirements.txt
for r in projects/*/requirements.txt; do pip install -r "$r"; done

export CONGRESS_API_KEY=...  COURTLISTENER_API_TOKEN=...   # NCBI_API_KEY / CENSUS_API_KEY optional

python scripts/run_refresh.py --dry-run --max-results 5   # smoke test, writes nothing to data/
python scripts/run_refresh.py                             # full refresh + figures
python scripts/run_refresh.py --only pubmed               # a single fetcher
python -m pytest -q projects                              # data-contract tests
python scripts/rate.py --phase 1                          # repository gate
```

Shared HTTP helper for fetchers: `src/http_util.py` (`get`/`get_json`: User-Agent, retry with
backoff on 429/5xx, raises after the last attempt).

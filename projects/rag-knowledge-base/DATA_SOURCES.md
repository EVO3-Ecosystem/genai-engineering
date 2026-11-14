# Data Sources

| Item | Value |
|---|---|
| Source | arXiv API (Atom XML), https://export.arxiv.org/api/query |
| Fetcher | `src/fetch_arxiv.py` (descriptive User-Agent, 3 s between requests, retries honouring `Retry-After`) |
| Output | `data/corpus.csv` with columns `id,title,abstract,categories,published,fetched_at` |
| Licence / terms | arXiv metadata and abstracts are served under the arXiv API terms of use; each paper keeps its own licence |
| Models | `sentence-transformers/all-MiniLM-L6-v2`, `cross-encoder/ms-marco-MiniLM-L6-v2` (Apache-2.0, Hugging Face Hub) |

## Computed provenance

<!-- METRICS:START -->
Run `make all` to fill this block.
<!-- METRICS:END -->

## Known biases

- Per one-day window the API returns the newest papers first, so each day is sampled from its latest submissions.
- Only cs.CL, cs.IR, cs.LG and cs.AI (including cross-listed papers); weekends contribute fewer papers.
- Preprints are not peer reviewed.

## Refresh

`python scripts/run_refresh.py --only rag-knowledge-base` at the repository root (also run weekly by the data-refresh workflow) re-fetches the corpus, then `generate_figures.py` rebuilds the index, golden set, metrics and figures when the corpus changed. The fetcher exits 1 rather than write a short corpus.

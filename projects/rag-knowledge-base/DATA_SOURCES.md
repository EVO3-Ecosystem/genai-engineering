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
- **Corpus**: 2746 unique arXiv papers submitted 2026-09-20 to 2026-11-12, fetched 2026-11-14T17:19:31Z from `https://export.arxiv.org/api/query`
- **Query**: `(cat:cs.CL OR cat:cs.IR OR cat:cs.LG OR cat:cs.AI) AND submittedDate window, one-day windows, newest first`
- **Abstract length**: mean 197.3 words, median 196
- **Top primary categories**: cs.LG (878), cs.AI (504), cs.CL (432), cs.CV (209), cs.RO (101)
- **Embedding model**: `sentence-transformers/all-MiniLM-L6-v2` @ `1110a243fdf4` (dim 384, faiss.IndexFlatIP over L2-normalised vectors (cosine))
- **Reranker**: `cross-encoder/ms-marco-MiniLM-L6-v2` @ `233902d25c44` (top-20 candidates)
- **Headline**: Self-retrieval recall@5 0.817 dense -> 0.837 reranked on 600 queries over 2746 arXiv papers

Benchmark: self-retrieval benchmark: query = title (or held-out abstract sentence), relevant = its own paper; category-consistency@k is a secondary proxy. Evaluated 2026-11-14T20:43:23Z on CPU (torch 2.15.0+cu132, 4 threads).

| Query set | Mode | recall@1 | recall@5 | recall@10 | MRR | cat-consistency@5 | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|
| title (300) | dense | 0.987 | 0.997 | 1.000 | 0.991 | 0.402 | 5.3 | 7.6 |
| title (300) | dense+rerank | 1.000 | 1.000 | 1.000 | 1.000 | 0.391 | 634.8 | 768.1 |
| sentence (300) | dense | 0.483 | 0.637 | 0.680 | 0.542 | 0.339 | 6.6 | 9.4 |
| sentence (300) | dense+rerank | 0.570 | 0.673 | 0.707 | 0.618 | 0.344 | 679.2 | 806.1 |
| all (600) | dense | 0.735 | 0.817 | 0.840 | 0.767 | 0.370 | 6.0 | 8.6 |
| all (600) | dense+rerank | 0.785 | 0.837 | 0.853 | 0.809 | 0.367 | 659.2 | 789.6 |
<!-- METRICS:END -->

## Known biases

- Per one-day window the API returns the newest papers first, so each day is sampled from its latest submissions.
- Only cs.CL, cs.IR, cs.LG and cs.AI (including cross-listed papers); weekends contribute fewer papers.
- Preprints are not peer reviewed.

## Refresh

`python scripts/run_refresh.py --only rag-knowledge-base` at the repository root (also run weekly by the data-refresh workflow) re-fetches the corpus, then `generate_figures.py` rebuilds the index, golden set, metrics and figures when the corpus changed. The fetcher exits 1 rather than write a short corpus.

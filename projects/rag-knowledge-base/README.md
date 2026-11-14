# RAG Knowledge Base

Retrieval-augmented search over recent arXiv abstracts: dense retrieval (MiniLM embeddings + FAISS) followed by cross-encoder reranking and a cited extractive answer. Every record comes from the live arXiv API; nothing is hand-typed or padded.

## Results (computed, not typed)

The block below is rewritten by `python src/update_readme.py` from `reports/metrics.json` and `data/corpus.csv`.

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

The benchmark is a **self-retrieval benchmark**: the query is derived from a paper (its title, or its last abstract sentence which is removed from the indexed text), and the relevant document is that same paper. It measures whether retrieval can recover a paper from its own words. It is a proxy, not a human-judged relevance set, and title queries are easy because the title is part of the indexed text. Category-consistency@k is the share of top-k neighbours (excluding the query paper) sharing its primary arXiv category.

## Figures

![Abstract length distribution](figures/abstract_length_distribution.png)

![Category distribution](figures/category_distribution.png)

![Papers per submission day](figures/papers_per_day.png)

![Retrieval metrics](figures/eval_retrieval.png)

![Latency](figures/latency.png)

## Architecture

```
arXiv API (one-day submittedDate windows) -> data/corpus.csv
  -> title+abstract embeddings (all-MiniLM-L6-v2, pinned revision) -> FAISS IndexFlatIP (cosine)
  -> top-20 candidates -> cross-encoder rerank (ms-marco-MiniLM-L6-v2, pinned revision)
  -> cited extractive answer
```

## Quick start

```bash
pip install -r requirements.txt     # CPU torch: pip install torch --index-url https://download.pytorch.org/whl/cpu
make data                            # live arXiv fetch -> data/corpus.csv (about 3 min, exits 1 if too few papers)
make eval                            # build artifacts/ index, derive evals/golden.jsonl, run evals -> reports/metrics.json
make figures                         # figures + README/DATA_SOURCES metric blocks
python src/rag_pipeline.py --query "retrieval augmented generation" --k 5
streamlit run dashboard.py
```

`HF_TOKEN` is optional (public models). The index and embeddings live in the gitignored `artifacts/` directory and are rebuilt by `make index`.

## Layout

| Path | Purpose |
|---|---|
| `src/fetch_arxiv.py` | Live arXiv fetch (User-Agent, 3 s spacing, Retry-After backoff) |
| `src/build_index.py` | Embed + FAISS index into `artifacts/` |
| `src/retriever.py`, `src/generator.py`, `src/rag_pipeline.py` | Retrieve, rerank, cite |
| `src/update_readme.py` | Fills the metric blocks from `reports/metrics.json` |
| `evals/build_golden.py`, `evals/golden.jsonl`, `evals/run_evals.py` | Data-derived golden set and evaluation |
| `models/model_cards/` | Cards for the two Hugging Face models |
| `reports/metrics.json` | Single source of truth for every number above |
| `notebooks/` | Exploration notebooks |

## Limitations

- The corpus is a sample: the newest papers per one-day window, so within-day coverage skews to the end of each UTC day, and it covers a few weeks of four categories only.
- English abstracts only; extractive answers quote abstracts and do not reason over full text.
- Latency is measured on CPU on the machine that ran the evals and is not a production SLO.

## License

Code: MIT (see repository `LICENSE`). arXiv metadata is used under arXiv's API terms; models are Apache-2.0 (see model cards).

# Model card: sentence-transformers/all-MiniLM-L6-v2

| Field | Value |
|---|---|
| Hugging Face id | [`sentence-transformers/all-MiniLM-L6-v2`](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| Revision (commit SHA) | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` |
| Role in this project | First-stage dense retriever: embeds title+abstract and queries into 384-d normalised vectors (FAISS cosine search) |
| Licence (from the Hugging Face card) | apache-2.0 |
| Parameters / architecture | 22.7M, BERT (MiniLM, 6 layers) |
| Base model | nreimers/MiniLM-L6-H384-uncased |
| Trained on (per HF card) | 1B+ sentence pairs (S2ORC, StackExchange, MS MARCO, Natural Questions, and others) |
| Owner of this card | repository maintainers; regenerate with `python src/model_cards.py` |

## Intended use

Sentence and short-paragraph embeddings for semantic search and clustering of English text.

## Out of scope

Non-English text, very long documents (inputs are truncated at 256 word pieces by the model), and any use needing calibrated similarity scores.

## Evaluation in this project

Self-retrieval benchmark: self-retrieval benchmark: query = title (or held-out abstract sentence), relevant = its own paper; category-consistency@k is a secondary proxy.
Corpus: 2746 arXiv abstracts submitted 2026-09-20 to 2026-11-12 (fetched 2026-11-14T17:19:31Z); evaluated 2026-11-14T20:43:23Z on CPU.

| Query set | Mode | recall@1 | recall@5 | recall@10 | MRR | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|
| title (300) | dense | 0.987 | 0.997 | 1.000 | 0.991 | 5.3 | 7.6 |
| sentence (300) | dense | 0.483 | 0.637 | 0.680 | 0.542 | 6.6 | 9.4 |
| all (600) | dense | 0.735 | 0.817 | 0.840 | 0.767 | 6.0 | 8.6 |

Source of every number: `reports/metrics.json` (`eval.results`), produced by `evals/run_evals.py`.

## Limitations

- English only; inputs longer than the model's maximum sequence length are truncated, so long abstracts lose their tail.
- The benchmark is a proxy (query derived from the paper itself); it is not a measure of human-judged relevance.
- Latency is single-process CPU wall-clock on the evaluation machine.
- No subgroup or fairness analysis was run; the corpus covers only cs.CL, cs.IR, cs.LG and cs.AI preprints.

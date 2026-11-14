# Model card: cross-encoder/ms-marco-MiniLM-L6-v2

| Field | Value |
|---|---|
| Hugging Face id | [`cross-encoder/ms-marco-MiniLM-L6-v2`](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2) |
| Revision (commit SHA) | `233902d25c440f23af6f7d6e94d2946bac0bee0a` |
| Role in this project | Second-stage cross-encoder: rescoring the top-20 dense candidates for each query |
| Licence (from the Hugging Face card) | apache-2.0 |
| Parameters / architecture | 22.7M, BERT (MiniLM, 6 layers) |
| Base model | cross-encoder/ms-marco-MiniLM-L12-v2 (per HF metadata) |
| Trained on (per HF card) | MS MARCO passage ranking (sentence-transformers/msmarco) |
| Owner of this card | repository maintainers; regenerate with `python src/model_cards.py` |

## Intended use

Re-ranking short candidate passages for an English search query.

## Out of scope

Non-English text and use as a standalone retriever over a whole corpus (it scores query-document pairs only).

## Evaluation in this project

Self-retrieval benchmark: self-retrieval benchmark: query = title (or held-out abstract sentence), relevant = its own paper; category-consistency@k is a secondary proxy.
Corpus: 2746 arXiv abstracts submitted 2026-09-20 to 2026-11-12 (fetched 2026-11-14T17:19:31Z); evaluated 2026-11-14T20:43:23Z on CPU.

| Query set | Mode | recall@1 | recall@5 | recall@10 | MRR | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|
| title (300) | dense | 0.987 | 0.997 | 1.000 | 0.991 | 5.3 | 7.6 |
| title (300) | dense+rerank | 1.000 | 1.000 | 1.000 | 1.000 | 634.8 | 768.1 |
| sentence (300) | dense | 0.483 | 0.637 | 0.680 | 0.542 | 6.6 | 9.4 |
| sentence (300) | dense+rerank | 0.570 | 0.673 | 0.707 | 0.618 | 679.2 | 806.1 |
| all (600) | dense | 0.735 | 0.817 | 0.840 | 0.767 | 6.0 | 8.6 |
| all (600) | dense+rerank | 0.785 | 0.837 | 0.853 | 0.809 | 659.2 | 789.6 |

Source of every number: `reports/metrics.json` (`eval.results`), produced by `evals/run_evals.py`.

## Limitations

- Trained on web-search passages, so scientific abstracts are out of domain; see the dense vs dense+rerank rows above for the effect here.
- Cost: scoring 20 candidates dominates query latency on CPU.
- The benchmark is a proxy (query derived from the paper itself); it is not a measure of human-judged relevance.
- Latency is single-process CPU wall-clock on the evaluation machine.
- No subgroup or fairness analysis was run; the corpus covers only cs.CL, cs.IR, cs.LG and cs.AI preprints.

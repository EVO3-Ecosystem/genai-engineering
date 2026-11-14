"""Render models/model_cards/*.md from reports/metrics.json (metric values are never typed by hand).

Static facts (licence, base model, training data) come from the Hugging Face model cards
for the pinned revisions; every metric comes from this project's own eval run.
Usage: python src/model_cards.py
"""

from __future__ import annotations

import json
import sys

from config import METRICS, ROOT

CARD_DIR = ROOT / "models" / "model_cards"

TEMPLATE = """# Model card: {id}

| Field | Value |
|---|---|
| Hugging Face id | [`{id}`](https://huggingface.co/{id}) |
| Revision (commit SHA) | `{revision}` |
| Role in this project | {role} |
| Licence (from the Hugging Face card) | {licence} |
| Parameters / architecture | 22.7M, BERT (MiniLM, 6 layers) |
| Base model | {base} |
| Trained on (per HF card) | {trained} |
| Owner of this card | repository maintainers; regenerate with `python src/model_cards.py` |

## Intended use

{intended}

## Out of scope

{oos}

## Evaluation in this project

Self-retrieval benchmark: {benchmark}
Corpus: {n} arXiv abstracts submitted {dmin} to {dmax} (fetched {fetched}); evaluated {evaluated} on CPU.

{table}

Source of every number: `reports/metrics.json` (`eval.results`), produced by `evals/run_evals.py`.

## Limitations

{limits}
- The benchmark is a proxy (query derived from the paper itself); it is not a measure of human-judged relevance.
- Latency is single-process CPU wall-clock on the evaluation machine.
- No subgroup or fairness analysis was run; the corpus covers only cs.CL, cs.IR, cs.LG and cs.AI preprints.
"""


def table(res: dict, modes: tuple[str, ...]) -> str:
    rows = ["| Query set | Mode | recall@1 | recall@5 | recall@10 | MRR | p50 ms | p95 ms |", "|---|---|---|---|---|---|---|---|"]
    for qtype in ("title", "sentence", "all"):
        for mode in modes:
            r = res[qtype][mode]
            rows.append(f"| {qtype} ({r['n_queries']}) | {mode} | {r['recall@1']:.3f} | {r['recall@5']:.3f} | "
                        f"{r['recall@10']:.3f} | {r['mrr']:.3f} | {r['latency_ms_p50']:.1f} | {r['latency_ms_p95']:.1f} |")
    return "\n".join(rows)


def main() -> int:
    m = json.loads(METRICS.read_text(encoding="utf-8"))
    ev = m["eval"]
    common = {"n": m["n_records"], "dmin": m["date_min"], "dmax": m["date_max"], "fetched": m["fetched_at_utc"],
              "evaluated": ev["evaluated_at_utc"], "benchmark": ev["benchmark"] + "."}
    CARD_DIR.mkdir(parents=True, exist_ok=True)
    emb, rr = m["models"]["embedding"], m["models"]["reranker"]
    (CARD_DIR / "all-MiniLM-L6-v2.md").write_text(TEMPLATE.format(
        id=emb["id"], revision=emb["revision"], licence="apache-2.0",
        role="First-stage dense retriever: embeds title+abstract and queries into 384-d normalised vectors (FAISS cosine search)",
        base="nreimers/MiniLM-L6-H384-uncased",
        trained="1B+ sentence pairs (S2ORC, StackExchange, MS MARCO, Natural Questions, and others)",
        intended="Sentence and short-paragraph embeddings for semantic search and clustering of English text.",
        oos="Non-English text, very long documents (inputs are truncated at 256 word pieces by the model), "
            "and any use needing calibrated similarity scores.",
        limits="- English only; inputs longer than the model's maximum sequence length are truncated, so long abstracts lose their tail.",
        table=table(ev["results"], ("dense",)), **common), encoding="utf-8")
    (CARD_DIR / "ms-marco-MiniLM-L6-v2.md").write_text(TEMPLATE.format(
        id=rr["id"], revision=rr["revision"], licence="apache-2.0",
        role=f"Second-stage cross-encoder: rescoring the top-{rr['candidates']} dense candidates for each query",
        base="cross-encoder/ms-marco-MiniLM-L12-v2 (per HF metadata)",
        trained="MS MARCO passage ranking (sentence-transformers/msmarco)",
        intended="Re-ranking short candidate passages for an English search query.",
        oos="Non-English text and use as a standalone retriever over a whole corpus (it scores query-document pairs only).",
        limits="- Trained on web-search passages, so scientific abstracts are out of domain; see the dense vs dense+rerank rows above for the effect here.\n"
               "- Cost: scoring 20 candidates dominates query latency on CPU.",
        table=table(ev["results"], ("dense", "dense+rerank")), **common), encoding="utf-8")
    print(f"wrote model cards to {CARD_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

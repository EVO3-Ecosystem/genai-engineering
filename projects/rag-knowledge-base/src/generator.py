"""Extractive answer synthesis with citations (no LLM API involved)."""

from __future__ import annotations

import re
from collections import Counter

_STOP = {"this", "that", "with", "from", "they", "have", "been", "their", "than", "also", "using",
         "based", "such", "show", "used", "proposed", "paper", "model", "method", "results"}


def keyword_summarize(text: str, max_sentences: int = 3) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    if len(sentences) <= max_sentences:
        return " ".join(sentences)
    freqs = Counter(w for w in re.findall(r"\b[a-zA-Z]{4,}\b", text.lower()) if w not in _STOP)
    scored = sorted(
        ((sum(freqs.get(w, 0) for w in re.findall(r"\b[a-zA-Z]{4,}\b", s.lower())), i) for i, s in enumerate(sentences)),
        reverse=True,
    )[:max_sentences]
    return " ".join(sentences[i] for i in sorted(i for _, i in scored))


def generate_answer(query: str, docs: list[dict]) -> str:
    if not docs:
        return "No relevant documents found."
    body = "\n\n".join(f"[{i}] {keyword_summarize(d['abstract'], 2)}" for i, d in enumerate(docs, 1))
    refs = "\n".join(f"[{i}] {d['title']} - {d['url']}" for i, d in enumerate(docs, 1))
    return f"Top passages for: {query}\n\n{body}\n\nSources:\n{refs}"

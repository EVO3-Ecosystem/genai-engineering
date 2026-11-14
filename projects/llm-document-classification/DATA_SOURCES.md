# Data Sources

All documents are fetched live by `src/fetch_documents.py` (User-Agent `genai-engineering-research/1.0 (portfolio data pipeline)`,
at most about 1 request/s per host, 3 s for arXiv, Retry-After honoured on 429).

| Source | Endpoint | Label rule | Documents |
|---|---|---|---|
| arXiv | https://export.arxiv.org/api/query | arxiv:primary_category of the entry | 400 |
| PubMed | https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi, https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi | MeSH major-topic subtree whose query returned the PMID; PMIDs matching >1 group are dropped | 400 |
| Wikipedia | https://en.wikipedia.org/w/api.php | direct member of a fixed Wikipedia category (lead-section extract) | 400 |

- Fetched at (UTC): 2026-11-14T19:48:54Z; total 1200 documents; file sha256 `5638f20bc32d05a19aefc5de52667ae73bdd417e8581bcbbac78c35bb272a9de`
- Queries:
  - cat:cs.CL (kept only when arxiv:primary_category == cs.CL)
  - cat:cs.CV (kept only when arxiv:primary_category == cs.CV)
  - cat:cs.LG (kept only when arxiv:primary_category == cs.LG)
  - cat:cs.RO (kept only when arxiv:primary_category == cs.RO)
  - cat:cs.CR (kept only when arxiv:primary_category == cs.CR)
  - "Neoplasms"[MeSH Major Topic] AND hasabstract AND english, pdat 2023/01/01-2025/12/31
  - "Cardiovascular Diseases"[MeSH Major Topic] AND hasabstract AND english, pdat 2023/01/01-2025/12/31
  - "Diabetes Mellitus"[MeSH Major Topic] AND hasabstract AND english, pdat 2023/01/01-2025/12/31
  - "Mental Disorders"[MeSH Major Topic] AND hasabstract AND english, pdat 2023/01/01-2025/12/31
  - "Respiratory Tract Diseases"[MeSH Major Topic] AND hasabstract AND english, pdat 2023/01/01-2025/12/31
  - list=categorymembers Category:Programming languages
  - list=categorymembers Category:Chemical elements
  - list=categorymembers Category:Mountains of Switzerland
  - list=categorymembers Category:Operas
  - list=categorymembers Category:Mammals of Europe

## Files

| File | Description |
|---|---|
| data/processed/cleaned_documents.parquet | corpus: doc_id, source, label, title, text, fetched_at, url |
| data/sample/demo_100.csv | at most 100-row stratified sample of the corpus |
| data/dataset_manifest.json | counts, queries, label rules, hash |
| reports/metrics.json | metrics, endpoints, query, fetched_at_utc |

## Refresh

`python src/run_pipeline.py` re-fetches everything; it fails with exit 1 rather than padding if fewer than 900 documents are returned.

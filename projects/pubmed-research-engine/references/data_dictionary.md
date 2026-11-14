# Data dictionary: PubMed abstracts

Source file: `data/pubmed_abstracts.csv` (provenance, query and fetch time: `DATA_SOURCES.md`, `reports/metrics.json`).

| Column | Type | Description |
|---|---|---|
| `pmid` | string | PubMed identifier; unique. |
| `title` | string | Article title (inline markup flattened). |
| `abstract` | string | Abstract; structured sections are joined as `LABEL: text`. Records without abstracts are excluded. |
| `journal` | string | Journal title as given in the citation. |
| `year` | string | Publication year (ArticleDate, else journal-issue PubDate). |
| `month` | string | Two-digit publication month; empty when unknown. |
| `pub_date` | string | ISO-style `YYYY[-MM[-DD]]` publication date. |
| `authors` | string | First five authors as `Forename Lastname`, `; `-joined. |
| `mesh_terms` | string | First ten MeSH descriptor names, `; `-joined; empty (null) for records not yet MeSH-indexed. |
| `author_count` | integer | Number of authors listed in the record (not truncated to five). |
| `mesh_count` | integer | Number of MeSH descriptors in the record (not truncated to ten). |
| `doi` | string | DOI from the article-id list; may be empty. |
| `fetched_at` | datetime (UTC) | Time the fetch started. |

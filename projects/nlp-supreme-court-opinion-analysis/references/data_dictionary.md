# Data dictionary: Oyez SCOTUS cases (term 2022)

Source file: `data/scotus_cases.csv` (provenance, query and fetch time: `DATA_SOURCES.md`, `reports/metrics.json`).

| Column | Type | Description |
|---|---|---|
| `term` | integer | Supreme Court term. |
| `id` | integer | Oyez case id. |
| `name` | string | Case name. |
| `docket_number` | string | Docket number. |
| `date_granted` | datetime | Certiorari granted timestamp (Oyez timeline); may be empty. |
| `date_argued` | datetime | Oral-argument timestamp; empty for cases decided without argument. |
| `date_decided` | datetime | Decision timestamp. |
| `majority_votes` | integer | Justices in the majority (0 when Oyez records no majority). |
| `minority_votes` | integer | Justices in the minority. |
| `winning_party` | string | Winning party as recorded by Oyez. |
| `decision_type` | string | `majority opinion`, `plurality opinion`, `per curiam`, ... |
| `vote_<Justice>` | string | One column per justice (name with `_`): how that justice voted (`majority`, `minority`); null if not participating. |
| `opinion_<Justice>` | string | One column per justice: opinion type authored (`majority`, `dissent`, `concurrence`, `none`, ...). |

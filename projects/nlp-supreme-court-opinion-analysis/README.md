# SCOTUS Case Outcome & Justice Voting Analysis

**Context:** Supreme Court case-level outcome prediction and justice voting alignment analysis using the Oyez API  (justice voting behavior rather than opinion text).

**Dataset:**
- [Oyez API](https://api.oyez.org/) — Supreme Court case data from IIT Chicago-Kent College of Law
- **Coverage:** 59 decided cases from the 2022 term with complete justice voting records
- **Fields:** Case name, docket number, question presented, decision date, majority/minority vote counts, winning party, individual justice votes and opinion types

**Objective:** Analyze justice voting patterns, case outcome predictability, decision timelines, and doctrinal alignment — a behavioral-analytics view of the Court.

**Techniques:**
- Oyez API case metadata extraction
- Justice voting alignment matrix (co-occurrence analysis)
- Vote margin distribution analysis
- Case timeline analysis (argument to decision duration)
- Opinion type classification (majority, dissent, concurrence)
- Case topic extraction from "questions presented"

**Business Impact:**
- **Legal strategy:** Predict case outcomes based on justice composition and historical voting alignment
- **Policy anticipation:** Identify ideological fault lines and likely swing votes
- **Academic research:** Quantitative empirical legal studies methodology
- **Media analysis:** Data-driven Supreme Court coverage with objective voting metrics

---

## Key Figures

All numbers below are computed from `data/scotus_cases.csv` by `src/compute_metrics.py` (see `reports/metrics.json`, Oyez fetch of 2026-05-21).

![Vote Margin Distribution](figures/vote_margin_distribution.png)
*22 of 59 cases were decided 9-0 and 9 were 5-4; 3 have no recorded majority/minority count (0-0).*

![Justice Alignment Matrix](figures/justice_alignment_matrix.png)
*Pairwise agreement ranges from 94.6% (Kagan-Sotomayor, highest) to 51.8% (Kagan-Alito, lowest).*

![Opinion Type Distribution](figures/opinion_type_distribution.png)
*Of 503 justice-case observations: 361 (71.8%) wrote no separate opinion, 56 majority, 38 dissent, 35 concurrence, 11 special concurrence, 2 coauthored dissent.*

![Case Timeline](figures/case_timeline.png)
*Median 113 days from oral argument to decision (57 cases with an argument date).*

![Majority Vote Distribution](figures/majority_vote_distribution.png)
*Distribution of majority vote counts (9-0: 22, 6-3: 11, 5-4: 9, 7-2: 7, 8-1: 5).*

![Case Topic Keywords](figures/case_topic_keywords.png)
*Most frequent keywords in the "question presented" text.*

---

## Data pipelines

| Pipeline | Script | Status |
|----------|--------|--------|
| Oyez (2022 term, justice votes) | `src/fetch_cases.py` | Real data committed (fetched 2026-05-21). api.oyez.org was not reachable from the build sandbox, so it is not re-fetched here. |
| CourtListener (SCOTUS opinion text, official `courtlistener-api-client` SDK) | `src/fetch_courtlistener.py` | Pending first CI refresh. Needs the `COURTLISTENER_API_TOKEN` secret. No data is committed until then. |

No synthetic or placeholder data is used anywhere in this project; fetchers fail loudly instead of padding.

**Files:**
- `src/fetch_cases.py` - Oyez fetch
- `src/fetch_courtlistener.py` - CourtListener fetch (SDK)
- `src/compute_metrics.py` - writes `reports/metrics.json`
- `src/generate_figures.py` - figure generation
- `data/scotus_cases.csv`, `data/case_metadata.json` - Oyez data
- `tests/` - pytest suite (`pytest tests`)
- `requirements.txt`

**About the Author:** Sierra Napier, MPA/MPH — AI Architect & Data Science Leader.

# Congressional Document NLP Analysis

**Context:** Legislative text analysis using Congress.gov — the official portal for U.S. federal legislative information, containing all bills, resolutions, and amendments from 1799 to present.

**Dataset:**
- [Congress.gov API v3](https://api.congress.gov/) — official legislative data API
- **Coverage:** 500 unique bills and resolutions from the 119th Congress (2025–2027), the most recently updated as of 2026-11-14 (see `reports/metrics.json`)
- **Fields:** Bill number, type, origin chamber, title, latest action date, latest action text, update date

**Objective:** Analyze legislative document patterns — bill title structures, keyword frequency, action timelines, and chamber behavior — to understand how Congress communicates policy intent through formal text.

**Techniques:**
- Congressional API data extraction
- Legislative text tokenization and keyword extraction
- Temporal activity pattern analysis
- Title length and rhetorical structure analysis
- Action type classification

**Business Impact:**
- Policy monitoring and regulatory anticipation
- Legislative trend tracking for industry verticals
- Government relations strategy — identifying bill volume by topic
- Compliance planning — early signal detection for regulatory change

---

## 📊 Key Figures

![Bill Type Distribution](figures/bill_type_distribution.png)
*House bills (HR) are 332 of 500 records (66.4%), followed by Senate bills (S, 110) and simple resolutions (HRES 39, SRES 15).*

![Chamber Distribution](figures/chamber_distribution.png)
*374 House-originated (74.8%) and 126 Senate-originated bills.*

![Activity Timeline](figures/activity_timeline.png)
*Latest-action dates span 2025-01-03 to 2026-11-13 (23 months), reflecting recent updates to bills across the 119th Congress.*

![Title Length Distribution](figures/title_length_distribution.png)
*Median title length is 40 characters (mean 62), with a long tail of verbose "To amend ..." style titles.*

![Title Keywords](figures/title_keywords.png)
*"American" (27) and "purposes" (26) lead the title keywords, followed by "amend" (24) and "veterans" (23).*

![Action Types](figures/action_types.png)
*"Referred" is the most common latest action (294 of 500, 58.8%), the committee bottleneck; only 5 are "Passed" and 4 "Reported".*

---

**Files:**
- `notebooks/` — Analysis notebooks
- `src/fetch_bills.py` — Live data fetch from Congress.gov API
- `src/generate_figures.py` — Figure generation script
- `data/congress_bills.csv` — 500 real legislative records (unique by congress/type/number)
- `reports/metrics.json` — record count, endpoint, query, fetch time (source of the numbers above)
- `DATA_SOURCES.md` — provenance, including which retrieval route was used
- `figures/` — Generated visualizations

**Status:** ✅ Complete

---

**About the Author:** Sierra Napier, MPA/MPH — AI Architect & Data Science Leader.

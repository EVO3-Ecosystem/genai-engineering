# Clinical Trial Landscape NLP

**Context:** Biomedical and pharmaceutical research trend analysis using ClinicalTrials.gov — the world's largest clinical trial registry maintained by the U.S. National Library of Medicine.

**Dataset:**
- [ClinicalTrials.gov API v2](https://clinicaltrials.gov/api/v2/studies) — free government API, no key required
- **Coverage:** 500 recruiting cancer trials (fetched live 2026-11-14 UTC, most recently updated first); see `reports/metrics.json`
- **Fields:** NCT ID, title, condition, phase, sponsor, enrollment, locations and countries, intervention type, study type, dates

**Objective:** Analyze the clinical trial landscape to identify research trends, sponsor behavior, enrollment patterns, and geographic distribution of oncology drug development.

**Techniques:**
- Clinical trial metadata extraction via REST API
- Phase and enrollment distribution analysis
- Sponsor classification (industry vs academic vs government)
- Condition frequency mining
- Geographic multi-site trend analysis

**Business Impact:**
- Pharma competitive intelligence — which sponsors dominate which cancer types
- Trial feasibility assessment — enrollment targets vs historical completion rates
- Site selection strategy — single-center vs multi-center trial patterns
- Portfolio gap analysis — which cancer indications are over/under-studied

---

## 📊 Key Figures

![Phase Distribution](figures/phase_distribution.png)
*Phase 2 is the largest labeled phase with 112 trials (22.4%; 135 trials, 27%, have no phase, mostly observational studies) — the valley of death where most drugs fail, making this the critical filter for portfolio managers assessing probability of technical success.*

![Sponsor Distribution](figures/sponsor_distribution.png)
*Industry sponsors account for 37.2% of recruiting cancer trials; academic and other non-industry sponsors ("OTHER", 43.6%, plus NIH, 15.0%) make up the rest.*

![Enrollment Analysis](figures/enrollment_analysis.png)
*Median enrollment target is 120 patients, but the mean is 432 due to a long tail of large trials, the largest planning 27,000 participants.*

![Condition Frequency](figures/condition_frequency.png)
*Breast Cancer is the most common first-listed condition with 16 trials in this sample.*

![Study & Intervention](figures/study_intervention.png)
*86.8% interventional vs 13.2% observational. Drug is the most common intervention type (212 trials list DRUG alone).*

![Geographic Spread](figures/geographic_spread.png)
*39.6% of trials are single-site, but the multi-site tail extends to 1,151 locations — reflecting the bifurcation between academic single-center studies and global commercial registration trials.*

---

**Files:**
- `notebooks/` — Analysis notebooks
- `src/fetch_trials.py` — Live data fetch from ClinicalTrials.gov API
- `src/generate_figures.py` — Figure generation script
- `data/clinical_trials.csv` — 500 real trial records
- `reports/metrics.json` — fetch date, query, record count (source of the numbers above)
- `figures/` — Generated visualizations

**Status:** ✅ Complete

---

**About the Author:** Sierra Napier, MPA/MPH — AI Architect & Data Science Leader.

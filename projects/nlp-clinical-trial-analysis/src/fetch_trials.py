"""Fetch live clinical trial records from the ClinicalTrials.gov API v2.

Every record comes from the live API: if it cannot deliver enough valid records
the script exits with status 1 and leaves existing data files untouched.

Usage:
    python src/fetch_trials.py                  # ~500 trials, write CSV + reports
    python src/fetch_trials.py --dry-run        # fetch and report, write nothing
    python src/fetch_trials.py --max-results 200
"""

import argparse
import csv
import json
import math
import os
import re
import sys
import time
from datetime import datetime, timezone

import requests

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENDPOINT = "https://clinicaltrials.gov/api/v2/studies"
CONDITION = "cancer"
STATUS_FILTER = "RECRUITING"
SORT = "LastUpdatePostDate:desc"
PAGE_SIZE = 100
MIN_RESULTS = 400  # matches the data-contract test threshold
NCT_RE = re.compile(r"^NCT\d{8}$")

FIELDS = [
    "NCTId", "BriefTitle", "OverallStatus", "Phase", "Condition", "InterventionType",
    "EnrollmentCount", "EnrollmentType", "LeadSponsorName", "LeadSponsorClass",
    "StartDate", "CompletionDate", "StudyType", "LocationCountry",
]

COLUMNS = [
    "nct_id", "title", "condition", "phase", "overall_status", "enrollment_count",
    "lead_sponsor", "sponsor_class", "start_date", "completion_date", "study_type",
    "intervention_type", "locations", "countries", "enrollment_type", "fetched_at",
]
# Columns that must be populated for a record to be kept (phase and
# intervention_type are legitimately absent for many observational studies).
REQUIRED = [
    "nct_id", "title", "condition", "overall_status", "enrollment_count",
    "lead_sponsor", "sponsor_class", "start_date", "completion_date", "study_type",
]


def _unique(items):
    return list(dict.fromkeys(i for i in items if i))


def parse_study(study, fetched_at):
    """Flatten one API v2 study object into a CSV row dict."""
    p = study.get("protocolSection", {})
    ident = p.get("identificationModule", {})
    status = p.get("statusModule", {})
    design = p.get("designModule", {})
    sponsor = p.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {})
    locations = p.get("contactsLocationsModule", {}).get("locations", [])
    interventions = p.get("armsInterventionsModule", {}).get("interventions", [])
    enrollment = design.get("enrollmentInfo", {})
    countries = _unique(loc.get("country") for loc in locations)
    return {
        "nct_id": ident.get("nctId", ""),
        "title": ident.get("briefTitle", ""),
        "condition": ", ".join(p.get("conditionsModule", {}).get("conditions", [])),
        "phase": ", ".join(design.get("phases", [])),
        "overall_status": status.get("overallStatus", ""),
        "enrollment_count": enrollment.get("count", ""),
        "lead_sponsor": sponsor.get("name", ""),
        "sponsor_class": sponsor.get("class", ""),
        "start_date": status.get("startDateStruct", {}).get("date", ""),
        "completion_date": status.get("completionDateStruct", {}).get("date", ""),
        "study_type": design.get("studyType", ""),
        "intervention_type": ", ".join(_unique(i.get("type") for i in interventions)),
        "locations": len(locations),
        "countries": "; ".join(countries),
        "enrollment_type": enrollment.get("type", ""),
        "fetched_at": fetched_at,
    }


def is_valid(row):
    return bool(NCT_RE.match(row["nct_id"])) and all(row[c] not in ("", None) for c in REQUIRED)


def _get(session, params, retries=4):
    for attempt in range(retries):
        try:
            r = session.get(ENDPOINT, params=params, timeout=30)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as exc:
            if attempt == retries - 1:
                raise
            wait = 2 ** (attempt + 1)
            print(f"  retry {attempt + 1}/{retries - 1} after error: {exc} (sleep {wait}s)")
            time.sleep(wait)


def fetch_trials(max_results=500, condition=CONDITION, max_pages=30):
    """Page through the API until max_results unique valid trials are collected."""
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    params = {
        "query.cond": condition,
        "filter.overallStatus": STATUS_FILTER,
        "sort": SORT,
        "pageSize": PAGE_SIZE,
        "fields": ",".join(FIELDS),
    }
    session = requests.Session()
    session.headers["User-Agent"] = "genai-engineering-research/1.0"
    rows, seen, dropped = [], set(), 0
    for page in range(1, max_pages + 1):
        data = _get(session, params)
        for study in data.get("studies", []):
            row = parse_study(study, fetched_at)
            if row["nct_id"] in seen:
                continue
            if not is_valid(row):
                dropped += 1
                continue
            seen.add(row["nct_id"])
            rows.append(row)
        print(f"  page {page}: total valid {len(rows)} (dropped incomplete {dropped})")
        token = data.get("nextPageToken")
        if len(rows) >= max_results or not token:
            break
        params["pageToken"] = token
        time.sleep(0.5)
    return rows[:max_results], fetched_at, dropped


def compute_breakdowns(rows):
    """Category counts behind the README figure captions, recomputed from the rows."""
    def count(key):
        out = {}
        for r in rows:
            v = r.get(key)
            v = "" if v is None or (isinstance(v, float) and math.isnan(v)) else str(v)
            out[v or "(none)"] = out.get(v or "(none)", 0) + 1
        return dict(sorted(out.items(), key=lambda kv: -kv[1]))

    return {
        "phase": count("phase"),
        "sponsor_class": count("sponsor_class"),
        "study_type": count("study_type"),
        "intervention_type": count("intervention_type"),
    }


def save_trials(rows, fetched_at, dropped, root=PROJECT_ROOT):
    os.makedirs(os.path.join(root, "data"), exist_ok=True)
    os.makedirs(os.path.join(root, "reports"), exist_ok=True)
    with open(os.path.join(root, "data", "clinical_trials.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    starts = sorted(r["start_date"] for r in rows)
    sponsors = [r["sponsor_class"] for r in rows]
    industry = round(100 * sponsors.count("INDUSTRY") / len(rows), 1)
    metrics = {
        "n_records": len(rows),
        "endpoint": ENDPOINT,
        "query": {"query.cond": CONDITION, "filter.overallStatus": STATUS_FILTER,
                  "sort": SORT, "fields": FIELDS},
        "fetched_at_utc": fetched_at,
        "date_min": starts[0],
        "date_max": starts[-1],
        "date_field": "start_date",
        "dropped_incomplete_records": dropped,
        "breakdowns": compute_breakdowns(rows),
        "headline": f"{len(rows)} recruiting cancer trials from ClinicalTrials.gov; "
                    f"{industry}% industry-sponsored",
    }
    with open(os.path.join(root, "reports", "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    meta = {
        "fetch_date": fetched_at,
        "api": "ClinicalTrials.gov API v2",
        "url": ENDPOINT,
        "total_records": len(rows),
    }
    with open(os.path.join(root, "data", "trial_metadata.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(f"Saved {len(rows)} trials, metrics and metadata under {root}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--max-results", type=int, default=500)
    ap.add_argument("--dry-run", action="store_true", help="fetch and report but write nothing")
    args = ap.parse_args(argv)
    print(f"Fetching up to {args.max_results} trials from {ENDPOINT}")
    try:
        rows, fetched_at, dropped = fetch_trials(args.max_results)
    except requests.RequestException as exc:
        print(f"ERROR: API request failed: {exc}", file=sys.stderr)
        return 1
    minimum = min(MIN_RESULTS, args.max_results)
    if len(rows) < minimum:
        print(f"ERROR: only {len(rows)} valid trials (need >= {minimum}); not writing", file=sys.stderr)
        return 1
    if args.dry_run:
        print(f"Dry run OK: {len(rows)} trials, nothing written")
        return 0
    save_trials(rows, fetched_at, dropped)
    return 0


if __name__ == "__main__":
    sys.exit(main())

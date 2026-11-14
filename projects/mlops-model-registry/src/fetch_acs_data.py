"""Fetch county-level ACS 5-year estimates from the U.S. Census Bureau API.

Live public API only; every row is a Census response. If the API is
unreachable or returns fewer than MIN_COUNTIES counties, this script fails.
Census sentinel codes (negative values such as -666666666) are stored as null.
"""
import csv
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import requests

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USER_AGENT = "genai-engineering-mlops-registry/1.0 (research; public ACS data)"
HOST = "https://api.census.gov/data"
VINTAGES = [2024, 2023, 2022]  # tried in order; first that responds is used
MIN_COUNTIES = 3000

# column name -> (ACS variable(s), description)
ESTIMATES = {
    "median_income": ["B19013_001E"],
    "population": ["B01003_001E"],
    "bachelors_degree": ["B15003_022E", "B15003_023E", "B15003_024E", "B15003_025E"],
    "labor_force": ["B23025_003E"],
    "median_rent": ["B25064_001E"],
    "commute_aggregate_minutes": ["B08013_001E"],
    "commute_workers": ["B08303_001E"],
    "owner_occupied": ["B25003_002E"],
    "renter_occupied": ["B25003_003E"],
}
MOE_COLUMNS = {
    "median_income_moe": "B19013_001M",
    "population_moe": "B01003_001M",
    "median_rent_moe": "B25064_001M",
}
VARIABLE_DOCS = {
    "median_income": "B19013_001E Median household income (past 12 months, inflation-adjusted $)",
    "population": "B01003_001E Total population",
    "bachelors_degree": "Sum of B15003_022E..025E: population 25+ with bachelor's, master's, professional or doctorate degree",
    "labor_force": "B23025_003E Civilian labor force, population 16+",
    "median_rent": "B25064_001E Median gross rent ($)",
    "commute_time": "Derived: B08013_001E aggregate travel time to work (minutes) / B08303_001E workers 16+ not working from home",
    "owner_occupied": "B25003_002E Owner-occupied housing units",
    "renter_occupied": "B25003_003E Renter-occupied housing units",
    "median_income_moe": "B19013_001M margin of error (90% confidence)",
    "population_moe": "B01003_001M margin of error (90% confidence)",
    "median_rent_moe": "B25064_001M margin of error (90% confidence)",
}
COLUMNS = [
    "geoid", "county_name", "median_income", "population", "bachelors_degree", "labor_force",
    "median_rent", "commute_time", "owner_occupied", "renter_occupied",
    "median_income_moe", "population_moe", "median_rent_moe", "state_fips", "county_fips",
]


def endpoint(vintage):
    return f"{HOST}/{vintage}/acs/acs5"


def clean_value(raw):
    """Census sentinels (e.g. -666666666, -555555555) and blanks become None, never zero."""
    if raw is None or raw == "":
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    return None if val <= -1_000 else val


def parse_response(payload):
    """Parse a Census API JSON table (header row + data rows) into county records."""
    if not payload or len(payload) < 2:
        raise ValueError("Census response has no data rows")
    header, rows = payload[0], payload[1:]
    records = []
    for row in rows:
        rec = dict(zip(header, row))
        parts = {}
        for col, variables in ESTIMATES.items():
            vals = [clean_value(rec.get(v)) for v in variables]
            parts[col] = None if any(v is None for v in vals) else sum(vals)
        workers = parts["commute_workers"]
        commute = None
        if parts["commute_aggregate_minutes"] is not None and workers:
            commute = parts["commute_aggregate_minutes"] / workers
        out = {
            "geoid": f"{rec['state']}{rec['county']}",
            "county_name": rec["NAME"],
            "median_income": parts["median_income"],
            "population": parts["population"],
            "bachelors_degree": parts["bachelors_degree"],
            "labor_force": parts["labor_force"],
            "median_rent": parts["median_rent"],
            "commute_time": commute,
            "owner_occupied": parts["owner_occupied"],
            "renter_occupied": parts["renter_occupied"],
            "state_fips": rec["state"],
            "county_fips": rec["county"],
        }
        for col, var in MOE_COLUMNS.items():
            out[col] = clean_value(rec.get(var))
        records.append(out)
    return records


def request_variables():
    variables = ["NAME"]
    for vs in ESTIMATES.values():
        variables.extend(vs)
    variables.extend(MOE_COLUMNS.values())
    return variables


def fetch_vintage(vintage):
    params = {"get": ",".join(request_variables()), "for": "county:*", "in": "state:*"}
    key = os.environ.get("CENSUS_API_KEY")
    if not key:
        raise RuntimeError(
            "CENSUS_API_KEY is not set; api.census.gov redirects keyless requests to missing_key.html "
            "(free key: https://api.census.gov/data/key_signup.html)"
        )
    params["key"] = key
    resp = requests.get(endpoint(vintage), params=params, timeout=120, allow_redirects=True,
                        headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    return resp.json()


def fetch_acs_data():
    errors = {}
    for vintage in VINTAGES:
        try:
            payload = fetch_vintage(vintage)
        except RuntimeError:
            raise
        except (requests.RequestException, ValueError) as exc:
            errors[vintage] = str(exc)
            print(f"Vintage {vintage} unavailable: {exc}", file=sys.stderr)
            continue
        records = parse_response(payload)
        if len(records) < MIN_COUNTIES:
            raise RuntimeError(f"Only {len(records)} counties for {vintage}; expected >= {MIN_COUNTIES}")
        geoids = [r["geoid"] for r in records]
        if len(set(geoids)) != len(geoids) or any(len(g) != 5 for g in geoids):
            raise RuntimeError("GEOIDs are not unique 5-digit codes")
        return records, vintage
    raise RuntimeError(f"No ACS vintage could be fetched: {errors}")


def load_connector_payload(path):
    """Load a raw Census JSON table captured from the USAFacts census_acs connector.

    The connector proxies the same api.census.gov endpoint (live, read at call time);
    its response is `{"results": [header, rows...]}`. Used when direct access to
    api.census.gov requires a key that is not available.
    """
    with open(path) as f:
        doc = json.load(f)
    return doc["results"], doc.get("_citation", {})


def save_data(records, vintage, route="direct HTTPS to api.census.gov"):
    data_dir = os.path.join(PROJECT_ROOT, "data")
    os.makedirs(data_dir, exist_ok=True)
    csv_path = os.path.join(data_dir, "acs_county_data.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for r in sorted(records, key=lambda r: r["geoid"]):
            writer.writerow({k: ("" if r[k] is None else r[k]) for k in COLUMNS})
    with open(csv_path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    meta = {
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "api": "U.S. Census Bureau American Community Survey 5-Year Estimates",
        "endpoint": endpoint(vintage),
        "vintage": vintage,
        "geography": "county (state:* county:*)",
        "route": route,
        "total_records": len(records),
        "csv_sha256": digest,
        "null_counts": {c: sum(1 for r in records if r[c] is None) for c in COLUMNS},
        "sentinel_handling": "Census sentinel codes (<= -1000, e.g. -666666666) stored as null, not zero",
        "variables": VARIABLE_DOCS,
    }
    with open(os.path.join(data_dir, "acs_metadata.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(f"Saved {len(records)} counties (vintage {vintage}) to {csv_path}")
    return meta


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--connector-payload", help="raw JSON from USAFacts census_acs getAcs5 (use when no CENSUS_API_KEY)")
    ap.add_argument("--vintage", type=int, default=2024, help="vintage of the connector payload")
    ap.add_argument("--dry-run", action="store_true", help="fetch and report counts; write nothing")
    args = ap.parse_args()
    if args.connector_payload:
        table, cite = load_connector_payload(args.connector_payload)
        recs = parse_response(table)
        if len(recs) < MIN_COUNTIES:
            raise SystemExit(f"Only {len(recs)} counties; expected >= {MIN_COUNTIES}")
        route = ("USAFacts Government Data Connector, source census_acs, tool getAcs5 "
                 f"(proxies {endpoint(args.vintage)}; accessed {cite.get('date_accessed')})")
        if args.dry_run:
            print(f"dry-run OK: {len(recs)} counties parsed from payload; nothing written")
            sys.exit(0)
        save_data(recs, args.vintage, route)
    else:
        try:
            recs, vint = fetch_acs_data()
        except RuntimeError as exc:
            sys.exit(f"ERROR: {exc}")
        if args.dry_run:
            print(f"dry-run OK: {len(recs)} counties (vintage {vint}) fetched; nothing written")
            sys.exit(0)
        save_data(recs, vint)

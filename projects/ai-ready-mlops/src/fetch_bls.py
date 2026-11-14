#!/usr/bin/env python3
"""
fetch_bls.py - Pull real monthly BLS series and write data/bls_series.csv.

Source: BLS Public Data API v2 (https://api.bls.gov/publicAPI/v2/timeseries/data/).
Honors BLS_API_KEY when set. Exits 1 on any failure (HTTP, API status, missing or
incomplete months); nothing is padded or filled in.

Usage:
    python src/fetch_bls.py              # fetch live and write data/bls_series.csv
    python src/fetch_bls.py --dry-run    # print the request, no network, no writes
    python src/fetch_bls.py --from-connector-json FILE
        # ingest a saved response of the GovBot get_bls_series connector, which
        # reads the same api.bls.gov v2 endpoint (use when the direct API quota is spent)
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

BASE = Path(__file__).resolve().parent.parent
DATA_DIR = BASE / "data"
CONFIG_PATH = BASE / "config.json"
ENDPOINT = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
OUT_CSV = DATA_DIR / "bls_series.csv"
OUT_META = DATA_DIR / "bls_fetch_meta.json"


class BLSFetchError(RuntimeError):
    pass


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text())


def build_payload(series_ids, start_year, end_year, api_key=None) -> dict:
    payload = {"seriesid": list(series_ids), "startyear": str(start_year), "endyear": str(end_year)}
    if api_key:
        payload["registrationkey"] = api_key
    return payload


def _month(period: str):
    if len(period) == 3 and period[0] == "M" and period != "M13":
        return int(period[1:])
    return None


def _val(v):
    """BLS publishes no value for some months (e.g. Oct 2025 lapse in appropriations).
    Those stay NaN: they are reported as unpublished, never filled."""
    if v is None or v in ("-", ""):
        return float("nan")
    return float(v)


def parse_api_response(body: dict) -> pd.DataFrame:
    """Long frame (series_id, date, value) from a BLS API v2 response body."""
    if body.get("status") != "REQUEST_SUCCEEDED":
        raise BLSFetchError(f"BLS API status={body.get('status')} message={body.get('message')}")
    rows = []
    for s in body["Results"]["series"]:
        for o in s["data"]:
            m = _month(o["period"])
            if m is not None:
                rows.append((s["seriesID"], pd.Timestamp(int(o["year"]), m, 1), _val(o["value"])))
    return pd.DataFrame(rows, columns=["series_id", "date", "value"])


def parse_connector_payload(payload: dict) -> pd.DataFrame:
    """Long frame from a saved GovBot get_bls_series response (same BLS v2 data)."""
    content = payload["result"]["nativeStructuredContent"]
    rows = []
    for s in content["series"]:
        for o in s["observations"]:
            m = _month(o["period"])
            if m is not None:
                rows.append((s["series_id"], pd.Timestamp(int(o["year"]), m, 1), _val(o["value"])))
    return pd.DataFrame(rows, columns=["series_id", "date", "value"])


def to_wide(long_df: pd.DataFrame, names: dict) -> pd.DataFrame:
    wide = long_df.pivot(index="date", columns="series_id", values="value").sort_index()
    missing = [s for s in names if s not in wide.columns]
    if missing:
        raise BLSFetchError(f"series missing from response: {missing}")
    wide = wide[list(names)]
    if wide.isna().all(axis=1).any():
        raise BLSFetchError("months with no published value for any series")
    full = pd.date_range(wide.index.min(), wide.index.max(), freq="MS")
    if len(full) != len(wide):
        raise BLSFetchError("gaps in monthly index")
    wide = wide.rename(columns=names)
    wide.index.name = "date"
    return wide


def unpublished(wide: pd.DataFrame) -> dict:
    """Series -> months BLS published no value for (left as NaN)."""
    return {c: wide.index[wide[c].isna()].strftime("%Y-%m").tolist() for c in wide.columns if wide[c].isna().any()}


def fetch_live(cfg: dict) -> tuple:
    key = os.environ.get("BLS_API_KEY")
    payload = build_payload(cfg["series"], cfg["start_year"], cfg["end_year"], key)
    resp = requests.post(ENDPOINT, json=payload, timeout=60)
    resp.raise_for_status()
    return parse_api_response(resp.json()), "BLS Public Data API v2 (direct)"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--from-connector-json")
    args = ap.parse_args(argv)
    cfg = load_config()
    if args.dry_run:
        shown = build_payload(cfg["series"], cfg["start_year"], cfg["end_year"], "<BLS_API_KEY>" if os.environ.get("BLS_API_KEY") else None)
        print(f"[dry-run] POST {ENDPOINT}\n{json.dumps(shown, indent=2)}\n[dry-run] would write {OUT_CSV}")
        return 0
    try:
        if args.from_connector_json:
            long_df = parse_connector_payload(json.loads(Path(args.from_connector_json).read_text()))
            via = "GovBot get_bls_series connector (reads BLS Public Data API v2 live)"
        else:
            long_df, via = fetch_live(cfg)
        wide = to_wide(long_df, cfg["series"])
    except Exception as exc:  # noqa: BLE001  fail loudly, never pad
        print(f"FETCH FAILED: {exc}", file=sys.stderr)
        return 1
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    wide.to_csv(OUT_CSV)
    meta = {
        "endpoint": ENDPOINT,
        "retrieved_via": via,
        "series": cfg["series"],
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_records": len(wide),
        "date_min": wide.index.min().strftime("%Y-%m"),
        "date_max": wide.index.max().strftime("%Y-%m"),
        "unpublished_months_left_as_nan": unpublished(wide),
    }
    OUT_META.write_text(json.dumps(meta, indent=2))
    print(f"Wrote {OUT_CSV} ({len(wide)} months x {wide.shape[1]} series, {meta['date_min']}..{meta['date_max']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

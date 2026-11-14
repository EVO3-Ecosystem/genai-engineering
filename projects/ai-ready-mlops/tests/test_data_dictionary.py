"""The data dictionary must document exactly the columns/keys in the real files."""

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
FILES = [
    "data/bls_series.csv",
    "data/bls_fetch_meta.json",
    "reports/ab_errors.csv",
    "reports/monitor_replay.csv",
    "reports/promotions.csv",
    "reports/psi_timeline.csv",
]
DICT = ROOT / "references" / "data_dictionary.md"


def documented() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    current = None
    for line in DICT.read_text(encoding="utf-8").splitlines():
        head = re.match(r"^## `([^`]+)`", line)
        if head:
            current = head.group(1)
            out[current] = set()
            continue
        row = re.match(r"^\| `([^`]+)` \|", line)
        if row and current:
            out[current].add(row.group(1))
    return out


def actual(rel: str) -> set[str]:
    path = ROOT / rel
    if rel.endswith(".json"):
        return set(json.loads(path.read_text(encoding="utf-8")))
    if rel.endswith(".parquet"):
        return set(pd.read_parquet(path).columns)
    return set(pd.read_csv(path).columns)


def test_dictionary_covers_expected_files():
    assert set(documented()) == set(FILES)


def test_every_documented_column_exists_and_every_column_is_documented():
    docs = documented()
    for rel in FILES:
        assert docs[rel] == actual(rel), f"{rel}: dictionary drifted from the real file"

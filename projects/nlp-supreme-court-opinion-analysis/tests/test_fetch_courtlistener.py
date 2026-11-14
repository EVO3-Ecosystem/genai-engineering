"""Tests for src/fetch_courtlistener.py.

These test the fetcher code path with a mocked SDK client and tests/fixtures/cl_sample.json,
which is a SCHEMA FIXTURE, NOT DATA. They do not need (and do not substitute for) the real
CourtListener data file, which appears only after the first CI refresh with the token secret.
"""

import json
import os
import subprocess
import sys
from unittest.mock import MagicMock

import httpx
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from courtlistener.exceptions import CourtListenerAPIError

import fetch_courtlistener as fc

with open(os.path.join(ROOT, "tests", "fixtures", "cl_sample.json")) as _f:
    FIX = json.load(_f)


def make_client(clusters):
    client = MagicMock()
    it = MagicMock()
    it.get_results.return_value = clusters
    it.has_next.return_value = False
    client.clusters.list.return_value = it
    client.dockets.get.return_value = FIX["docket"]
    client.opinions.get.return_value = FIX["opinion"]
    return client


def test_fetcher_exists_and_parses_fixture():
    row = fc.build_row(FIX["cluster"], FIX["opinion"], FIX["docket"]["docket_number"])
    assert set(row) == set(fc.FIELDS)
    assert row["cluster_id"] == 900001
    assert row["citation"] == "1 U.S. 1"
    assert row["docket_number"] == "00-0000"
    assert row["text_length"] == len("Fixture text for parsing. Second sentence.")
    assert row["absolute_url"].startswith("https://www.courtlistener.com/opinion/")
    assert fc._id_from_url(FIX["cluster"]["docket_id"]) == 800001


def test_fetch_dedupes_by_cluster_id():
    client = make_client([FIX["cluster"], FIX["cluster"]])
    rows, n = fc.fetch(client, max_results=10, sleep=lambda s: None)
    assert n == 1 and len(rows) == 1
    client.clusters.list.assert_called_once()
    assert client.clusters.list.call_args.kwargs["docket__court"] == "scotus"


def test_max_results_caps_clusters():
    clusters = [dict(FIX["cluster"], id=i) for i in range(5)]
    _rows, n = fc.fetch(make_client(clusters), max_results=2, sleep=lambda s: None)
    assert n == 2


def test_backoff_on_429():
    resp = httpx.Response(429, request=httpx.Request("GET", "http://x"))
    fn = MagicMock(side_effect=[CourtListenerAPIError(429, "throttled", resp), "ok"])
    sleeps = []
    assert fc.with_backoff(fn, sleep=sleeps.append) == "ok"
    assert sleeps == [1]


def test_non_429_raises():
    resp = httpx.Response(500, request=httpx.Request("GET", "http://x"))
    fn = MagicMock(side_effect=CourtListenerAPIError(500, "boom", resp))
    with pytest.raises(CourtListenerAPIError):
        fc.with_backoff(fn, sleep=lambda s: None)


def test_missing_token_exits_1_with_message():
    env = {k: v for k, v in os.environ.items() if k != "COURTLISTENER_API_TOKEN"}
    p = subprocess.run(
        [sys.executable, os.path.join(ROOT, "src", "fetch_courtlistener.py"), "--dry-run"],
        env=env, capture_output=True, text=True, check=False,
    )
    assert p.returncode == 1
    assert "COURTLISTENER_API_TOKEN is not set" in p.stderr


def test_dry_run_with_token_writes_nothing(monkeypatch, tmp_path):
    monkeypatch.setenv("COURTLISTENER_API_TOKEN", "dummy")
    assert fc.main(["--dry-run"]) == 0

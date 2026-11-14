"""Parser test against a real (trimmed) Census ACS5 2024 county response, fetched 2026-11-14."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import fetch_acs_data as fad  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "acs5_2024_county_sample.json"


def _records():
    return fad.parse_response(json.loads(FIXTURE.read_text()))


def test_parses_three_counties():
    recs = _records()
    assert [r["geoid"] for r in recs] == ["01001", "01003", "01005"]


def test_bachelors_is_sum_of_degree_levels():
    assert _records()[0]["bachelors_degree"] == 6378 + 4764 + 598 + 321


def test_commute_time_is_mean_minutes():
    assert abs(_records()[0]["commute_time"] - 704375 / 25234) < 1e-9


def test_sentinel_is_null_not_zero():
    assert _records()[0]["population_moe"] is None
    assert fad.clean_value("-666666666") is None
    assert fad.clean_value("") is None


def test_moe_kept():
    assert _records()[0]["median_income_moe"] == 5640

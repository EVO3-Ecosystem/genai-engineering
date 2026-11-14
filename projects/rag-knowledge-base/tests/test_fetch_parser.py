"""Parser test against a real, trimmed arXiv Atom response (tests/fixtures/arxiv_feed_sample.xml)."""

import importlib.util
from datetime import UTC
from pathlib import Path

import pytest

# Two projects ship a src/fetch_arxiv.py; load this one by path under a unique name so the
# sys.modules entry for the bare name `fetch_arxiv` cannot be shared between projects.
_SPEC = importlib.util.spec_from_file_location(
    "rag_knowledge_base_fetch_arxiv",
    Path(__file__).resolve().parents[1] / "src" / "fetch_arxiv.py",
)
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)
COLUMNS, parse_feed = _MOD.COLUMNS, _MOD.parse_feed
strip_version, window_query = _MOD.strip_version, _MOD.window_query

FIXTURE = Path(__file__).parent / "fixtures" / "arxiv_feed_sample.xml"


def test_parse_real_feed():
    recs = parse_feed(FIXTURE.read_bytes(), "2026-11-14T00:00:00Z")
    assert len(recs) == 3
    for r in recs:
        assert list(r) == COLUMNS
        assert r["title"] and r["abstract"] and r["categories"]
        assert "\n" not in r["title"] and "\n" not in r["abstract"]
        assert r["id"] == strip_version(r["id"]) and "/" not in r["id"]
        assert r["published"].endswith("Z") and r["published"][:2] == "20"
        assert "cs.IR" in r["categories"].split(";")


def test_api_error_entry_raises():
    xml = (b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/api/errors#x</id>'
           b"<summary>bad request</summary></entry></feed>")
    with pytest.raises(RuntimeError, match="bad request"):
        parse_feed(xml, "t")


def test_strip_version():
    assert strip_version("2611.17334v2") == "2611.17334"
    assert strip_version("hep-th/9901001v1") == "hep-th/9901001"


def test_window_query_format():
    from datetime import datetime

    q = window_query(datetime(2026, 11, 1, 0, 5, tzinfo=UTC), datetime(2026, 11, 2, 0, 5, tzinfo=UTC))
    assert "submittedDate:[202611010005 TO 202611020005]" in q and "cat:cs.CL" in q

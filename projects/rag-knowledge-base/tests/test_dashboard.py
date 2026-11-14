from pathlib import Path

DASH = Path(__file__).resolve().parent.parent / "dashboard.py"


def test_dashboard_runs_without_exception():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(DASH), default_timeout=60).run()
    assert not at.exception, at.exception
    assert at.title[0].value.startswith("RAG Knowledge Base")

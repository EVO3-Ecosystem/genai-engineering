"""Tests for scripts/check_links.py."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_links as cl


def test_detects_broken_and_ok(tmp_path):
    (tmp_path / "a.png").write_bytes(b"x")
    (tmp_path / "README.md").write_text(
        "![ok](a.png) [bad](missing.md) [ext](https://example.org/x) "
        '<img src="https://raw.githubusercontent.com/o/genai-engineering/main/a.png">'
        '<img src="https://raw.githubusercontent.com/o/genai-engineering/main/gone.png">'
    )
    bad = cl.broken(tmp_path)
    assert len(bad) == 2
    assert any("missing.md" in b for b in bad) and any("gone.png" in b for b in bad)
    assert cl.main(["--root", str(tmp_path)]) == 1

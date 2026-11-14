"""Tests for scripts/render_readme.py using tmp_path repos."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import render_readme as rr

README = (
    "# T\n\nintro\n\n<!-- PORTFOLIO:START -->\nold\n<!-- PORTFOLIO:END -->\n\nouttro\n"
)


def _repo(tmp_path: Path, projects: dict[str, dict | None], pngs: int = 2) -> Path:
    (tmp_path / "README.md").write_text(README, encoding="utf-8")
    for name, metrics in projects.items():
        p = tmp_path / "projects" / name
        (p / "figures").mkdir(parents=True)
        for i in range(pngs):
            (p / "figures" / f"f{i}.png").write_bytes(b"x")
        if metrics is not None:
            (p / "reports").mkdir()
            (p / "reports" / "metrics.json").write_text(json.dumps(metrics))
    return tmp_path


M1 = {
    "n_records": 1200,
    "endpoint": "https://a.example/api",
    "fetched_at_utc": "2026-11-14T10:00:00Z",
    "date_min": "2026-01-01",
    "date_max": "2026-02-01",
    "headline": "A | B",
}


def test_render_and_counts(tmp_path):
    root = _repo(
        tmp_path, {"alpha": M1, "beta": {**M1, "n_records": 300, "source": "S"}}
    )
    assert rr.main(["--root", str(root)]) == 0
    text = (root / "README.md").read_text()
    assert "**2 projects, 4 figures, 1,500 real records**" in text
    assert (
        "| [alpha](projects/alpha/) | 1,200 | https://a.example/api | 2026-11-14 |"
        in text
    )
    assert "A / B" in text and "intro" in text and "outtro" in text


def test_idempotent_and_check(tmp_path):
    root = _repo(tmp_path, {"alpha": M1})
    assert rr.main(["--root", str(root), "--check"]) == 1  # stale placeholder
    assert rr.main(["--root", str(root)]) == 0
    first = (root / "README.md").read_text()
    assert rr.main(["--root", str(root)]) == 0
    assert (root / "README.md").read_text() == first
    assert rr.main(["--root", str(root), "--check"]) == 0


def test_mutation_makes_readme_stale(tmp_path):
    root = _repo(tmp_path, {"alpha": M1})
    rr.main(["--root", str(root)])
    readme = root / "README.md"
    readme.write_text(readme.read_text().replace("1,200", "9,999"))
    assert rr.main(["--root", str(root), "--check"]) == 1
    assert "9,999" in readme.read_text()  # --check never writes
    assert rr.main(["--root", str(root)]) == 0
    assert "9,999" not in readme.read_text()


def test_pending_project_tolerated(tmp_path, capsys):
    root = _repo(tmp_path, {"alpha": M1, "gamma": None})
    assert rr.main(["--root", str(root)]) == 0
    assert "gamma" in capsys.readouterr().err
    text = (root / "README.md").read_text()
    assert (
        "| [gamma](projects/gamma/) | pending | pending | pending | pending |" in text
    )
    assert "1,200 real records" in text


def test_shared_dataset_counted_once(tmp_path):
    root = _repo(
        tmp_path,
        {"a": {**M1, "dataset_id": "x"}, "b": {**M1, "dataset_id": "x"}, "c": {**M1}},
    )
    rr.main(["--root", str(root)])
    assert "2,400 real records" in (root / "README.md").read_text()


def test_dict_headline_and_missing_markers(tmp_path):
    root = _repo(tmp_path, {"a": {**M1, "headline": {"k": "v", "n": 3, "d": {"x": 1}}}})
    rr.main(["--root", str(root)])
    assert "k: v; n: 3" in (root / "README.md").read_text()
    (root / "README.md").write_text("no markers")
    assert rr.main(["--root", str(root)]) == 1


def test_docs_html_block_rendered(tmp_path):
    root = _repo(tmp_path, {"alpha": M1})
    (root / "docs").mkdir()
    page = "<html><!-- PORTFOLIO:START --><!-- PORTFOLIO:END --></html>"
    (root / "docs" / "index.html").write_text(page)
    assert rr.main(["--root", str(root)]) == 0
    html = (root / "docs" / "index.html").read_text()
    assert '<div class="stat-number">1,200</div>' in html and "alpha" in html
    assert rr.main(["--root", str(root), "--check"]) == 0
    (root / "docs" / "index.html").write_text(html.replace("1,200", "5"))
    assert rr.main(["--root", str(root), "--check"]) == 1

"""Shared fixtures: build tiny fake repos under tmp_path."""

from __future__ import annotations

import datetime as dt
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))

BADGE = "![License](https://img.shields.io/badge/License-MIT-green)"


def write(root: Path, rel: str, text: str = "x\n") -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def make_project(root: Path, name: str, rows: int = 3) -> Path:
    base = root / "projects" / name
    write(base, "README.md", f"# {name}\n\n{rows} records analysed.\n\n![f](figures/a.png)\n")
    write(base, "DATA_SOURCES.md", f"Source X. {rows} records in data/items.csv\n")
    (base / "figures").mkdir(parents=True, exist_ok=True)
    (base / "figures" / "a.png").write_bytes(b"\x89PNG")
    write(base, "data/items.csv", "id,v\n" + "".join(f"{i},a\n" for i in range(rows)))
    write(base, "data/meta.json", f'{{"total_records": {rows}}}')
    write(base, "dashboard.py", "import json\n")
    write(base, "fetch_data.py", "print('fetch')\n")
    write(base, "tests/test_data.py", "def test_ok():\n    assert True\n")
    write(base, "src/__init__.py", "")
    write(base, "references/data_dictionary.md", "# dict\n")
    write(base, "src/fetch_items.py", "print('fetch')\n")
    write(
        base,
        "reports/metrics.json",
        '{"n_records": %d, "endpoint": "https://example.org/api", '
        '"fetched_at_utc": "2026-11-14T00:00:00Z"}' % rows,
    )
    return base


def make_phase1_repo(root: Path) -> Path:
    """A repo that passes every phase-1 check."""
    root.mkdir(parents=True, exist_ok=True)
    write(root, "LICENSE", "MIT License\n\nCopyright\n")
    write(root, "README.md", f"{BADGE}\n**2 projects · 2 figures**\n\n[a](projects/alpha) beta\n")
    for f in ("CITATION.cff", "SECURITY.md", "CONTRIBUTING.md"):
        write(root, f, "content\n")
    write(root, ".github/workflows/ci.yml", "steps:\n  - run: pytest -q\n")
    write(
        root,
        ".github/workflows/data_refresh.yml",
        "env:\n  CONGRESS_API_KEY: x\n  COURTLISTENER_API_TOKEN: x\n"
        "  NCBI_API_KEY: x\n  CENSUS_API_KEY: x\n"
        "steps:\n  - run: python scripts/run_refresh.py\n"
        "  - uses: peter-evans/create-pull-request@v6\n"
        "    with:\n      add-paths: projects/alpha/data/items.csv\n",
    )
    for n in ("alpha", "beta"):
        make_project(root, n)
    # 2 figures claimed: one per project, 2 PNGs total
    write(
        root,
        "scripts/audit.py",
        "GATES = ['G1 data','G2 x','G3 x','G4 x','G5 x','G6 x','G7 x','G8 x','G9 x','G10 x']\n",
    )
    write(root, "10-gate-audit-x.md", "all gates executable\n")
    write(root, "pytest.ini", "[pytest]\ntestpaths = projects\n")
    return root


@pytest.fixture
def repo1(tmp_path: Path) -> Path:
    return make_phase1_repo(tmp_path / "repo")


@pytest.fixture
def today() -> dt.date:
    return dt.date(2026, 11, 14)


def git_init(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)

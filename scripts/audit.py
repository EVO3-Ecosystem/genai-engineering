"""Ten executable gates per project; each one runs a real check.

Usage: python scripts/audit.py [--root DIR] [--project NAME] [--no-write]
Writes reports/audit.json and prints a table. Exit 1 if any gate fails.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent

GATES = [
    "G1 data",
    "G2 numbers",
    "G3 figures",
    "G4 docs",
    "G5 license",
    "G6 indexed",
    "G7 tests",
    "G8 app",
    "G9 refresh",
    "G10 clean",
]

PLACEHOLDER = re.compile(r"\b(TODO|TBD|FIXME|lorem ipsum)\b", re.IGNORECASE)
SECRET = re.compile(
    r"(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}"
    r"|api[_-]?key\s*=\s*['\"][A-Za-z0-9]{12,})",
    re.IGNORECASE,
)
UNITS = "records|papers|abstracts|trials|bills|cases|counties|documents|opinions|articles|studies"
CLAIM = re.compile(
    rf"(?<![\w.,])(\d{{1,3}}(?:,\d{{3}})+|\d{{3,}})\s+(?:[\w.\-]+\s+){{0,2}}?(?:{UNITS})\b",
    re.IGNORECASE,
)
COUNT_KEYS = {
    "total_records",
    "n_records",
    "record_count",
    "records",
    "total_docs",
    "n_rows",
}
MAX_JSON_BYTES = 5_000_000
TEXT_SUFFIXES = {".py", ".md", ".yaml", ".yml", ".toml", ".txt", ".cfg"}
SKIP_DIRS = {
    "__pycache__",
    ".ipynb_checkpoints",
    ".pytest_cache",
    ".git",
    "node_modules",
}


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _files(base: Path, suffixes: set[str] | None = None) -> list[Path]:
    if not base.exists():
        return []
    out = []
    for p in sorted(base.rglob("*")):
        skipped = set(p.relative_to(base).parts) & SKIP_DIRS
        if (
            p.is_file()
            and not skipped
            and (suffixes is None or p.suffix.lower() in suffixes)
        ):
            out.append(p)
    return out


def csv_rows(path: Path) -> int:
    with path.open(newline="", encoding="utf-8", errors="ignore") as fh:
        reader = csv.reader(fh)
        return max(sum(1 for _ in reader) - 1, 0)


def _json_numbers(node: object, acc: set[int]) -> None:
    if isinstance(node, bool):
        return
    if isinstance(node, int):
        acc.add(node)
    elif isinstance(node, float) and node.is_integer():
        acc.add(int(node))
    elif isinstance(node, list):
        acc.add(len(node))
        for item in node:
            _json_numbers(item, acc)
    elif isinstance(node, dict):
        acc.add(len(node))
        for item in node.values():
            _json_numbers(item, acc)


def _load_json(path: Path) -> object:
    if path.stat().st_size > MAX_JSON_BYTES:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, ValueError):
        return None


def known_counts(proj: Path) -> set[int]:
    """Every count derivable from the project's data files, metadata json and DATA_SOURCES.md."""
    nums: set[int] = set()
    for f in _files(proj / "data"):
        if f.suffix == ".csv":
            nums.add(csv_rows(f))
        elif f.suffix == ".json":
            _json_numbers(_load_json(f), nums)
    for f in _files(proj / "reports", {".json"}):
        _json_numbers(_load_json(f), nums)
    for tok in re.findall(r"\d{1,3}(?:,\d{3})+|\d+", _read(proj / "DATA_SOURCES.md")):
        nums.add(int(tok.replace(",", "")))
    return nums


def gate_g1(proj: Path) -> tuple[bool, str]:
    data = _files(proj / "data")
    if not data:
        return False, "no files under data/"
    csvs = [f for f in data if f.suffix == ".csv"]
    rows = {f: csv_rows(f) for f in csvs}
    declared: list[tuple[Path, int]] = []
    for f in data:
        if f.suffix == ".json" and (
            "metadata" in f.name or f.name.endswith("_stats.json")
        ):
            obj = _load_json(f)
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if (
                        k in COUNT_KEYS
                        and isinstance(v, int)
                        and not isinstance(v, bool)
                    ):
                        declared.append((f, v))
    if declared and not csvs:
        return True, "data files exist (counts declared but no CSV to compare)"
    for f, n in declared:
        if csvs and n not in rows.values() and n != sum(rows.values()):
            return (
                False,
                f"{f.name} declares {n} records; CSV rows are {sorted(rows.values())}",
            )
    return True, f"{len(data)} data files"


def gate_g2(proj: Path) -> tuple[bool, str]:
    readme = _read(proj / "README.md")
    claims = {
        int(m.group(1).replace(",", "")): m.group(0) for m in CLAIM.finditer(readme)
    }
    if not claims:
        return True, "no numeric record claims in README"
    known = known_counts(proj)
    bad = [text for n, text in claims.items() if n not in known]
    if bad:
        return (
            False,
            "README claims not backed by data/metadata/DATA_SOURCES: "
            + "; ".join(bad[:3]),
        )
    return True, f"{len(claims)} README claims verified"


IMG_MD = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")
IMG_HTML = re.compile(r"<img[^>]+src=[\"']([^\"']+)[\"']", re.IGNORECASE)
RAW_GH = re.compile(r"https?://raw\.githubusercontent\.com/[^/]+/[^/]+/[^/]+/(.+)$")


def gate_g3(proj: Path, root: Path) -> tuple[bool, str]:
    readme = _read(proj / "README.md")
    refs = IMG_MD.findall(readme) + IMG_HTML.findall(readme)
    missing = []
    for ref in refs:
        ref = ref.split("#")[0].split("?")[0]
        gh = RAW_GH.match(ref)
        if gh:
            target = root / gh.group(1)
        elif ref.startswith(("http://", "https://", "data:")):
            continue
        else:
            target = proj / ref
        if not target.exists():
            missing.append(ref)
    if missing:
        return False, f"{len(missing)} README image(s) missing, e.g. {missing[0]}"
    return True, f"{len(refs)} image refs resolved"


def gate_g4(proj: Path) -> tuple[bool, str]:
    absent = [f for f in ("README.md", "DATA_SOURCES.md") if not (proj / f).is_file()]
    return (
        not absent,
        "missing " + ", ".join(absent) if absent else "README + DATA_SOURCES",
    )


def license_matches(root: Path) -> tuple[bool, str]:
    lic = _read(root / "LICENSE")
    if not lic:
        return False, "root LICENSE missing"
    badge = re.search(r"License-([A-Za-z0-9.]+)", _read(root / "README.md"))
    if not badge:
        return False, "root README has no License-<name> badge"
    name = badge.group(1)
    if f"{name} License" not in lic:
        return (
            False,
            f"README badge says {name} but LICENSE does not contain '{name} License'",
        )
    return True, f"{name}"


def gate_g6(proj: Path, root: Path) -> tuple[bool, str]:
    for rel in ("docs/index.md", "docs/index.html", "README.md"):
        if proj.name in _read(root / rel):
            return True, f"listed in {rel}"
    return False, f"{proj.name} not mentioned in docs/index.md or root README"


def _pyenv() -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def gate_g7(proj: Path, root: Path) -> tuple[bool, str]:
    tests = proj / "tests"
    if not tests.is_dir() or not list(tests.rglob("test_*.py")):
        return False, "no tests/ directory with test_*.py"
    try:
        r = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                str(tests),
            ],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=600,
            env=_pyenv(),
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, "pytest timed out"
    if r.returncode == 0:
        return True, "pytest passed"
    tail = (r.stdout.strip().splitlines() or ["?"])[-1]
    return False, f"pytest exit {r.returncode}: {tail}"


def _compiles(path: Path) -> bool:
    """Syntax check without writing bytecode (py_compile to /dev/null fails when run as root)."""
    try:
        compile(path.read_bytes(), str(path), "exec", dont_inherit=True)
        return True
    except (OSError, SyntaxError, ValueError):
        return False


def _app_candidates(proj: Path) -> list[Path]:
    names = {"dashboard.py", "streamlit_app.py", "app.py"}
    return [
        f for f in _files(proj, {".py"}) if f.name in names and "tests" not in f.parts
    ]


def gate_g8(proj: Path) -> tuple[bool, str]:
    apps = _app_candidates(proj)
    if not apps:
        return False, "no dashboard.py / streamlit_app.py found"
    bad = [a.name for a in apps if not _compiles(a)]
    return (
        not bad,
        f"does not compile: {bad}" if bad else f"{len(apps)} app file(s) compile",
    )


def gate_g9(proj: Path) -> tuple[bool, str]:
    pat = re.compile(r"(fetch|ingest|download)", re.IGNORECASE)
    cands = [
        f
        for f in _files(proj, {".py"})
        if pat.search(f.name) and "tests" not in f.parts
    ]
    if not cands:
        return False, "no fetch*/ingest*/download* script"
    bad = [c.name for c in cands if not _compiles(c)]
    return (
        not bad,
        f"does not compile: {bad}" if bad else f"{len(cands)} script(s) compile",
    )


def gate_g10(proj: Path) -> tuple[bool, str]:
    for f in _files(proj):
        if "tests" in f.relative_to(proj).parts:
            continue
        ok_suffix = f.suffix.lower() in TEXT_SUFFIXES
        ok_json = f.suffix.lower() == ".json" and f.stat().st_size < 200_000
        if not (ok_suffix or ok_json) or f.name == "figure_base64.json":
            continue
        text = _read(f)
        m = PLACEHOLDER.search(text) or SECRET.search(text)
        if m:
            return False, f"{f.relative_to(proj)}: '{m.group(0)[:20]}'"
    return True, "no placeholders or secrets"


def audit_project(proj: Path, root: Path) -> dict[str, tuple[bool, str]]:
    lic = license_matches(root)
    return {
        "G1 data": gate_g1(proj),
        "G2 numbers": gate_g2(proj),
        "G3 figures": gate_g3(proj, root),
        "G4 docs": gate_g4(proj),
        "G5 license": lic,
        "G6 indexed": gate_g6(proj, root),
        "G7 tests": gate_g7(proj, root),
        "G8 app": gate_g8(proj),
        "G9 refresh": gate_g9(proj),
        "G10 clean": gate_g10(proj),
    }


def run_audit(root: Path, only: str | None = None) -> dict:
    projects = sorted(p for p in (root / "projects").glob("*") if p.is_dir())
    if only:
        projects = [p for p in projects if p.name == only]
    table = {}
    for p in projects:
        res = audit_project(p, root)
        table[p.name] = {
            "gates": {g: res[g][0] for g in GATES},
            "reasons": {g: res[g][1] for g in GATES if not res[g][0]},
            "score": sum(res[g][0] for g in GATES),
        }
    total = sum(v["score"] for v in table.values())
    return {
        "projects": table,
        "summary": {
            "n_projects": len(table),
            "gates_passed": total,
            "gates_total": 10 * len(table),
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--project")
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    result = run_audit(root, args.project)
    if not args.no_write:
        out = root / "reports"
        out.mkdir(exist_ok=True)
        (out / "audit.json").write_text(json.dumps(result, indent=2) + "\n")
    for name, v in result["projects"].items():
        marks = " ".join(
            ("PASS " if v["gates"][g] else "FAIL ") + g.split()[0] for g in GATES
        )
        print(f"{name:<42} {v['score']:>2}/10  {marks}")
        for g, why in v["reasons"].items():
            print(f"    {g}: {why}")
    s = result["summary"]
    print(
        f"\n{s['gates_passed']}/{s['gates_total']} gates passed across {s['n_projects']} projects"
    )
    return 0 if s["n_projects"] and s["gates_passed"] == s["gates_total"] else 1


if __name__ == "__main__":
    sys.exit(main())

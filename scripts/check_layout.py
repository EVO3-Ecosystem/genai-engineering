"""Fail if any project (or the repo root) deviates from the golden layout.

Usage: python scripts/check_layout.py [--root DIR]
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
REQUIRED = [
    "README.md",
    "DATA_SOURCES.md",
    "references/data_dictionary.md",
    "src",
    "tests",
    "reports/metrics.json",
]
ROOT_REQUIRED = [
    "LICENSE",
    "CITATION.cff",
    "SECURITY.md",
    "CONTRIBUTING.md",
    "Makefile",
    "pyproject.toml",
    ".pre-commit-config.yaml",
    ".github/CODEOWNERS",
    ".github/dependabot.yml",
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".env.example",
]
BINARY_SUFFIXES = {".joblib", ".pt", ".onnx", ".pkl"}


def _all_files(root: Path) -> list[str]:
    try:
        r = subprocess.run(
            ["git", "ls-files", "-co", "--exclude-standard"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        pass
    return [
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and ".git" not in p.parts
    ]


def check(root: Path = DEFAULT_ROOT) -> list[str]:
    errors = [f"root missing {r}" for r in ROOT_REQUIRED if not (root / r).exists()]
    files = _all_files(root)
    for proj in sorted(p for p in (root / "projects").glob("*") if p.is_dir()):
        n = proj.name
        errors += [f"{n}: missing {r}" for r in REQUIRED if not (proj / r).exists()]
        data = proj / "data"
        sources = proj / "DATA_SOURCES.md"
        documented = sources.is_file() and "data/" in sources.read_text(errors="ignore")
        if not (data / "raw").is_dir() and not (data.is_dir() and documented):
            errors.append(
                f"{n}: needs data/raw/ or a data/ directory documented in DATA_SOURCES.md"
            )
        has_cards = bool(list((proj / "models" / "model_cards").glob("*.md")))
        if (proj / "models").exists() and not has_cards:
            errors.append(f"{n}: models/ requires models/model_cards/*.md")
        if (proj / "evals").exists() and not (proj / "evals/golden.jsonl").exists():
            errors.append(f"{n}: evals/ requires evals/golden.jsonl")
        prefix = f"projects/{n}/"
        for f in files:
            if f.startswith(prefix) and Path(f).suffix in BINARY_SUFFIXES:
                errors.append(f"{n}: binary model {f} must not be in Git")
    if not (root / "projects").is_dir():
        errors.append("root missing projects/")
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = ap.parse_args(argv)
    problems = check(args.root.resolve())
    for p in problems:
        print("FAIL", p)
    print("layout OK" if not problems else f"{len(problems)} layout problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

"""Objective 1-5 repository rater.

Usage: python scripts/rate.py --phase N [--json] [--root DIR] [--today YYYY-MM-DD]

Score = 1 + 4 * (checks passed / checks total) over the checks of phases 1..N.
Exit code 0 only when the score is exactly 5.0. Deterministic and read-only
(stdlib only; PyYAML and ruff are used when available).
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
Result = tuple[bool, str]

GENAI_PROJECTS = ["rag-knowledge-base", "llm-document-classification"]
MULTISTAGE_PROJECTS = ["ai-ready-mlops", "mlops-model-registry"]
FORBIDDEN_DIRS = [
    "projects/pubmed-research",
    "projects/scotus-opinions",
    "sierra-genai-engineering",
]
MAKE_TARGETS = ["setup", "test", "lint", "audit", "demo"]


class Repo:
    """Read-only view of a repository (cached file listing and text reads)."""

    def __init__(self, root: Path, today: dt.date | None = None):
        self.root = root
        self.today = today or dt.datetime.now(tz=dt.UTC).date()
        self._files: list[str] | None = None

    def p(self, rel: str) -> Path:
        return self.root / rel

    def exists(self, rel: str) -> bool:
        return self.p(rel).exists()

    def text(self, rel: str) -> str:
        try:
            return self.p(rel).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return ""

    @property
    def files(self) -> list[str]:
        """Tracked plus untracked-but-not-ignored files (git ls-files -co), else a walk."""
        if self._files is None:
            out: list[str] | None = None
            try:
                r = subprocess.run(
                    ["git", "ls-files", "-co", "--exclude-standard"],
                    cwd=self.root,
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
                if r.returncode == 0 and r.stdout.strip():
                    out = r.stdout.splitlines()
            except (OSError, subprocess.SubprocessError):
                out = None
            if out is None:
                out = [
                    str(f.relative_to(self.root))
                    for f in self.root.rglob("*")
                    if f.is_file()
                    and ".git" not in f.parts
                    and "__pycache__" not in f.parts
                ]
            self._files = sorted(f for f in out if (self.root / f).exists())
        return self._files

    def projects(self) -> list[str]:
        d = self.p("projects")
        if not d.is_dir():
            return []
        return sorted(
            x.name for x in d.iterdir() if x.is_dir() and not x.name.startswith(".")
        )

    def workflows(self) -> list[str]:
        d = self.p(".github/workflows")
        if not d.is_dir():
            return []
        return sorted(x.name for x in d.iterdir() if x.suffix in {".yml", ".yaml"})

    def run(
        self,
        cmd: list[str],
        timeout: int = 600,
        env_extra: dict[str, str] | None = None,
    ):
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.update(env_extra or {})
        return subprocess.run(
            cmd,
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            check=False,
        )


# ---------------------------------------------------------------- phase 1


def c_license(r: Repo) -> Result:
    lic = r.text("LICENSE")
    if not lic:
        return False, "LICENSE missing: add an MIT LICENSE file at the repo root"
    if "MIT License" not in lic:
        return False, "LICENSE does not contain 'MIT License'"
    return True, ""


def c_license_badge(r: Repo) -> Result:
    m = re.search(r"License-([A-Za-z0-9.]+)", r.text("README.md"))
    if not m:
        return False, "README.md has no License-<name> badge"
    if f"{m.group(1)} License" not in r.text("LICENSE"):
        return (
            False,
            f"README badge says '{m.group(1)}' but LICENSE does not contain '{m.group(1)} License'",
        )
    return True, ""


def _exists_nonempty(name: str) -> Callable[[Repo], Result]:
    def check(r: Repo) -> Result:
        if not r.exists(name):
            return False, f"{name} missing: create it at the repo root"
        if not r.text(name).strip():
            return False, f"{name} is empty"
        return True, ""

    return check


def c_ci_pytest(r: Repo) -> Result:
    if not r.exists(".github/workflows/ci.yml"):
        return (
            False,
            ".github/workflows/ci.yml missing: add a PR/push workflow that runs pytest",
        )
    if "pytest" not in r.text(".github/workflows/ci.yml"):
        return False, "ci.yml does not invoke pytest"
    return True, ""


def c_no_push(r: Repo) -> Result:
    wfs = r.workflows()
    if not wfs:
        return False, "no workflows found under .github/workflows/"
    bad = []
    for w in wfs:
        body = r.text(f".github/workflows/{w}")
        for pat in ("git push", "git add -A", "git add --all"):
            if pat in body:
                bad.append(f"{w} contains '{pat}'")
    if bad:
        return False, "; ".join(bad) + " (bots must open PRs, never push)"
    return True, ""


def c_refresh_pr(r: Repo) -> Result:
    body = r.text(".github/workflows/data_refresh.yml") or r.text(
        ".github/workflows/data-refresh.yml"
    )
    if not body:
        return (
            False,
            "data-refresh workflow missing (data_refresh.yml / data-refresh.yml)",
        )
    if "create-pull-request" not in body:
        return (
            False,
            "data refresh workflow does not use peter-evans/create-pull-request",
        )
    return True, ""


def c_refresh_paths(r: Repo) -> Result:
    name = next(
        (
            n
            for n in ("data_refresh.yml", "data-refresh.yml")
            if r.exists(f".github/workflows/{n}")
        ),
        None,
    )
    if not name:
        return False, "data-refresh workflow missing"
    body = r.text(f".github/workflows/{name}")
    paths = sorted(set(re.findall(r"projects/[\w.\-*]+/data/[\w.\-/*]+", body)))
    if not paths:
        return (
            False,
            f"{name} writes no projects/<p>/data/<file> paths (nothing to verify)",
        )
    tracked = set(r.files)
    # a glob such as projects/*/data/** is satisfied when it matches any tracked file
    missing = [
        p
        for p in paths
        if not (
            any(fnmatch.fnmatchcase(t, p) for t in tracked)
            if "*" in p
            else p in tracked
        )
    ]
    if missing:
        return (
            False,
            f"{name} writes paths that are not tracked files: {', '.join(missing)}",
        )
    return True, ""


def c_pytest_runs(r: Repo) -> Result:
    try:
        res = r.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
            timeout=600,
        )
    except subprocess.TimeoutExpired:
        return False, "pytest timed out after 600s"
    if res.returncode == 0:
        return True, ""
    tail = (
        res.stdout.strip().splitlines()
        or res.stderr.strip().splitlines()
        or ["no output"]
    )[-1]
    hint = (
        " (exit 5 = no tests collected: convert print-style scripts to def test_*)"
        if res.returncode == 5
        else ""
    )
    return False, f"`python -m pytest -q` exited {res.returncode}: {tail}{hint}"


def c_has_pytest_tests(r: Repo) -> Result:
    for f in r.files:
        name = Path(f).name
        if (
            name.startswith("test_")
            and name.endswith(".py")
            and re.search(r"^def test_", r.text(f), re.MULTILINE)
        ):
            return True, ""
    return (
        False,
        "no test_*.py defines a top-level `def test_...` (print-style scripts are not pytest)",
    )


def c_no_dup_projects(r: Repo) -> Result:
    present = [d for d in FORBIDDEN_DIRS if r.p(d).is_dir()]
    if present:
        return False, "duplicate/nested dirs must be removed: " + ", ".join(present)
    return True, ""


def c_project_docs(r: Repo) -> Result:
    projs = r.projects()
    if not projs:
        return False, "projects/ has no project directories"
    bad = [
        f"{p}/{f}"
        for p in projs
        for f in ("README.md", "DATA_SOURCES.md")
        if not r.exists(f"projects/{p}/{f}")
    ]
    if bad:
        return False, "missing: " + ", ".join(bad)
    return True, ""


def c_readme_project_count(r: Repo) -> Result:
    head = "\n".join(r.text("README.md").splitlines()[:40])
    m = re.search(r"(\d+)\s+projects\b", head)
    if not m:
        return False, "README header has no 'N projects' claim to verify"
    claimed, actual = int(m.group(1)), len(r.projects())
    if claimed != actual:
        return False, f"README claims {claimed} projects but projects/ has {actual}"
    return True, ""


def count_pngs(r: Repo) -> int:
    pat = re.compile(r"^projects/[^/]+/(?:reports/)?figures/.*\.png$", re.IGNORECASE)
    return sum(1 for f in r.files if pat.match(f))


def c_readme_figure_count(r: Repo) -> Result:
    claims = [int(x) for x in re.findall(r"(\d+)\s+figures\b", r.text("README.md"))]
    if not claims:
        return False, "README has no 'N figures' claim to verify"
    actual = count_pngs(r)
    bad = sorted({c for c in claims if c != actual})
    if bad:
        return (
            False,
            f"README claims {bad} figures but projects/*/figures has {actual} PNGs",
        )
    return True, ""


def c_audit_script(r: Repo) -> Result:
    body = r.text("scripts/audit.py")
    if not body:
        return False, "scripts/audit.py missing"
    missing = [f"G{i}" for i in range(1, 11) if f"G{i} " not in body]
    if missing:
        return False, f"scripts/audit.py does not define gates {', '.join(missing)}"
    if not r.projects():
        return False, "no projects for the audit to cover"
    return True, ""


def c_no_inferred(r: Repo) -> Result:
    hits = []
    for f in r.files:
        if f.startswith("scripts/") and f.endswith(".py"):
            if f == "scripts/rate.py" or "/tests/" in f:
                continue
            if re.search(r"inferred", r.text(f), re.IGNORECASE):
                hits.append(f)
        elif re.fullmatch(r"(?:.*/)?10-gate-audit-[^/]*\.md", f) and re.search(
            r"inferred", r.text(f), re.IGNORECASE
        ):
            hits.append(f)
    if hits:
        return False, "'inferred' still present in: " + ", ".join(
            hits
        ) + " (every gate must be executable)"
    if not r.exists("scripts/audit.py"):
        return False, "scripts/audit.py missing, so no audit is machine-checked"
    return True, ""


# ---------------------------------------------------------------- phase 1b
# Real data only: no fabricated records, every dataset re-fetched by CI.

FAKE_CODE_SUFFIXES = {
    ".py",
    ".ipynb",
    ".sh",
    ".js",
    ".ts",
    ".sql",
    ".yml",
    ".yaml",
    ".toml",
}
FAKE_PATTERNS = [
    (re.compile(r"def\s+_?fallback_\w*"), "fallback_ function"),
    (re.compile(r"\bsynthetic\b", re.IGNORECASE), "'synthetic'"),
    (re.compile(r"\bplaceholder\b", re.IGNORECASE), "'placeholder'"),
    (re.compile(r"\bgenerated\s+data\b", re.IGNORECASE), "'generated data'"),
]
SCOTUS_PROJECT = "nlp-supreme-court-opinion-analysis"
REFRESH_SECRETS = [
    "CONGRESS_API_KEY",
    "COURTLISTENER_API_TOKEN",
    "NCBI_API_KEY",
    "CENSUS_API_KEY",
]


def _refresh_body(r: Repo) -> str:
    return r.text(".github/workflows/data-refresh.yml") or r.text(
        ".github/workflows/data_refresh.yml"
    )


def c_no_fake_data(r: Repo) -> Result:
    hits = []
    for f in r.files:
        parts = f.split("/")
        if parts[0] != "projects" or Path(f).suffix not in FAKE_CODE_SUFFIXES:
            continue
        if {"tests", "fixtures"} & set(parts):
            continue
        body = r.text(f)
        for pat, label in FAKE_PATTERNS:
            if pat.search(body):
                hits.append(f"{f} ({label})")
                break
    if hits:
        shown = ", ".join(hits[:8]) + (
            f" (+{len(hits) - 8} more)" if len(hits) > 8 else ""
        )
        return False, f"fabricated-data markers in code: {shown}"
    return True, ""


def c_no_unverified(r: Repo) -> Result:
    found = (
        sorted(
            str(d.relative_to(r.root))
            for d in r.p("projects").rglob("_unverified")
            if d.is_dir() or d.is_file()
        )
        if r.p("projects").is_dir()
        else []
    )
    if found:
        return False, f"delete quarantine dirs (real data only): {', '.join(found)}"
    return True, ""


def c_fetchers_and_metrics(r: Repo) -> Result:
    projs = [p for p in r.projects() if r.p(f"projects/{p}/data").is_dir()]
    if not projs:
        return False, "no projects with a data/ directory"
    bad = []
    files = set(r.files)
    for p in projs:
        if not any(
            re.fullmatch(rf"projects/{re.escape(p)}/src/fetch_[\w\-]+\.py", f)
            for f in files
        ):
            bad.append(f"{p}: no src/fetch_*.py")
        mpath = f"projects/{p}/reports/metrics.json"
        try:
            m = json.loads(r.text(mpath))
            if not isinstance(m, dict):
                raise TypeError("not an object")
        except (ValueError, TypeError):
            bad.append(f"{p}: reports/metrics.json missing or invalid")
            continue
        pending_ok = p == SCOTUS_PROJECT and "pending_ci_refresh" in m
        for key, alts in (
            ("n_records", ("n_records",)),
            ("endpoint|source", ("endpoint", "source")),
            ("fetched_at_utc", ("fetched_at_utc",)),
        ):
            vals = [m[a] for a in alts if a in m]
            if not vals:
                bad.append(f"{p}: metrics.json lacks {key}")
            elif not pending_ok and all(v in (None, "", "pending") for v in vals):
                bad.append(f"{p}: metrics.json {key} is empty/pending")
    if bad:
        return False, "; ".join(bad)
    return True, ""


def c_refresh_complete(r: Repo) -> Result:
    body = _refresh_body(r)
    if not body:
        return False, "data-refresh workflow missing"
    miss = [s for s in ["scripts/run_refresh.py", *REFRESH_SECRETS] if s not in body]
    if miss:
        return False, f"data-refresh workflow does not reference: {', '.join(miss)}"
    return True, ""


def c_refresh_no_push(r: Repo) -> Result:
    body = _refresh_body(r)
    if not body:
        return False, "data-refresh workflow missing"
    bad = [p for p in ("git push", "git add -A", "git add --all") if p in body]
    if bad:
        return False, f"data-refresh workflow contains {', '.join(bad)}"
    return True, ""


# ---------------------------------------------------------------- phase 2


def c_pyproject(r: Repo) -> Result:
    body = r.text("pyproject.toml")
    if not body:
        return False, "root pyproject.toml missing"
    if "[tool.uv.workspace]" not in body and "[project]" not in body:
        return False, "pyproject.toml has neither [tool.uv.workspace] nor [project]"
    return True, ""


def c_uvlock(r: Repo) -> Result:
    return (
        (True, "")
        if r.text("uv.lock").strip()
        else (False, "uv.lock missing or empty: run `uv lock`")
    )


def c_makefile(r: Repo) -> Result:
    body = r.text("Makefile")
    if not body:
        return False, "Makefile missing"
    missing = [
        t for t in MAKE_TARGETS if not re.search(rf"^{t}\s*:", body, re.MULTILINE)
    ]
    if missing:
        return False, "Makefile lacks targets: " + ", ".join(missing)
    return True, ""


def c_layout_script(r: Repo) -> Result:
    if not r.exists("scripts/check_layout.py"):
        return False, "scripts/check_layout.py missing"
    res = r.run(
        [sys.executable, "scripts/check_layout.py", "--root", str(r.root)], timeout=120
    )
    if res.returncode == 0:
        return True, ""
    lines = [ln for ln in res.stdout.splitlines() if ln.startswith("FAIL")]
    sample = "; ".join(ln[5:] for ln in lines[:3])
    return (
        False,
        f"check_layout.py exited {res.returncode} ({len(lines)} problems): {sample}",
    )


def c_no_joblib(r: Repo) -> Result:
    bad = [f for f in r.files if f.endswith(".joblib")]
    if bad:
        return (
            False,
            f"{len(bad)} .joblib file(s) in git, e.g. {bad[0]}: move to DVC/release assets",
        )
    return True, ""


def c_model_cards(r: Repo) -> Result:
    bad = []
    for p in r.projects():
        if r.p(f"projects/{p}/models").is_dir():
            cards = [
                f
                for f in r.files
                if re.match(
                    rf"projects/{re.escape(p)}/models/model_cards/[^/]+\.md$", f
                )
            ]
            if not cards:
                bad.append(p)
    if bad:
        return False, "no models/model_cards/*.md in: " + ", ".join(bad)
    return True, ""


def c_ruff(r: Repo) -> Result:
    targets = [t for t in ("scripts", "tests") if r.exists(t)]
    targets += [
        f"projects/{p}/src" for p in r.projects() if r.exists(f"projects/{p}/src")
    ]
    if not targets:
        return (
            False,
            "nothing to lint: scripts/ tests/ and project src/ are all missing",
        )
    exe = shutil.which("ruff")
    cmd = (
        [exe, "check", "--output-format", "concise", *targets]
        if exe
        else [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--output-format",
            "concise",
            *targets,
        ]
    )
    try:
        res = r.run(cmd, timeout=300, env_extra={"RUFF_NO_CACHE": "true"})
    except (OSError, subprocess.SubprocessError):
        return False, "ruff is not installed"
    if res.returncode == 0:
        return True, ""
    if "No module named ruff" in res.stderr:
        return False, "ruff is not installed"
    found = [ln for ln in res.stdout.splitlines() if re.match(r"\S+:\d+:\d+:", ln)]
    first = found[0] if found else (res.stdout.strip().splitlines() or ["?"])[-1]
    return False, f"ruff check failed ({max(len(found), 1)} finding(s)); first: {first}"


def c_governance(r: Repo) -> Result:
    base = "templates/governance"
    pkg = f"{base}/src/datagov/__init__.py"
    if not r.exists(pkg):
        return (
            False,
            f"{pkg} missing: governance template needs an importable datagov package",
        )
    tests = [f for f in r.files if f.startswith(f"{base}/tests/") and f.endswith(".py")]
    if not any(re.search(r"\bdatagov\b", r.text(f)) for f in tests):
        return False, f"no test under {base}/tests/ imports datagov"
    if not (r.exists(f"{base}/CODEOWNERS") or r.exists(f"{base}/.github/CODEOWNERS")):
        return False, f"{base}/CODEOWNERS missing"
    res = r.run(
        [sys.executable, "-c", "import datagov"],
        timeout=60,
        env_extra={"PYTHONPATH": str(r.p(f"{base}/src"))},
    )
    if res.returncode != 0:
        return (
            False,
            "`import datagov` fails with templates/governance/src on PYTHONPATH",
        )
    return True, ""


# ---------------------------------------------------------------- phase 3


def c_genai(proj: str) -> Callable[[Repo], Result]:
    def check(r: Repo) -> Result:
        base = f"projects/{proj}"
        if not r.p(base).is_dir():
            return False, f"{base} does not exist"
        golden = r.text(f"{base}/evals/golden.jsonl")
        rows = [ln for ln in golden.splitlines() if ln.strip()]
        if not rows:
            return False, f"{base}/evals/golden.jsonl missing or empty"
        try:
            for ln in rows:
                json.loads(ln)
        except ValueError:
            return False, f"{base}/evals/golden.jsonl has a non-JSON line"
        if not r.exists(f"{base}/evals/run_evals.py"):
            return False, f"{base}/evals/run_evals.py missing"
        try:
            metrics = json.loads(r.text(f"{base}/reports/metrics.json"))
        except ValueError:
            return False, f"{base}/reports/metrics.json missing or invalid JSON"
        blob = json.dumps(metrics).lower()
        if not ("recall" in blob or "accuracy" in blob):
            return False, f"{base}/reports/metrics.json has no recall or accuracy"
        if "latency" not in blob:
            return False, f"{base}/reports/metrics.json has no latency"
        return True, ""

    return check


def c_adrs(r: Repo) -> Result:
    n = len([f for f in r.files if re.match(r"docs/adr/[^/]+\.md$", f)])
    return (
        (True, "")
        if n >= 3
        else (False, f"docs/adr/ has {n} ADR file(s); need at least 3")
    )


def c_mkdocs(r: Repo) -> Result:
    return (True, "") if r.text("mkdocs.yml").strip() else (False, "mkdocs.yml missing")


def c_dockerfile(r: Repo) -> Result:
    body = r.text("Dockerfile")
    if not body:
        return False, "Dockerfile missing"
    problems = []
    if not re.search(r"^USER\s+(?!root\b|0\b)\S+", body, re.MULTILINE | re.IGNORECASE):
        problems.append("no non-root USER")
    if not re.search(r"^HEALTHCHECK\b", body, re.MULTILINE | re.IGNORECASE):
        problems.append("no HEALTHCHECK")
    cmd = re.findall(r"^(?:CMD|ENTRYPOINT)\s+(.*)$", body, re.MULTILINE)
    if not cmd:
        problems.append("no CMD/ENTRYPOINT")
    elif any(re.search(r"python\d?\W+(\"\s*,\s*\")?-c\b", c) for c in cmd):
        problems.append("CMD is a `python -c` one-liner, not a real entrypoint")
    return (False, "Dockerfile: " + ", ".join(problems)) if problems else (True, "")


def c_compose(r: Repo) -> Result:
    body = r.text("docker-compose.yml") or r.text("compose.yaml")
    if not body:
        return False, "docker-compose.yml missing"
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        return False, "PyYAML not installed; cannot parse docker-compose.yml"
    try:
        doc = yaml.safe_load(body)
    except yaml.YAMLError as exc:
        return False, f"docker-compose.yml does not parse: {exc}"
    services = (doc or {}).get("services") if isinstance(doc, dict) else None
    if not services:
        return False, "docker-compose.yml defines no services"
    bad = []
    for name, svc in services.items():
        svc = svc or {}
        build = svc.get("build")
        ctx = (
            build
            if isinstance(build, str)
            else (build or {}).get("context", ".")
            if build
            else None
        )
        if build is not None:
            cdir = r.p(str(ctx))
            if not cdir.is_dir():
                bad.append(f"{name}: build context {ctx} missing")
            else:
                df = (
                    (build or {}).get("dockerfile", "Dockerfile")
                    if isinstance(build, dict)
                    else "Dockerfile"
                )
                if not (cdir / df).is_file():
                    bad.append(f"{name}: {df} missing in build context")
        cmd = svc.get("command") or svc.get("entrypoint") or ""
        tokens = cmd if isinstance(cmd, list) else str(cmd).split()
        for tok in tokens:
            if str(tok).endswith(".py") and not r.exists(str(tok)):
                bad.append(f"{name}: command path {tok} does not exist")
    if bad:
        return False, "; ".join(bad[:4]) + (
            f" (+{len(bad) - 4} more)" if len(bad) > 4 else ""
        )
    return True, ""


def c_dvc(proj: str) -> Callable[[Repo], Result]:
    def check(r: Repo) -> Result:
        base = f"projects/{proj}"
        if not r.p(base).is_dir():
            return False, f"{base} does not exist"
        if r.exists(f"{base}/dvc.yaml"):
            return True, ""
        if re.search(
            r"dvc:\s*not used because", r.text(f"{base}/README.md"), re.IGNORECASE
        ):
            return True, ""
        return (
            False,
            f"{base}: add dvc.yaml or a README line 'dvc: not used because ...'",
        )

    return check


# ---------------------------------------------------------------- phase 4


def c_layout_in_ci(r: Repo) -> Result:
    return (
        (True, "")
        if "check_layout.py" in r.text(".github/workflows/ci.yml")
        else (False, "ci.yml does not invoke scripts/check_layout.py")
    )


def c_audit_in_ci(r: Repo) -> Result:
    return (
        (True, "")
        if "scripts/audit.py" in r.text(".github/workflows/ci.yml")
        else (False, "ci.yml does not run scripts/audit.py")
    )


def c_changelog(r: Repo) -> Result:
    body = r.text("CHANGELOG.md")
    if not body:
        return False, "CHANGELOG.md missing"
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", body):
        try:
            if dt.date(*map(int, m.groups())) >= r.today:
                return True, ""
        except ValueError:
            continue
    return False, f"CHANGELOG.md has no entry dated {r.today.isoformat()} or later"


def c_template_review(r: Repo) -> Result:
    return (
        (True, "")
        if r.text("docs/TEMPLATE_REVIEW.md").strip()
        else (False, "docs/TEMPLATE_REVIEW.md missing")
    )


Check = tuple[str, int, Callable[[Repo], Result]]
CHECKS: list[Check] = [
    ("P1.license_file", 1, c_license),
    ("P1.license_badge_matches", 1, c_license_badge),
    ("P1.CITATION.cff", 1, _exists_nonempty("CITATION.cff")),
    ("P1.SECURITY.md", 1, _exists_nonempty("SECURITY.md")),
    ("P1.CONTRIBUTING.md", 1, _exists_nonempty("CONTRIBUTING.md")),
    ("P1.ci_runs_pytest", 1, c_ci_pytest),
    ("P1.no_push_or_add_all", 1, c_no_push),
    ("P1.refresh_opens_pr", 1, c_refresh_pr),
    ("P1.refresh_paths_tracked", 1, c_refresh_paths),
    ("P1.pytest_passes", 1, c_pytest_runs),
    ("P1.pytest_style_tests_exist", 1, c_has_pytest_tests),
    ("P1.no_duplicate_projects", 1, c_no_dup_projects),
    ("P1.project_docs_present", 1, c_project_docs),
    ("P1.readme_project_count", 1, c_readme_project_count),
    ("P1.readme_figure_count", 1, c_readme_figure_count),
    ("P1.audit_script_G1-G10", 1, c_audit_script),
    ("P1.no_inferred_gates", 1, c_no_inferred),
    ("P1b.no_fabricated_data_in_code", 1, c_no_fake_data),
    ("P1b.no_unverified_dirs", 1, c_no_unverified),
    ("P1b.fetchers_and_metrics", 1, c_fetchers_and_metrics),
    ("P1b.refresh_runs_all_fetchers", 1, c_refresh_complete),
    ("P1b.refresh_no_push", 1, c_refresh_no_push),
    ("P2.pyproject_workspace", 2, c_pyproject),
    ("P2.uv_lock", 2, c_uvlock),
    ("P2.pre_commit_config", 2, _exists_nonempty(".pre-commit-config.yaml")),
    ("P2.makefile_targets", 2, c_makefile),
    ("P2.CODEOWNERS", 2, _exists_nonempty(".github/CODEOWNERS")),
    ("P2.dependabot", 2, _exists_nonempty(".github/dependabot.yml")),
    ("P2.pr_template", 2, _exists_nonempty(".github/PULL_REQUEST_TEMPLATE.md")),
    ("P2.env_example", 2, _exists_nonempty(".env.example")),
    ("P2.check_layout_passes", 2, c_layout_script),
    ("P2.no_joblib_in_git", 2, c_no_joblib),
    ("P2.model_cards", 2, c_model_cards),
    ("P2.ruff_clean", 2, c_ruff),
    ("P2.governance_template", 2, c_governance),
    *[(f"P3.genai_evals[{p}]", 3, c_genai(p)) for p in GENAI_PROJECTS],
    ("P3.adr_count>=3", 3, c_adrs),
    ("P3.mkdocs_yml", 3, c_mkdocs),
    ("P3.dockerfile_hardened", 3, c_dockerfile),
    ("P3.compose_valid", 3, c_compose),
    *[(f"P3.dvc_or_documented[{p}]", 3, c_dvc(p)) for p in MULTISTAGE_PROJECTS],
    ("P4.layout_check_in_ci", 4, c_layout_in_ci),
    ("P4.audit_in_ci", 4, c_audit_in_ci),
    ("P4.changelog_current", 4, c_changelog),
    ("P4.template_review_doc", 4, c_template_review),
]


def rate(root: Path, phase: int, today: dt.date | None = None) -> dict:
    repo = Repo(root, today)
    results = []
    for cid, ph, fn in CHECKS:
        if ph > phase:
            continue
        try:
            ok, reason = fn(repo)
        except Exception as exc:  # noqa: BLE001 # a crashing check is a failing check, never a crash
            ok, reason = False, f"check crashed: {type(exc).__name__}: {exc}"
        results.append(
            {"id": cid, "phase": ph, "passed": bool(ok), "reason": "" if ok else reason}
        )
    passed = sum(1 for x in results if x["passed"])
    total = len(results)
    score = round(1 + 4 * passed / total, 2) if total else 1.0
    exact = passed == total and total > 0
    return {
        "phase": phase,
        "score": 5.0 if exact else min(score, 4.99),
        "passed": passed,
        "total": total,
        "checks": results,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--phase", type=int, required=True, choices=[1, 2, 3, 4])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--today", type=dt.date.fromisoformat, default=None)
    args = ap.parse_args(argv)
    res = rate(args.root.resolve(), args.phase, args.today)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"{'CHECK':<36} RESULT")
        for c in res["checks"]:
            print(f"{c['id']:<36} {'PASS' if c['passed'] else 'FAIL'}")
        fails = [c for c in res["checks"] if not c["passed"]]
        if fails:
            print("\nFailing checks:")
            for c in fails:
                print(f"- {c['id']}: {c['reason']}")
        print(
            f"\nPhase {res['phase']} score: {res['score']:.2f} / 5.00  ({res['passed']}/{res['total']} checks)"
        )
    return 0 if res["score"] == 5.0 else 1


if __name__ == "__main__":
    sys.exit(main())

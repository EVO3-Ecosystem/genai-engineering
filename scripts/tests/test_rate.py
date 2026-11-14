from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rate
from _helpers import SCRIPTS, write

P1 = [c for c in rate.CHECKS if c[1] == 1]


def result(root: Path, cid: str, phase: int = 4, today=None):
    res = rate.rate(root, phase, today)
    return next(c for c in res["checks"] if c["id"] == cid)


def test_good_phase1_scores_exactly_five(repo1):
    res = rate.rate(repo1, 1)
    failing = [c for c in res["checks"] if not c["passed"]]
    assert not failing, failing
    assert res["score"] == 5.0
    assert res["passed"] == res["total"] == len(P1)


def test_cli_exit_codes_and_json(repo1):
    cmd = [sys.executable, str(SCRIPTS / "rate.py"), "--phase", "1", "--json", "--root"]
    ok = subprocess.run([*cmd, str(repo1)], capture_output=True, text=True, check=False)
    assert ok.returncode == 0
    assert json.loads(ok.stdout)["score"] == 5.0
    (repo1 / "LICENSE").unlink()
    bad = subprocess.run(
        [*cmd, str(repo1)], capture_output=True, text=True, check=False
    )
    assert bad.returncode == 1
    assert json.loads(bad.stdout)["score"] < 5.0


def test_score_formula(repo1):
    (repo1 / "LICENSE").unlink()  # fails license_file and license_badge_matches
    res = rate.rate(repo1, 1)
    assert res["passed"] == res["total"] - 2
    assert res["score"] == round(1 + 4 * res["passed"] / res["total"], 2)


def test_phases_are_cumulative(repo1):
    p1 = rate.rate(repo1, 1)["total"]
    assert rate.rate(repo1, 2)["total"] > p1
    assert rate.rate(repo1, 4)["total"] > rate.rate(repo1, 3)["total"]


def test_empty_repo_does_not_crash_and_fails_everything_sane(tmp_path):
    res = rate.rate(tmp_path, 4)
    assert res["score"] < 2.0
    assert not any("crashed" in c["reason"] for c in res["checks"])


# ---- one negative (mutation) case per phase-1 check family -------------------

MUTATIONS = {
    "P1.license_file": lambda r: write(r, "LICENSE", "Apache 2.0\n"),
    "P1.license_badge_matches": lambda r: (
        write(r, "LICENSE", "BSD License\n MIT License\n")
        and write(r, "README.md", "License-Apache badge 2 projects 2 figures\n")
    ),
    "P1.CITATION.cff": lambda r: (r / "CITATION.cff").unlink(),
    "P1.SECURITY.md": lambda r: (r / "SECURITY.md").unlink(),
    "P1.CONTRIBUTING.md": lambda r: (r / "CONTRIBUTING.md").unlink(),
    "P1.ci_runs_pytest": lambda r: write(
        r, ".github/workflows/ci.yml", "run: echo hi\n"
    ),
    "P1.no_push_or_add_all": lambda r: write(
        r, ".github/workflows/x.yml", "run: git add -A && git push\n"
    ),
    "P1.refresh_opens_pr": lambda r: write(
        r,
        ".github/workflows/data_refresh.yml",
        "run: echo projects/alpha/data/items.csv\n",
    ),
    "P1.refresh_paths_tracked": lambda r: write(
        r,
        ".github/workflows/data_refresh.yml",
        "create-pull-request\nrun: echo projects/alpha/data/trials.json\n",
    ),
    "P1.pytest_passes": lambda r: write(
        r, "projects/alpha/tests/test_data.py", "def test_bad():\n    assert False\n"
    ),
    "P1.pytest_style_tests_exist": lambda r: [
        write(r, "projects/alpha/tests/test_data.py", "print('script')\n"),
        write(r, "projects/beta/tests/test_data.py", "print('script')\n"),
    ],
    "P1.no_duplicate_projects": lambda r: write(
        r, "projects/pubmed-research/README.md"
    ),
    "P1.project_docs_present": lambda r: (
        r / "projects/alpha/DATA_SOURCES.md"
    ).unlink(),
    "P1.readme_project_count": lambda r: shutil.copytree(
        r / "projects/alpha", r / "projects/gamma"
    ),
    "P1.readme_figure_count": lambda r: (r / "projects/alpha/figures/a.png").unlink(),
    "P1.audit_script_G1-G10": lambda r: write(
        r, "scripts/audit.py", "GATES = ['G1 data']\n"
    ),
    "P1.no_inferred_gates": lambda r: write(
        r, "10-gate-audit-x.md", "G2 inferred from G1\n"
    ),
    "P1b.no_fabricated_data_in_code": lambda r: write(
        r, "projects/alpha/src/load.py", "def fallback_records():\n    return []\n"
    ),
    "P1b.no_unverified_dirs": lambda r: write(
        r, "projects/alpha/data/_unverified/x.csv"
    ),
    "P1b.fetchers_and_metrics": lambda r: (
        r / "projects/alpha/src/fetch_items.py"
    ).unlink(),
    "P1b.refresh_runs_all_fetchers": lambda r: write(
        r,
        ".github/workflows/data_refresh.yml",
        "create-pull-request\nrun: python scripts/run_refresh.py projects/alpha/data/items.csv\n",
    ),
    "P1b.refresh_no_push": lambda r: write(
        r,
        ".github/workflows/data_refresh.yml",
        (r / ".github/workflows/data_refresh.yml").read_text() + "  - run: git push\n",
    ),
}


def test_every_phase1_check_has_a_mutation():
    assert {c[0] for c in P1} == set(MUTATIONS)


@pytest.mark.parametrize("cid", sorted(MUTATIONS))
def test_phase1_mutation_fails_only_target(repo1, cid):
    MUTATIONS[cid](repo1)
    res = rate.rate(repo1, 1)
    by_id = {c["id"]: c for c in res["checks"]}
    assert not by_id[cid]["passed"], f"{cid} should fail after mutation"
    assert by_id[cid]["reason"], "failure must carry an actionable reason"
    assert res["score"] < 5.0


def test_no_vacuous_pass_on_empty_projects_dir(tmp_path):
    (tmp_path / "projects").mkdir()
    for cid in (
        "P1.project_docs_present",
        "P1.audit_script_G1-G10",
        "P1.readme_figure_count",
    ):
        assert not result(tmp_path, cid)["passed"]


def test_unit_figure_count_matches_reports_figures(repo1):
    write(repo1, "README.md", "License-MIT 2 projects 3 figures\n")
    (repo1 / "projects/beta/reports/figures").mkdir(parents=True)
    (repo1 / "projects/beta/reports/figures/b.png").write_bytes(b"x")
    assert result(repo1, "P1.readme_figure_count")["passed"]


def test_untracked_ignored_files_not_counted_when_git(repo1):
    from _helpers import git_init

    write(repo1, ".gitignore", "*.png\n")
    git_init(repo1)
    assert not result(repo1, "P1.readme_figure_count")["passed"]


# ---- phases 2-4 ---------------------------------------------------------------


def test_phase2_makefile_targets(tmp_path):
    write(tmp_path, "Makefile", "setup:\n\t@true\ntest:\n\t@true\n")
    r = result(tmp_path, "P2.makefile_targets")
    assert not r["passed"] and "lint" in r["reason"] and "demo" in r["reason"]
    write(tmp_path, "Makefile", "".join(f"{t}:\n\t@true\n" for t in rate.MAKE_TARGETS))
    assert result(tmp_path, "P2.makefile_targets")["passed"]


def test_phase2_pyproject_and_lock(tmp_path):
    assert not result(tmp_path, "P2.pyproject_workspace")["passed"]
    write(tmp_path, "pyproject.toml", "[tool.uv.workspace]\nmembers=['projects/*']\n")
    assert result(tmp_path, "P2.pyproject_workspace")["passed"]
    assert not result(tmp_path, "P2.uv_lock")["passed"]
    write(tmp_path, "uv.lock", "version = 1\n")
    assert result(tmp_path, "P2.uv_lock")["passed"]


def test_phase2_joblib_and_model_cards(tmp_path):
    write(tmp_path, "projects/p/models/m.joblib", "x")
    assert not result(tmp_path, "P2.no_joblib_in_git")["passed"]
    assert not result(tmp_path, "P2.model_cards")["passed"]
    (tmp_path / "projects/p/models/m.joblib").unlink()
    write(tmp_path, "projects/p/models/model_cards/m.md", "# card")
    assert result(tmp_path, "P2.no_joblib_in_git")["passed"]
    assert result(tmp_path, "P2.model_cards")["passed"]


def test_phase2_ruff(tmp_path):
    if not shutil.which("ruff"):
        pytest.skip("ruff not installed")
    write(tmp_path, "scripts/a.py", "import os\n")
    assert not result(tmp_path, "P2.ruff_clean")["passed"]
    write(tmp_path, "scripts/a.py", "x = 1\n")
    assert result(tmp_path, "P2.ruff_clean")["passed"]


def test_phase2_governance_template(tmp_path):
    base = "templates/governance"
    write(tmp_path, f"{base}/src/datagov/__init__.py", "VERSION = 1\n")
    assert not result(tmp_path, "P2.governance_template")["passed"]
    write(
        tmp_path,
        f"{base}/tests/test_x.py",
        "import datagov\n\ndef test_a():\n    assert datagov\n",
    )
    write(tmp_path, f"{base}/CODEOWNERS", "* @me\n")
    assert result(tmp_path, "P2.governance_template")["passed"]
    write(tmp_path, f"{base}/src/datagov/__init__.py", "raise RuntimeError\n")
    assert not result(tmp_path, "P2.governance_template")["passed"]


def test_phase2_layout_script_runs_in_target_repo(repo1):
    shutil.copy(SCRIPTS / "check_layout.py", repo1 / "scripts" / "check_layout.py")
    r = result(repo1, "P2.check_layout_passes")
    assert not r["passed"] and "root missing" in r["reason"]


def test_phase3_genai_eval(tmp_path):
    base = "projects/rag-knowledge-base"
    cid = "P3.genai_evals[rag-knowledge-base]"
    write(tmp_path, f"{base}/evals/golden.jsonl", '{"id": 1}\n')
    write(tmp_path, f"{base}/evals/run_evals.py", "pass\n")
    write(tmp_path, f"{base}/reports/metrics.json", '{"recall_at_5": 0.9}')
    r = result(tmp_path, cid)
    assert not r["passed"] and "latency" in r["reason"]
    write(
        tmp_path,
        f"{base}/reports/metrics.json",
        '{"recall_at_5": 0.9, "latency_p50_ms": 4}',
    )
    assert result(tmp_path, cid)["passed"]
    write(tmp_path, f"{base}/evals/golden.jsonl", "not json\n")
    assert not result(tmp_path, cid)["passed"]


def test_phase3_adr_mkdocs(tmp_path):
    for i in range(2):
        write(tmp_path, f"docs/adr/000{i}-x.md")
    assert not result(tmp_path, "P3.adr_count>=3")["passed"]
    write(tmp_path, "docs/adr/0003-x.md")
    assert result(tmp_path, "P3.adr_count>=3")["passed"]
    assert not result(tmp_path, "P3.mkdocs_yml")["passed"]
    write(tmp_path, "mkdocs.yml", "site_name: x\n")
    assert result(tmp_path, "P3.mkdocs_yml")["passed"]


GOOD_DOCKER = (
    "FROM python:3.12-slim\nUSER app\nHEALTHCHECK CMD curl -f http://localhost/ || exit 1\n"
    'CMD ["streamlit", "run", "app.py"]\n'
)


def test_phase3_dockerfile(tmp_path):
    cid = "P3.dockerfile_hardened"
    write(tmp_path, "Dockerfile", GOOD_DOCKER)
    assert result(tmp_path, cid)["passed"]
    write(tmp_path, "Dockerfile", GOOD_DOCKER.replace("USER app\n", ""))
    assert "USER" in result(tmp_path, cid)["reason"]
    write(tmp_path, "Dockerfile", GOOD_DOCKER.replace("USER app", "USER root"))
    assert not result(tmp_path, cid)["passed"]
    write(tmp_path, "Dockerfile", GOOD_DOCKER.replace("HEALTHCHECK", "#H"))
    assert "HEALTHCHECK" in result(tmp_path, cid)["reason"]
    write(
        tmp_path,
        "Dockerfile",
        GOOD_DOCKER.replace(
            '["streamlit", "run", "app.py"]', '["python", "-c", "print(1)"]'
        ),
    )
    assert "python -c" in result(tmp_path, cid)["reason"]


def test_phase3_compose(tmp_path):
    yaml = pytest.importorskip("yaml")
    assert yaml
    write(tmp_path, "Dockerfile", GOOD_DOCKER)
    write(tmp_path, "app/dash.py", "x = 1\n")
    comp = "services:\n  web:\n    build: .\n    command: streamlit run app/dash.py\n"
    write(tmp_path, "docker-compose.yml", comp)
    assert result(tmp_path, "P3.compose_valid")["passed"]
    write(tmp_path, "docker-compose.yml", comp.replace("app/dash.py", "app/missing.py"))
    assert "missing.py" in result(tmp_path, "P3.compose_valid")["reason"]
    write(tmp_path, "docker-compose.yml", "services: [\n")
    assert not result(tmp_path, "P3.compose_valid")["passed"]


def test_phase3_dvc(tmp_path):
    cid = "P3.dvc_or_documented[ai-ready-mlops]"
    write(tmp_path, "projects/ai-ready-mlops/README.md", "# x\n")
    assert not result(tmp_path, cid)["passed"]
    write(
        tmp_path,
        "projects/ai-ready-mlops/README.md",
        "DVC: not used because single stage\n",
    )
    assert result(tmp_path, cid)["passed"]
    write(tmp_path, "projects/ai-ready-mlops/README.md", "# x\n")
    write(tmp_path, "projects/ai-ready-mlops/dvc.yaml", "stages: {}\n")
    assert result(tmp_path, cid)["passed"]


def test_phase4(tmp_path, today):
    for cid in (
        "P4.layout_check_in_ci",
        "P4.audit_in_ci",
        "P4.changelog_current",
        "P4.template_review_doc",
    ):
        assert not result(tmp_path, cid, today=today)["passed"]
    write(
        tmp_path,
        ".github/workflows/ci.yml",
        "run: python scripts/check_layout.py\nrun: python scripts/audit.py\n",
    )
    write(tmp_path, "docs/TEMPLATE_REVIEW.md", "# review\n")
    write(tmp_path, "CHANGELOG.md", "## [1.0] - 2026-11-13\n")
    assert not result(tmp_path, "P4.changelog_current", today=today)["passed"]
    write(tmp_path, "CHANGELOG.md", "## [1.0] - 2026-11-14\n")
    for cid in (
        "P4.layout_check_in_ci",
        "P4.audit_in_ci",
        "P4.changelog_current",
        "P4.template_review_doc",
    ):
        assert result(tmp_path, cid, today=today)["passed"]


def test_today_default_is_a_date():
    assert isinstance(rate.Repo(Path(".")).today, dt.date)


def test_rate_py_is_self_clean():
    """The rater itself must not contain 'inferred' in logic outside its own check."""
    src = (SCRIPTS / "audit.py").read_text()
    assert not re.search(r"inferred", src, re.IGNORECASE)


# ---- phase 1b details ------------------------------------------------------------


@pytest.mark.parametrize(
    "code",
    [
        "# synthetic sample\n",
        "x = 'Placeholder text'\n",
        "print('generated data')\n",
        "def fallback_papers():\n    pass\n",
    ],
)
def test_p1b_fake_patterns_detected(repo1, code):
    write(repo1, "projects/alpha/src/mod.py", code)
    assert not result(repo1, "P1b.no_fabricated_data_in_code")["passed"]


def test_p1b_fake_patterns_ignored_in_tests_and_markdown(repo1):
    write(repo1, "projects/alpha/tests/fixtures/f.py", "x = 'synthetic'\n")
    write(repo1, "projects/alpha/tests/test_y.py", "# placeholder\n")
    write(repo1, "projects/alpha/NOTES.md", "synthetic placeholder\n")
    assert result(repo1, "P1b.no_fabricated_data_in_code")["passed"]


def test_p1b_metrics_keys_and_pending_rule(repo1):
    cid = "P1b.fetchers_and_metrics"
    write(
        repo1, "projects/alpha/reports/metrics.json", '{"n_records": 3, "source": "s"}'
    )
    assert "fetched_at_utc" in result(repo1, cid)["reason"]
    write(repo1, "projects/alpha/reports/metrics.json", "not json")
    assert not result(repo1, cid)["passed"]
    pend = (
        '{"n_records": "pending", "endpoint": "pending", "fetched_at_utc": "pending"%s}'
    )
    sc = "projects/nlp-supreme-court-opinion-analysis"
    make_scotus = lambda extra: (
        write(repo1, f"{sc}/data/x.csv"),
        write(repo1, f"{sc}/src/fetch_opinions.py"),
        write(repo1, f"{sc}/reports/metrics.json", pend % extra),
    )
    make_scotus("")
    assert "nlp-supreme-court-opinion-analysis" in result(repo1, cid)["reason"]
    make_scotus(', "pending_ci_refresh": "awaiting token"')
    assert "supreme" not in result(repo1, cid)["reason"]
    # pending is never allowed for other projects, even with the note
    write(
        repo1,
        "projects/alpha/reports/metrics.json",
        pend % ', "pending_ci_refresh": "x"',
    )
    assert "alpha" in result(repo1, cid)["reason"]


def test_p1b_unverified_dir_detected_even_when_empty(repo1):
    (repo1 / "projects/alpha/data/_unverified").mkdir()
    assert not result(repo1, "P1b.no_unverified_dirs")["passed"]


@pytest.mark.parametrize("secret", rate.REFRESH_SECRETS)
def test_p1b_each_secret_required(repo1, secret):
    wf = repo1 / ".github/workflows/data_refresh.yml"
    wf.write_text(wf.read_text().replace(secret, "REMOVED"))
    r = result(repo1, "P1b.refresh_runs_all_fetchers")
    assert not r["passed"] and secret in r["reason"]


def test_refresh_glob_paths_match_tracked_files(repo1):
    wf = repo1 / ".github/workflows/data_refresh.yml"
    wf.write_text("create-pull-request\nadd-paths: projects/*/data/**\n")
    assert result(repo1, "P1.refresh_paths_tracked")["passed"]
    wf.write_text(
        "create-pull-request\nadd-paths: projects/*/nodata/**\nprojects/*/data/**\n"
    )
    assert result(repo1, "P1.refresh_paths_tracked")["passed"]

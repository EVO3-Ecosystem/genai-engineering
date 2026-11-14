from __future__ import annotations

import json
import subprocess
import sys

from _helpers import SCRIPTS, write


def run(root, *extra):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "run_refresh.py"), "--root", str(root), *extra],
        capture_output=True,
        text=True,
        check=False,
    )


def test_discovers_runs_all_and_fails_if_any_fails(tmp_path):
    write(tmp_path, "projects/a/src/fetch_ok.py", "print('ok')\n")
    write(tmp_path, "projects/b/src/fetch_bad.py", "import sys\nsys.exit(3)\n")
    write(tmp_path, "projects/b/generate_figures.py", "open('fig_ran','w')\n")
    write(tmp_path, "projects/a/generate_figures.py", "open('fig_ran','w')\n")
    write(
        tmp_path, "projects/c/src/helper.py", "raise SystemExit(9)\n"
    )  # not a fetcher
    r = run(tmp_path)
    assert r.returncode == 1
    s = json.loads((tmp_path / "reports/refresh_summary.json").read_text())
    by = {(x["project"], x["kind"]): x for x in s["steps"]}
    assert by[("a", "fetch")]["status"] == "ok"
    assert by[("b", "fetch")]["exit_code"] == 3
    assert by[("a", "figures")]["status"] == "ok"
    assert by[("b", "figures")]["status"] == "skipped"  # no figures from failed fetch
    assert (tmp_path / "projects/a/fig_ran").exists()
    assert not (tmp_path / "projects/b/fig_ran").exists()
    assert not any(x["project"] == "c" for x in s["steps"])
    assert s["ok"] is False and s["fetchers_found"] == 2 and s["fetchers_failed"] == 1


def test_all_ok_exits_zero_and_forwards_flags(tmp_path):
    write(
        tmp_path,
        "projects/a/src/fetch_x.py",
        "import sys\nassert sys.argv[1:] == ['--dry-run', '--max-results', '5']\n",
    )
    r = run(tmp_path, "--dry-run", "--max-results", "5")
    assert r.returncode == 0, r.stdout + r.stderr


def test_no_fetchers_is_a_failure(tmp_path):
    (tmp_path / "projects").mkdir()
    assert run(tmp_path).returncode == 1


def test_post_steps_found_in_src_and_run_in_order(tmp_path):
    write(tmp_path, "projects/a/src/fetch_x.py", "print('ok')\n")
    write(
        tmp_path, "projects/a/src/compute_metrics.py", "open('order','a').write('m')\n"
    )
    write(
        tmp_path, "projects/a/src/generate_figures.py", "open('order','a').write('f')\n"
    )
    r = run(tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (tmp_path / "projects/a/order").read_text() == "mf"  # metrics, then figures


def test_failed_post_step_skips_later_ones_and_fails_run(tmp_path):
    write(tmp_path, "projects/a/src/fetch_x.py", "print('ok')\n")
    write(tmp_path, "projects/a/src/compute_metrics.py", "raise SystemExit(4)\n")
    write(tmp_path, "projects/a/src/generate_figures.py", "open('fig_ran', 'w')\n")
    r = run(tmp_path)
    assert r.returncode == 1
    assert not (tmp_path / "projects/a/fig_ran").exists()

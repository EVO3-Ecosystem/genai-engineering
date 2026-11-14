"""Total data refresh: discover and run every projects/*/src/fetch_*.py.

Usage: python scripts/run_refresh.py [--dry-run] [--max-results N] [--only SUBSTR]
                                     [--no-figures] [--timeout SEC]

For each project, every fetcher runs (cwd = the project dir, repo root on PYTHONPATH);
one failure never stops the others. If all of a project's fetchers succeed, its
generate_figures.py (when present) is run too. Writes reports/refresh_summary.json,
appends a table to $GITHUB_STEP_SUMMARY when set, and exits 1 if any step failed
(or if no fetcher was found at all). Fetchers must read keys from the environment
and exit non-zero on failure; nothing here fabricates or pads data.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAIL = 1500


def discover(root: Path, only: str | None = None) -> dict[str, list[Path]]:
    """Map project name -> sorted fetcher scripts."""
    found: dict[str, list[Path]] = {}
    for proj in sorted((root / "projects").glob("*/")):
        fetchers = sorted((proj / "src").glob("fetch_*.py"))
        if only:
            fetchers = [f for f in fetchers if only in str(f)]
        if fetchers:
            found[proj.name] = fetchers
    return found


def run_step(cmd: list[str], cwd: Path, timeout: int) -> dict:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        filter(None, [str(ROOT), env.get("PYTHONPATH", "")])
    )
    t0 = time.monotonic()
    try:
        r = subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        code, out = r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired as exc:
        code, out = 124, f"timed out after {timeout}s\n{exc.stdout or ''}"
    except OSError as exc:
        code, out = 127, str(exc)
    return {
        "exit_code": code,
        "status": "ok" if code == 0 else "failed",
        "seconds": round(time.monotonic() - t0, 1),
        "log_tail": out[-TAIL:],
    }


def refresh(root: Path, args: argparse.Namespace) -> dict:
    steps: list[dict] = []
    plan = discover(root, args.only)
    flags: list[str] = []
    if args.dry_run:
        flags.append("--dry-run")
    if args.max_results is not None:
        flags += ["--max-results", str(args.max_results)]
    for proj, fetchers in plan.items():
        pdir = root / "projects" / proj
        proj_ok = True
        for f in fetchers:
            rel = f.relative_to(pdir)
            print(f"::group::{proj} {rel}", flush=True)
            res = run_step([sys.executable, str(rel), *flags], pdir, args.timeout)
            print(res["log_tail"], flush=True)
            print("::endgroup::", flush=True)
            proj_ok &= res["exit_code"] == 0
            steps.append({"project": proj, "kind": "fetch", "script": str(rel), **res})
        # Post-fetch steps, run in this order when present: metrics first, then
        # figures. Projects keep these either at the project root or in src/.
        post_scripts = [
            p
            for p in (
                pdir / "src" / "compute_metrics.py",
                pdir / "src" / "analyze.py",
                pdir / "src" / "train_classifier.py",
                pdir / "src" / "build_index.py",
                pdir / "evals" / "run_evals.py",
                pdir / "src" / "render_docs.py",
                pdir / "generate_figures.py",
                pdir / "src" / "generate_figures.py",
            )
            if p.exists()
        ]
        if post_scripts and not args.no_figures and not args.dry_run:
            for figs in post_scripts:
                rel = figs.relative_to(pdir)
                if proj_ok:
                    res = run_step([sys.executable, str(rel)], pdir, args.timeout)
                    print(res["log_tail"], flush=True)
                    proj_ok &= res["exit_code"] == 0
                else:
                    res = {
                        "exit_code": None,
                        "status": "skipped",
                        "seconds": 0,
                        "log_tail": "earlier step failed; not rebuilt from stale data",
                    }
                steps.append(
                    {"project": proj, "kind": "figures", "script": str(rel), **res}
                )
    failed = [s for s in steps if s["status"] == "failed"]
    fetch_n = sum(1 for s in steps if s["kind"] == "fetch")
    return {
        "generated_at_utc": dt.datetime.now(tz=dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dry_run": bool(args.dry_run),
        "fetchers_found": fetch_n,
        "fetchers_failed": sum(1 for s in failed if s["kind"] == "fetch"),
        "ok": fetch_n > 0 and not failed,
        "steps": steps,
    }


def markdown(summary: dict) -> str:
    lines = [
        "## Data refresh",
        "",
        "| Project | Step | Script | Status | Seconds |",
        "|---|---|---|---|---|",
    ]
    for s in summary["steps"]:
        mark = {"ok": "ok", "failed": "FAILED", "skipped": "skipped"}[s["status"]]
        lines.append(
            f"| {s['project']} | {s['kind']} | {s['script']} | {mark} | {s['seconds']} |"
        )
    if not summary["fetchers_found"]:
        lines.append("\nNo fetchers discovered.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument(
        "--dry-run", action="store_true", help="forward --dry-run; skip figures"
    )
    ap.add_argument("--max-results", type=int, default=None)
    ap.add_argument(
        "--only", default=None, help="only fetchers whose path contains this text"
    )
    ap.add_argument("--no-figures", action="store_true")
    ap.add_argument(
        "--timeout", type=int, default=1800, help="per-step timeout, seconds"
    )
    args = ap.parse_args(argv)
    summary = refresh(args.root.resolve(), args)
    out = args.root.resolve() / "reports" / "refresh_summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    md = markdown(summary)
    print(md)
    gh = os.environ.get("GITHUB_STEP_SUMMARY")
    if gh:
        with open(gh, "a", encoding="utf-8") as fh:
            fh.write(md)
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

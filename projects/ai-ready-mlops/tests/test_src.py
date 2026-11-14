import importlib
import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

MODULES = ["model_registry", "drift_detector", "monitor", "ab_test", "deploy", "retrain_pipeline", "bls_data", "fetch_bls"]


@pytest.fixture
def src_pkg(project_root, monkeypatch):
    """Import this project's `src` package without clashing with other projects' `src`."""
    for name in [m for m in sys.modules if m == "src" or m.startswith("src.")]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.syspath_prepend(str(project_root))
    yield
    for name in [m for m in sys.modules if m == "src" or m.startswith("src.")]:
        sys.modules.pop(name, None)


@pytest.fixture
def real_features(src_pkg, data_dir):
    csv = data_dir / "bls_series.csv"
    if not csv.exists():
        pytest.fail("data/bls_series.csv missing: run `python src/fetch_bls.py` (no fallback data is used)")
    from src.bls_data import build_features, load_series

    return build_features(load_series(csv))


@pytest.mark.parametrize("module", MODULES)
def test_module_imports(src_pkg, module):
    importlib.import_module(f"src.{module}")


@pytest.mark.parametrize("module", MODULES)
def test_import_has_no_filesystem_side_effects(project_root, tmp_path, module):
    env = {**__import__("os").environ, "PYTHONPATH": str(project_root), "PYTHONDONTWRITEBYTECODE": "1"}
    before = {p for p in project_root.rglob("*") if "__pycache__" not in p.parts}
    r = subprocess.run([sys.executable, "-c", f"import src.{module}"], cwd=tmp_path, env=env, capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stderr
    assert list(tmp_path.iterdir()) == []
    after = {p for p in project_root.rglob("*") if "__pycache__" not in p.parts}
    assert after == before


def test_classify_thresholds(src_pkg):
    from src.drift_detector import classify_ks, classify_psi

    assert classify_psi(0.05) == "stable"
    assert classify_psi(0.2) == "warning"
    assert classify_psi(0.3) == "critical"
    assert classify_psi(0.2, warning=0.3, critical=0.5) == "stable"
    assert classify_ks(0.01) == "drift"
    assert classify_ks(0.5) == "stable"


def test_psi_of_a_window_with_itself_is_zero(real_features):
    from src.bls_data import window
    from src.drift_detector import calculate_psi, ks_test

    w = window(real_features, ("2016-02", "2019-12"))["unemployment_rate"].to_numpy()
    assert calculate_psi(w, w, 5) == pytest.approx(0.0, abs=1e-9)
    stat, p = ks_test(w, w)
    assert stat == 0 and p == 1


def test_parser_on_real_trimmed_bls_fixture(src_pkg, project_root):
    from src.fetch_bls import parse_connector_payload, to_wide, unpublished

    payload = json.loads((project_root / "tests/fixtures/bls_connector_sample.json").read_text())
    long_df = parse_connector_payload(payload)
    names = {"LNS14000000": "unemployment_rate", "CES0000000001": "nonfarm_payrolls"}
    with pytest.raises(Exception, match="gaps"):  # fixture is two disjoint real excerpts
        to_wide(long_df, names)
    wide = pd.concat([to_wide(long_df[long_df["date"].dt.year == y], names) for y in (2020, 2025)])
    # published BLS values: unemployment rate Feb 2020 3.5, Apr 2020 14.8
    assert wide.loc["2020-02-01", "unemployment_rate"] == 3.5
    assert wide.loc["2020-04-01", "unemployment_rate"] == 14.8
    # Oct 2025 had no BLS release (lapse in appropriations): stays NaN, not filled
    assert np.isnan(wide.loc["2025-10-01", "unemployment_rate"])
    assert unpublished(wide)["unemployment_rate"] == ["2025-10"]


def test_api_failure_is_loud(src_pkg):
    from src.fetch_bls import BLSFetchError, parse_api_response

    with pytest.raises(BLSFetchError):
        parse_api_response({"status": "REQUEST_NOT_PROCESSED", "message": ["daily threshold reached"], "Results": {}})


def test_dry_run_exits_zero_without_writing(project_root, tmp_path):
    r = subprocess.run([sys.executable, str(project_root / "src/fetch_bls.py"), "--dry-run"],
                       cwd=tmp_path, capture_output=True, text=True, check=False)
    assert r.returncode == 0 and "dry-run" in r.stdout
    assert list(tmp_path.iterdir()) == []


def test_real_data_shape(real_features, data_dir):
    meta = json.loads((data_dir / "bls_fetch_meta.json").read_text())
    assert len(real_features) == meta["n_records"] >= 100
    assert real_features["unemployment_rate"].max() == pytest.approx(14.8)  # April 2020


def test_covid_era_drift_exceeds_training_era(real_features, src_pkg):
    from src.bls_data import FEATURES, load_config, window, windows
    from src.drift_detector import compare_windows

    cfg = load_config()
    w = windows(cfg)
    base = window(real_features, w["train"])
    train_era = compare_windows(window(real_features, w["train_ref_a"]), window(real_features, w["train_ref_b"]), FEATURES, cfg["drift"])
    covid = compare_windows(base, window(real_features, w["covid_shock"]), FEATURES, cfg["drift"])
    assert covid["mean_psi"] > train_era["mean_psi"]
    assert covid["overall_alert"] == "critical"
    assert covid["features"]["payroll_mom_pct"]["psi"] > cfg["drift"]["psi_critical"]
    assert covid["features"]["payroll_mom_pct"]["ks_status"] == "drift"


def test_registry_roundtrip_and_promotion(src_pkg, tmp_path, real_features):
    from src.bls_data import FEATURES, TARGET, window
    from src.model_registry import ModelRegistry
    from src.retrain_pipeline import make_model

    train = window(real_features, ("2016-02", "2019-12"), need_target=True)
    reg = ModelRegistry(str(tmp_path / "r.db"))
    ids = []
    for kind in ("ridge", "random_forest"):
        rid = reg.start_run("t", kind, {"seed": 42})
        reg.save_model(rid, make_model(kind, 42).fit(train[FEATURES], train[TARGET]))
        ids.append(rid)
    assert [reg.get_run(i)["version"] for i in ids] == ["0.0.1", "0.0.1"]  # versioned per model name
    reg.promote("t", ids[0], reason="r")
    reg.promote("t", ids[1], reason="r2")
    assert reg.get_production_run("t")["id"] == ids[1]
    assert reg.get_run(ids[0])["tags"]["stage"] == "archived"
    assert reg.load_model(ids[0]).predict(train[FEATURES].iloc[:1]).shape == (1,)


def test_ab_decision_rule(src_pkg, tmp_path):
    from src.ab_test import ABTestFramework
    from src.model_registry import ModelRegistry

    ab = ABTestFramework(ModelRegistry(str(tmp_path / "r.db")), 0.05, 0.05)
    control = np.array([0.5, 0.4, 0.6, 0.5, 0.7, 0.4, 0.5, 0.6, 0.5, 0.4])
    assert ab.analyze(control, control * 0.5)["promote_candidate"] is True
    assert ab.analyze(control, control * 1.5)["promote_candidate"] is False
    assert ab.analyze(control, control)["promote_candidate"] is False


def test_monitor_replay_uses_real_months(real_features, src_pkg):
    from src.bls_data import FEATURES, TARGET, window
    from src.monitor import ReplayMonitor
    from src.retrain_pipeline import make_model

    train = window(real_features, ("2016-02", "2019-12"), need_target=True)
    model = make_model("ridge", 42).fit(train[FEATURES], train[TARGET])
    mon_df = window(real_features, ("2020-01", "2021-12"), need_target=True)
    out = ReplayMonitor(6, 2.0).replay(model, mon_df)
    assert len(out) == len(mon_df) and pd.Index(out.index).equals(pd.Index(mon_df.index))
    assert (out["latency_ms"] > 0).all()
    summary = ReplayMonitor(6, 2.0).alerts(out, 0.13)
    assert summary["n_alert_months"] > 0  # COVID shock breaches the config threshold

import importlib
import sys

import numpy as np
import pytest

MODULES = ["model_registry", "drift_detector", "monitor", "ab_test", "deploy", "retrain_pipeline"]


@pytest.fixture
def src_pkg(project_root, monkeypatch):
    """Import this project's `src` package without clashing with other projects' `src`."""
    for name in [m for m in sys.modules if m == "src" or m.startswith("src.")]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.syspath_prepend(str(project_root))
    yield
    for name in [m for m in sys.modules if m == "src" or m.startswith("src.")]:
        sys.modules.pop(name, None)


@pytest.mark.parametrize("module", MODULES)
def test_module_imports(src_pkg, module):
    importlib.import_module(f"src.{module}")


def test_psi_identical_distributions_is_stable(src_pkg):
    from src.drift_detector import calculate_psi, classify_psi

    rng = np.random.default_rng(42)
    a = rng.normal(0, 1, 5000)
    b = rng.normal(0, 1, 5000)
    psi = calculate_psi(a, b)
    assert 0 <= psi < 0.1, f"PSI for same distribution should be < 0.1, got {psi}"
    assert classify_psi(psi) == "stable"


def test_psi_shifted_distribution_is_critical(src_pkg):
    from src.drift_detector import calculate_psi, classify_ks, classify_psi, ks_test

    rng = np.random.default_rng(42)
    a = rng.normal(0, 1, 5000)
    b = rng.normal(3, 1, 5000)
    psi = calculate_psi(a, b)
    assert psi > 0.25, f"PSI for shifted distribution should be > 0.25, got {psi}"
    assert classify_psi(psi) == "critical"
    stat, p = ks_test(a, b)
    assert stat > 0.5 and classify_ks(p) == "drift"


def test_classify_thresholds(src_pkg):
    from src.drift_detector import classify_ks, classify_psi

    assert classify_psi(0.05) == "stable"
    assert classify_psi(0.2) == "warning"
    assert classify_psi(0.3) == "critical"
    assert classify_ks(0.01) == "drift"
    assert classify_ks(0.5) == "stable"


@pytest.mark.parametrize("module", MODULES)
def test_import_has_no_filesystem_side_effects(project_root, tmp_path, module):
    import subprocess

    env = {**__import__("os").environ, "PYTHONPATH": str(project_root), "PYTHONDONTWRITEBYTECODE": "1"}
    before = {p for p in project_root.rglob("*") if "__pycache__" not in p.parts}
    r = subprocess.run(
        [sys.executable, "-c", f"import src.{module}"],
        cwd=tmp_path, env=env, capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr
    assert list(tmp_path.iterdir()) == []
    after = {p for p in project_root.rglob("*") if "__pycache__" not in p.parts}
    assert after == before

"""Shared pytest fixtures for the repository."""

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def projects_dir(repo_root: Path) -> Path:
    return repo_root / "projects"


@pytest.fixture
def project_root(request: pytest.FixtureRequest) -> Path:
    """Project directory that owns the running test file (projects/<name>/tests/x.py)."""
    return Path(request.path).resolve().parent.parent


@pytest.fixture
def data_dir(project_root: Path) -> Path:
    return project_root / "data"


@pytest.fixture
def figures_dir(project_root: Path) -> Path:
    return project_root / "figures"

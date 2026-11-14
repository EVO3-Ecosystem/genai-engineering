"""Repository-wide integrity checks over every project under projects/."""

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECTS = sorted(p for p in (REPO_ROOT / "projects").iterdir() if p.is_dir()) if (REPO_ROOT / "projects").is_dir() else []
IMG_RE = re.compile(r"!\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")


def _ids(paths):
    return [p.name for p in paths]


def test_projects_exist():
    assert PROJECTS, "no project directories found under projects/"


@pytest.mark.parametrize("project", PROJECTS, ids=_ids(PROJECTS))
def test_project_has_readme(project: Path):
    assert (project / "README.md").is_file(), f"{project.name}: README.md missing"


@pytest.mark.parametrize("project", PROJECTS, ids=_ids(PROJECTS))
def test_project_has_data_sources(project: Path):
    assert (project / "DATA_SOURCES.md").is_file(), f"{project.name}: DATA_SOURCES.md missing"


@pytest.mark.parametrize("project", PROJECTS, ids=_ids(PROJECTS))
def test_readme_image_links_resolve(project: Path):
    readme = project / "README.md"
    if not readme.is_file():
        pytest.fail(f"{project.name}: README.md missing")
    text = readme.read_text(encoding="utf-8")
    broken = []
    for target in IMG_RE.findall(text):
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.IGNORECASE) or target.startswith("#"):
            continue  # external URL / data URI / anchor
        rel = target.split("#")[0].split("?")[0]
        if rel.startswith("/"):
            path = REPO_ROOT / rel.lstrip("/")
        else:
            path = project / rel
        if not path.exists():
            broken.append(target)
    assert not broken, f"{project.name}: broken README image links: {broken}"

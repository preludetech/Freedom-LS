"""Tests for the script `/sdd:start` uses to carry gitignored local config into a new worktree.

This test assumes `claude_plugins/` sits at the project root, so the script it exercises is
`claude_plugins/sdd/scripts/copy_local_config.sh`. No database or git repository is needed: every
case builds a source and a target directory under `tmp_path` and runs the script by subprocess.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "claude_plugins" / "sdd" / "scripts" / "copy_local_config.sh"


def _run_script(source: Path, target: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [str(SCRIPT), str(source), str(target)],
        capture_output=True,
        text=True,
        check=False,
    )


def _write(root: Path, relative_path: str, content: str) -> Path:
    path = root / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "source"
    path.mkdir()
    return path


@pytest.fixture
def target(tmp_path: Path) -> Path:
    path = tmp_path / "target"
    path.mkdir()
    return path


def _files_under(root: Path) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}


def test_copies_settings_and_plugin_configs_to_the_same_relative_path(
    source: Path, target: Path
) -> None:
    _write(source, ".claude/settings.local.json", '{"a": 1}')
    _write(source, ".claude/alpha/config.local.md", "alpha")
    _write(source, ".claude/beta/config.local.md", "beta")

    result = _run_script(source, target)

    assert result.returncode == 0, result.stderr
    assert (target / ".claude/settings.local.json").read_text() == '{"a": 1}'
    assert (target / ".claude/alpha/config.local.md").read_text() == "alpha"
    assert (target / ".claude/beta/config.local.md").read_text() == "beta"
    assert "copied .claude/settings.local.json" in result.stdout


def test_does_not_copy_other_files(source: Path, target: Path) -> None:
    _write(source, ".claude/settings.json", "{}")
    _write(source, ".claude/alpha/config.md", "tracked")
    _write(source, "config.local.md", "top level")

    result = _run_script(source, target)

    assert result.returncode == 0, result.stderr
    assert _files_under(target) == set()


def test_leaves_an_existing_target_file_as_it_is(source: Path, target: Path) -> None:
    _write(source, ".claude/settings.local.json", "from source")
    _write(source, ".claude/alpha/config.local.md", "from source")
    _write(target, ".claude/settings.local.json", "already here")

    result = _run_script(source, target)

    assert result.returncode == 0, result.stderr
    assert (target / ".claude/settings.local.json").read_text() == "already here"
    assert (target / ".claude/alpha/config.local.md").read_text() == "from source"
    assert "settings.local.json" not in result.stdout


def test_source_without_local_files_copies_nothing(source: Path, target: Path) -> None:
    result = _run_script(source, target)

    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert _files_under(target) == set()


def test_second_run_copies_nothing(source: Path, target: Path) -> None:
    _write(source, ".claude/settings.local.json", "{}")
    _write(source, ".claude/alpha/config.local.md", "alpha")
    _run_script(source, target)

    result = _run_script(source, target)

    assert result.returncode == 0, result.stderr
    assert result.stdout == ""

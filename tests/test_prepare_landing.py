"""Tests for the landing preparation: a rebuild, then the installed package pin check.

The project's wrapper and the plugin's script run inside a throwaway project tree. The
plugin's rebuild script and the venv's interpreter are stub executables that log their
arguments, so no install or git command runs.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from tests.stub_tools import StubTools, run_script, write_stub

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (
    REPO_ROOT
    / "claude_plugins"
    / "fls-dev"
    / "templates"
    / "wrapper_scripts"
    / "prepare_landing.sh"
)
WRAPPER = REPO_ROOT / ".claude" / "fls-dev" / "scripts" / "prepare_landing.sh"
PLUGIN_SCRIPTS = REPO_ROOT / "claude_plugins" / "fls-dev" / "scripts"
XPKG_DIRECTORY = "plugins/xpkg"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    wrapper = root / ".claude" / "fls-dev" / "scripts" / "prepare_landing.sh"
    wrapper.parent.mkdir(parents=True)
    shutil.copy(WRAPPER, wrapper)
    scripts = root / "claude_plugins" / "fls-dev" / "scripts"
    scripts.mkdir(parents=True)
    shutil.copy(PLUGIN_SCRIPTS / "prepare_landing.sh", scripts)
    shutil.copy(PLUGIN_SCRIPTS / "config_value.sh", scripts)
    write_stub(scripts / "rebuild_after_rebase.sh", exit_var="STUB_REBUILD_EXIT_CODE")
    (root / ".claude" / "fls-dev" / "config.md").write_text(
        f"## Plugins\n\n- xpkg directory: {XPKG_DIRECTORY}\n"
    )
    venv_bin = root / ".venv" / "bin"
    venv_bin.mkdir(parents=True)
    write_stub(venv_bin / "python", exit_var="STUB_CHECK_EXIT_CODE")
    return root


@pytest.fixture
def stub_tools(tmp_path: Path) -> StubTools:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    write_stub(bin_dir / "uv", exit_var="STUB_UV_EXIT_CODE")
    return StubTools(bin_dir=bin_dir, log_file=tmp_path / "log.txt")


def _wrapper(project: Path) -> Path:
    return project / ".claude" / "fls-dev" / "scripts" / "prepare_landing.sh"


def test_rebuild_runs_first_with_the_wrappers_arguments(
    project: Path, stub_tools: StubTools
) -> None:
    # Act
    result = run_script(
        _wrapper(project), project, stub_tools.env(), args=["--one", "two"]
    )

    # Assert
    assert result.returncode == 0
    assert stub_tools.log_lines()[0] == "rebuild_after_rebase.sh --one two"


def test_venv_python_runs_the_xpkg_pin_check_against_the_project_lock(
    project: Path, stub_tools: StubTools
) -> None:
    # Act
    run_script(_wrapper(project), project, stub_tools.env())

    # Assert
    assert stub_tools.log_lines()[1] == (
        f"python {XPKG_DIRECTORY}/scripts/check_package_pins.py "
        "--project . --lock uv.lock --landing"
    )


def test_blank_xpkg_directory_runs_only_the_rebuild(
    project: Path, stub_tools: StubTools
) -> None:
    # Arrange
    (project / ".claude" / "fls-dev" / "config.md").write_text(
        "## Plugins\n\n- xpkg directory:\n"
    )

    # Act
    result = run_script(_wrapper(project), project, stub_tools.env())

    # Assert
    assert result.returncode == 0
    assert stub_tools.log_lines() == ["rebuild_after_rebase.sh "]


def test_failing_rebuild_stops_before_the_check(
    project: Path, stub_tools: StubTools
) -> None:
    # Act
    result = run_script(
        _wrapper(project), project, stub_tools.env(STUB_REBUILD_EXIT_CODE=3)
    )

    # Assert
    assert result.returncode == 3
    assert stub_tools.log_lines() == ["rebuild_after_rebase.sh "]


def test_failing_check_sets_the_wrappers_exit_code(
    project: Path, stub_tools: StubTools
) -> None:
    # Act
    result = run_script(
        _wrapper(project), project, stub_tools.env(STUB_CHECK_EXIT_CODE=7)
    )

    # Assert
    assert result.returncode == 7


def test_log_holds_no_uv_run(project: Path, stub_tools: StubTools) -> None:
    # Act
    run_script(_wrapper(project), project, stub_tools.env())

    # Assert
    assert not [line for line in stub_tools.log_lines() if line.startswith("uv")]


def test_template_and_wrapper_differ_only_in_the_plugin_and_db_prefix_lines() -> None:
    # Arrange
    template = (
        TEMPLATE.read_text()
        .replace('PLUGIN="{{plugin}}"', 'PLUGIN="claude_plugins/fls-dev"')
        .replace('DB_PREFIX="{{db_prefix}}"', 'DB_PREFIX="fls"')
    )

    # Assert
    assert template == WRAPPER.read_text()

"""Tests for the rebuild script the fls-dev plugin runs after every rebase.

This test assumes `claude_plugins/` and `.claude/fls-dev/scripts/` sit at the project
root, so it exercises both the plugin's own
`claude_plugins/fls-dev/scripts/rebuild_after_rebase.sh` and the generated wrapper at
`.claude/fls-dev/scripts/rebuild_after_rebase.sh`. No database is needed: `uv`, `npm`, `git`
and `psql` are replaced with stub executables that only log their own invocation, so the real
`uv sync` / `npm i` / `npm run tailwind_build` / `dev_db_init.sh` never runs.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.stub_tools import StubTools, run_script, write_stub
from tests.xpkg_helpers import (
    XPKG_SCRIPTS,
    make_package_dir,
    package_section,
    write_config,
)

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_SCRIPT = (
    REPO_ROOT / "claude_plugins" / "fls-dev" / "scripts" / "rebuild_after_rebase.sh"
)
WRAPPER_SCRIPT = (
    REPO_ROOT / ".claude" / "fls-dev" / "scripts" / "rebuild_after_rebase.sh"
)

SKIPPED_LINK_LOG = [
    "uv sync",
    "npm i",
    "npm run tailwind_build",
]


@pytest.fixture
def stub_tools(tmp_path: Path) -> StubTools:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    write_stub(bin_dir / "uv", exit_var="STUB_UV_EXIT_CODE")
    write_stub(bin_dir / "npm", exit_var="STUB_NPM_EXIT_CODE")
    write_stub(
        bin_dir / "git", exit_var="STUB_GIT_EXIT_CODE", output_var="STUB_GIT_OUTPUT"
    )
    write_stub(
        bin_dir / "psql",
        exit_var="STUB_PSQL_EXIT_CODE",
        output_var="STUB_PSQL_OUTPUT",
        capture_stdin=True,
    )
    return StubTools(bin_dir=bin_dir, log_file=tmp_path / "log.txt")


def build_log(stub_tools: StubTools) -> list[str]:
    """The logged commands without the link step's branch lookup."""
    return [line for line in stub_tools.log_lines() if not line.startswith("git ")]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A project whose one extracted package has no paired worktree, so the link step is skipped."""
    root = tmp_path / "project"
    root.mkdir()
    write_config(
        root,
        "config.md",
        package_section("example-package", Repo=tmp_path / "package_repo"),
    )
    return root


def test_plugin_script_runs_sync_install_and_tailwind_build_in_order(
    stub_tools: StubTools, tmp_path: Path, project: Path
) -> None:
    # Arrange
    child_env = stub_tools.env(
        CLAUDE_PROJECT_DIR=project, DB_PREFIX="fls", STUB_GIT_OUTPUT="some_branch"
    )

    # Act
    result = run_script(PLUGIN_SCRIPT, tmp_path, child_env)

    # Assert
    log_lines = build_log(stub_tools)
    assert result.returncode == 0
    assert log_lines[:3] == SKIPPED_LINK_LOG
    assert log_lines[3].startswith("psql ")


def test_failing_npm_i_stops_the_script_before_tailwind_build(
    stub_tools: StubTools, tmp_path: Path, project: Path
) -> None:
    # Arrange
    child_env = stub_tools.env(
        STUB_NPM_EXIT_CODE=7,
        CLAUDE_PROJECT_DIR=project,
        DB_PREFIX="fls",
        STUB_GIT_OUTPUT="some_branch",
    )

    # Act
    result = run_script(PLUGIN_SCRIPT, tmp_path, child_env)

    # Assert
    assert result.returncode == 7
    assert build_log(stub_tools) == ["uv sync", "npm i"]
    assert not any(line.startswith("psql") for line in build_log(stub_tools))


def test_failing_psql_stops_the_script_with_that_exit_code(
    stub_tools: StubTools, tmp_path: Path, project: Path
) -> None:
    # Arrange
    child_env = stub_tools.env(
        STUB_PSQL_EXIT_CODE=3,
        CLAUDE_PROJECT_DIR=project,
        DB_PREFIX="fls",
        STUB_GIT_OUTPUT="some_branch",
    )

    # Act
    result = run_script(PLUGIN_SCRIPT, tmp_path, child_env)

    # Assert
    assert result.returncode == 3
    assert build_log(stub_tools)[:3] == SKIPPED_LINK_LOG


def test_wrapper_script_produces_the_same_log(
    stub_tools: StubTools, tmp_path: Path, project: Path
) -> None:
    # Arrange
    child_env = stub_tools.env(
        CLAUDE_PROJECT_DIR=project, STUB_GIT_OUTPUT="some_branch"
    )

    # Act
    result = run_script(WRAPPER_SCRIPT, tmp_path, child_env)

    # Assert
    log_lines = build_log(stub_tools)
    assert result.returncode == 0
    assert log_lines[:3] == SKIPPED_LINK_LOG
    assert log_lines[3].startswith("psql ")


def test_linked_package_worktree_is_installed_between_sync_and_npm(
    stub_tools: StubTools, tmp_path: Path, project: Path
) -> None:
    # Arrange: the working directory's fls-dev config names the xpkg plugin.
    package_dir = make_package_dir(tmp_path / "package_repo" / "some_branch")
    config = tmp_path / ".claude" / "fls-dev" / "config.md"
    config.parent.mkdir(parents=True)
    config.write_text(f"## Plugins\n\n- xpkg directory: {XPKG_SCRIPTS.parent}\n")
    child_env = stub_tools.env(
        CLAUDE_PROJECT_DIR=project, DB_PREFIX="fls", STUB_GIT_OUTPUT="some_branch"
    )

    # Act
    result = run_script(PLUGIN_SCRIPT, tmp_path, child_env)

    # Assert
    assert result.returncode == 0
    assert build_log(stub_tools)[:4] == [
        "uv sync",
        f"uv pip install --no-deps -e {package_dir}",
        "npm i",
        "npm run tailwind_build",
    ]

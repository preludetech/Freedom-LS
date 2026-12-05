"""Tests for the script that links a panel framework package worktree into the environment.

`uv` and `git` are stub executables on `PATH` that log their invocation, so no real install
runs and the package repo is never touched. Each case sources the script in a subshell that
then echoes `UV_NO_SYNC`, which shows whether the export reached the caller.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from tests.stub_tools import StubTools, write_stub

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
LINK_SCRIPT = (
    REPO_ROOT / "claude_plugins" / "fls-dev" / "scripts" / "link_panel_framework.sh"
)
PACKAGE_BRANCH = "main"


@pytest.fixture
def stub_tools(tmp_path: Path) -> StubTools:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    write_stub(bin_dir / "uv", exit_var="STUB_UV_EXIT_CODE")
    write_stub(
        bin_dir / "git", exit_var="STUB_GIT_EXIT_CODE", output_var="STUB_GIT_OUTPUT"
    )
    return StubTools(bin_dir=bin_dir, log_file=tmp_path / "log.txt")


@pytest.fixture
def package_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "package_repo"
    repo.mkdir()
    return repo


def source_link_script(
    child_env: dict[str, str], cwd: Path
) -> subprocess.CompletedProcess[str]:
    # Developers often export UV_NO_SYNC in their shell; the echo must show only the script's export.
    child_env = {k: v for k, v in child_env.items() if k != "UV_NO_SYNC"}
    return subprocess.run(  # noqa: S603
        [
            "/bin/sh",
            "-eu",
            "-c",
            '. "$1"; echo "after:${UV_NO_SYNC:-unset}"',
            "sh",
            str(LINK_SCRIPT),
        ],
        cwd=cwd,
        env=child_env,
        capture_output=True,
        text=True,
        check=False,
    )


def make_package_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    (path / "pyproject.toml").write_text("[project]\nname = 'django-panel-framework'\n")
    return path


def create_empty_directory(path: Path) -> None:
    path.mkdir()


def leave_path_missing(path: Path) -> None:
    return None


@pytest.mark.parametrize("prepare_path", [leave_path_missing, create_empty_directory])
def test_missing_worktree_or_pyproject_is_skipped_with_a_message(
    stub_tools: StubTools,
    package_repo: Path,
    tmp_path: Path,
    prepare_path: Callable[[Path], None],
) -> None:
    # Arrange
    package_dir = package_repo / PACKAGE_BRANCH
    prepare_path(package_dir)
    child_env = stub_tools.env(
        PANEL_FRAMEWORK_REPO=package_repo, STUB_GIT_OUTPUT="some_fls_branch"
    )

    # Act
    result = source_link_script(child_env, tmp_path)

    # Assert
    assert result.returncode == 0
    assert str(package_dir) in result.stdout
    assert "after:unset" in result.stdout
    assert not any(line.startswith("uv pip") for line in stub_tools.log_lines())


def test_package_main_worktree_is_installed_editable_whatever_the_fls_branch(
    stub_tools: StubTools, package_repo: Path, tmp_path: Path
) -> None:
    # Arrange
    package_dir = make_package_dir(package_repo / PACKAGE_BRANCH)
    child_env = stub_tools.env(
        PANEL_FRAMEWORK_REPO=package_repo, STUB_GIT_OUTPUT="some_fls_branch"
    )

    # Act
    result = source_link_script(child_env, tmp_path)

    # Assert
    assert result.returncode == 0
    assert f"uv pip install --no-deps -e {package_dir}" in stub_tools.log_lines()
    assert not any(line.startswith("git") for line in stub_tools.log_lines())
    assert "after:1" in result.stdout


def test_panel_framework_dir_overrides_the_main_path(
    stub_tools: StubTools, package_repo: Path, tmp_path: Path
) -> None:
    # Arrange
    other_dir = make_package_dir(tmp_path / "elsewhere")
    child_env = stub_tools.env(
        PANEL_FRAMEWORK_REPO=package_repo,
        PANEL_FRAMEWORK_DIR=other_dir,
        STUB_GIT_OUTPUT="some_fls_branch",
    )

    # Act
    result = source_link_script(child_env, tmp_path)

    # Assert
    assert result.returncode == 0
    assert f"uv pip install --no-deps -e {other_dir}" in stub_tools.log_lines()
    assert "after:1" in result.stdout


def write_fls_dev_config(project_dir: Path, file_name: str, package_repo: Path) -> None:
    config_dir = project_dir / ".claude" / "fls-dev"
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / file_name).write_text(
        "# FLS Plugin Configuration\n\n## Panel Framework\n\n"
        f"- Package repo: {package_repo}\n"
    )


def project_env(
    stub_tools: StubTools, project_dir: Path, **variables: str | Path
) -> dict[str, str]:
    """An environment whose project is `project_dir`. The two overrides start
    empty, so one exported in the developer's own shell does not reach the script."""
    settings: dict[str, str] = {
        "CLAUDE_PROJECT_DIR": str(project_dir),
        "PANEL_FRAMEWORK_REPO": "",
        "PANEL_FRAMEWORK_DIR": "",
    }
    settings.update({name: str(value) for name, value in variables.items()})
    return stub_tools.env(**settings)


def installed_directories(stub_tools: StubTools) -> list[str]:
    prefix = "uv pip install --no-deps -e "
    return [
        line.removeprefix(prefix)
        for line in stub_tools.log_lines()
        if line.startswith(prefix)
    ]


def test_package_repo_is_read_from_the_project_config(
    stub_tools: StubTools, package_repo: Path, tmp_path: Path
) -> None:
    # Arrange
    package_dir = make_package_dir(package_repo / PACKAGE_BRANCH)
    write_fls_dev_config(tmp_path, "config.md", package_repo)

    # Act
    result = source_link_script(project_env(stub_tools, tmp_path), tmp_path)

    # Assert
    assert result.returncode == 0
    assert installed_directories(stub_tools) == [str(package_dir)]
    assert "after:1" in result.stdout


def test_local_config_takes_precedence_over_the_committed_one(
    stub_tools: StubTools, package_repo: Path, tmp_path: Path
) -> None:
    # Arrange
    local_dir = make_package_dir(tmp_path / "local_repo" / PACKAGE_BRANCH)
    make_package_dir(package_repo / PACKAGE_BRANCH)
    write_fls_dev_config(tmp_path, "config.md", package_repo)
    write_fls_dev_config(tmp_path, "config.local.md", local_dir.parent)

    # Act
    source_link_script(project_env(stub_tools, tmp_path), tmp_path)

    # Assert
    assert installed_directories(stub_tools) == [str(local_dir)]


def test_environment_variable_takes_precedence_over_the_config(
    stub_tools: StubTools, package_repo: Path, tmp_path: Path
) -> None:
    # Arrange
    env_dir = make_package_dir(tmp_path / "env_repo" / PACKAGE_BRANCH)
    make_package_dir(package_repo / PACKAGE_BRANCH)
    write_fls_dev_config(tmp_path, "config.md", package_repo)
    child_env = project_env(stub_tools, tmp_path, PANEL_FRAMEWORK_REPO=env_dir.parent)

    # Act
    source_link_script(child_env, tmp_path)

    # Assert
    assert installed_directories(stub_tools) == [str(env_dir)]


def test_no_configured_package_repo_is_skipped_with_a_message(
    stub_tools: StubTools, tmp_path: Path
) -> None:
    # Act
    result = source_link_script(project_env(stub_tools, tmp_path), tmp_path)

    # Assert
    assert result.returncode == 0
    assert "the locked copy stays in use" in result.stdout
    assert "after:unset" in result.stdout
    assert installed_directories(stub_tools) == []

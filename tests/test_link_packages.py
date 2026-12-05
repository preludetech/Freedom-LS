"""Tests for the script that links paired package worktrees into the environment.

`uv` and `git` are stub executables on `PATH` that log their invocation, so no real install
runs and no package repo is touched. Each case sources the script in a subshell that then
echoes `UV_NO_SYNC`, which shows whether the export reached the caller.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tests.stub_tools import StubTools, write_stub
from tests.xpkg_helpers import (
    XPKG_SCRIPTS,
    make_package_dir,
    package_section,
    write_config,
)

pytestmark = pytest.mark.dev_tooling

LINK_SCRIPT = XPKG_SCRIPTS / "link_packages.sh"
HOST_BRANCH = "some_host_branch"


@pytest.fixture
def stub_tools(tmp_path: Path) -> StubTools:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    write_stub(bin_dir / "uv", exit_var="STUB_UV_EXIT_CODE")
    write_stub(
        bin_dir / "git", exit_var="STUB_GIT_EXIT_CODE", output_var="STUB_GIT_OUTPUT"
    )
    return StubTools(bin_dir=bin_dir, log_file=tmp_path / "log.txt")


def source_link_script(
    stub_tools: StubTools, project: Path
) -> subprocess.CompletedProcess[str]:
    child_env = stub_tools.env(
        CLAUDE_PROJECT_DIR=str(project),
        STUB_GIT_OUTPUT=HOST_BRANCH,
        XPKG_SCRIPTS=str(XPKG_SCRIPTS),
    )
    # Developers often export UV_NO_SYNC in their shell; the echo must show only the script's export.
    child_env.pop("UV_NO_SYNC", None)
    return subprocess.run(  # noqa: S603
        [
            "/bin/sh",
            "-eu",
            "-c",
            '. "$1"; echo "after:${UV_NO_SYNC:-unset}"',
            "sh",
            str(LINK_SCRIPT),
        ],
        cwd=project,
        env=child_env,
        capture_output=True,
        text=True,
        check=False,
    )


def installed_directories(stub_tools: StubTools) -> list[str]:
    prefix = "uv pip install --no-deps -e "
    return [
        line.removeprefix(prefix)
        for line in stub_tools.log_lines()
        if line.startswith(prefix)
    ]


def test_worktree_named_after_the_host_branch_is_installed_editable(
    stub_tools: StubTools, tmp_path: Path
) -> None:
    # Arrange
    repo = tmp_path / "package_repo"
    package_dir = make_package_dir(repo / HOST_BRANCH)
    write_config(tmp_path, "config.md", package_section("example-package", Repo=repo))

    # Act
    result = source_link_script(stub_tools, tmp_path)

    # Assert
    assert result.returncode == 0, result.stderr
    assert installed_directories(stub_tools) == [str(package_dir)]
    assert "after:1" in result.stdout


def test_package_main_worktree_is_not_linked_without_a_paired_worktree(
    stub_tools: StubTools, tmp_path: Path
) -> None:
    # Arrange
    repo = tmp_path / "package_repo"
    make_package_dir(repo / "main")
    write_config(tmp_path, "config.md", package_section("example-package", Repo=repo))

    # Act
    result = source_link_script(stub_tools, tmp_path)

    # Assert
    assert result.returncode == 0, result.stderr
    assert "the locked copies stay in use" in result.stdout
    assert "after:unset" in result.stdout
    assert installed_directories(stub_tools) == []


def test_every_package_with_a_paired_worktree_is_linked(
    stub_tools: StubTools, tmp_path: Path
) -> None:
    # Arrange
    first = make_package_dir(tmp_path / "first_repo" / HOST_BRANCH)
    second = make_package_dir(tmp_path / "second_repo" / HOST_BRANCH)
    (tmp_path / "third_repo").mkdir()
    write_config(
        tmp_path,
        "config.md",
        package_section("first-package", Repo=first.parent),
        package_section("second-package", Repo=second.parent),
        package_section("third-package", Repo=tmp_path / "third_repo"),
    )

    # Act
    result = source_link_script(stub_tools, tmp_path)

    # Assert
    assert result.returncode == 0, result.stderr
    assert installed_directories(stub_tools) == [str(first), str(second)]
    assert "after:1" in result.stdout


def test_link_worktree_key_links_that_worktree_instead(
    stub_tools: StubTools, tmp_path: Path
) -> None:
    # Arrange
    repo = tmp_path / "package_repo"
    main_dir = make_package_dir(repo / "main")
    make_package_dir(repo / HOST_BRANCH)
    write_config(tmp_path, "config.md", package_section("example-package", Repo=repo))
    write_config(
        tmp_path,
        "config.local.md",
        package_section("example-package", Link_worktree="main"),
    )

    # Act
    source_link_script(stub_tools, tmp_path)

    # Assert
    assert installed_directories(stub_tools) == [str(main_dir)]


def test_project_without_a_config_is_skipped_with_a_message(
    stub_tools: StubTools, tmp_path: Path
) -> None:
    # Act
    result = source_link_script(stub_tools, tmp_path)

    # Assert
    assert result.returncode == 0, result.stderr
    assert "the locked copies stay in use" in result.stdout
    assert "after:unset" in result.stdout
    assert installed_directories(stub_tools) == []


def test_failing_install_stops_the_caller(
    stub_tools: StubTools, tmp_path: Path
) -> None:
    # Arrange
    repo = tmp_path / "package_repo"
    make_package_dir(repo / HOST_BRANCH)
    write_config(tmp_path, "config.md", package_section("example-package", Repo=repo))
    child_env = stub_tools.env(
        CLAUDE_PROJECT_DIR=str(tmp_path),
        STUB_GIT_OUTPUT=HOST_BRANCH,
        XPKG_SCRIPTS=str(XPKG_SCRIPTS),
        STUB_UV_EXIT_CODE=5,
    )

    # Act
    result = subprocess.run(  # noqa: S603
        ["/bin/sh", "-eu", "-c", '. "$1"; echo reached', "sh", str(LINK_SCRIPT)],
        cwd=tmp_path,
        env=child_env,
        capture_output=True,
        text=True,
        check=False,
    )

    # Assert
    assert result.returncode == 5
    assert "reached" not in result.stdout

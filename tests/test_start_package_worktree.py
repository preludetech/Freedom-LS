"""Tests for the script that creates the package worktree paired with a host branch.

The package repo is a real bare git repo in `tmp_path` with a `main` worktree. The host
project is a real git repo on a spec branch. `uv` is a stub that logs its invocation.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tests.stub_tools import StubTools, run_script, write_stub
from tests.xpkg_helpers import XPKG_SCRIPTS, package_section, write_config

pytestmark = pytest.mark.dev_tooling

SCRIPT = XPKG_SCRIPTS / "start_package_worktree.sh"
PACKAGE = "example-package"
HOST_BRANCH = "my_spec"
IDENTITY = ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.com"]


def git(directory: Path, *args: str) -> str:
    result = subprocess.run(  # noqa: S603
        ["git", "-C", str(directory), *IDENTITY, "-c", "commit.gpgsign=false", *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


@pytest.fixture
def package_repo(tmp_path: Path) -> Path:
    """A bare repo with a `main` worktree holding one commit."""
    repo = tmp_path / "example-package.git"
    repo.mkdir()
    git(repo, "init", "--quiet", "--bare", "--initial-branch", "main")
    git(repo, "worktree", "add", "--quiet", "--orphan", "-b", "main", "main")
    (repo / "main" / "pyproject.toml").write_text("[project]\nname = 'x'\n")
    git(repo / "main", "add", "pyproject.toml")
    git(repo / "main", "commit", "--quiet", "-m", "first")
    return repo


@pytest.fixture
def project(tmp_path: Path, package_repo: Path) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    git(root, "init", "--quiet", "--initial-branch", HOST_BRANCH)
    write_config(
        root,
        "config.md",
        package_section(PACKAGE, Repo=package_repo, Setup="touch set_up_ran"),
    )
    return root


@pytest.fixture
def stub_tools(tmp_path: Path) -> StubTools:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    write_stub(bin_dir / "uv", exit_var="STUB_UV_EXIT_CODE")
    return StubTools(bin_dir=bin_dir, log_file=tmp_path / "log.txt")


def start(project: Path, stub_tools: StubTools) -> subprocess.CompletedProcess[str]:
    return run_script(
        SCRIPT, project, stub_tools.env(CLAUDE_PROJECT_DIR=str(project)), args=[PACKAGE]
    )


def test_creates_a_branch_and_worktree_named_after_the_host_branch(
    project: Path, package_repo: Path, stub_tools: StubTools
) -> None:
    # Act
    result = start(project, stub_tools)

    # Assert
    worktree = package_repo / HOST_BRANCH
    assert result.returncode == 0, result.stderr
    assert git(worktree, "branch", "--show-current") == HOST_BRANCH
    assert git(worktree, "rev-parse", "HEAD") == git(package_repo, "rev-parse", "main")


def test_runs_the_setup_command_in_the_new_worktree_then_links_it(
    project: Path, package_repo: Path, stub_tools: StubTools
) -> None:
    # Act
    start(project, stub_tools)

    # Assert
    worktree = package_repo / HOST_BRANCH
    assert (worktree / "set_up_ran").exists()
    assert stub_tools.log_lines() == [f"uv pip install --no-deps -e {worktree}"]


def test_second_run_keeps_the_worktree_and_skips_setup(
    project: Path, package_repo: Path, stub_tools: StubTools
) -> None:
    # Arrange
    start(project, stub_tools)
    worktree = package_repo / HOST_BRANCH
    (worktree / "set_up_ran").unlink()
    (worktree / "work_in_progress").write_text("kept\n")

    # Act
    result = start(project, stub_tools)

    # Assert
    assert result.returncode == 0, result.stderr
    assert (worktree / "work_in_progress").exists()
    assert not (worktree / "set_up_ran").exists()
    assert len(stub_tools.log_lines()) == 2


def test_existing_package_branch_is_checked_out_not_recreated(
    project: Path, package_repo: Path, stub_tools: StubTools
) -> None:
    # Arrange: the branch exists with a commit of its own, but has no worktree.
    start(project, stub_tools)
    worktree = package_repo / HOST_BRANCH
    (worktree / "feature").write_text("work\n")
    git(worktree, "add", "feature")
    git(worktree, "commit", "--quiet", "-m", "feature")
    tip = git(worktree, "rev-parse", "HEAD")
    git(package_repo, "worktree", "remove", "--force", str(worktree))

    # Act
    result = start(project, stub_tools)

    # Assert
    assert result.returncode == 0, result.stderr
    assert git(worktree, "rev-parse", "HEAD") == tip


def test_branch_that_exists_only_on_origin_is_checked_out_not_recreated(
    project: Path, package_repo: Path, stub_tools: StubTools, tmp_path: Path
) -> None:
    # Arrange: another machine pushed the branch; this Repo has never seen it.
    origin = tmp_path / "origin.git"
    git(tmp_path, "clone", "--quiet", "--bare", str(package_repo), str(origin))
    git(package_repo, "remote", "add", "origin", str(origin))
    other_machine = tmp_path / "other_machine"
    git(tmp_path, "clone", "--quiet", str(origin), str(other_machine))
    git(other_machine, "checkout", "--quiet", "-b", HOST_BRANCH)
    (other_machine / "feature").write_text("work\n")
    git(other_machine, "add", "feature")
    git(other_machine, "commit", "--quiet", "-m", "feature")
    git(other_machine, "push", "--quiet", "origin", HOST_BRANCH)
    tip = git(other_machine, "rev-parse", "HEAD")

    # Act
    result = start(project, stub_tools)

    # Assert
    assert result.returncode == 0, result.stderr
    assert git(package_repo / HOST_BRANCH, "rev-parse", "HEAD") == tip


def test_failed_setup_removes_the_worktree_so_the_next_run_sets_up_again(
    project: Path, package_repo: Path, stub_tools: StubTools
) -> None:
    # Arrange
    write_config(
        project, "config.md", package_section(PACKAGE, Repo=package_repo, Setup="false")
    )

    # Act
    result = start(project, stub_tools)

    # Assert
    assert result.returncode != 0
    assert "Setup failed" in result.stderr
    assert not (package_repo / HOST_BRANCH).exists()
    assert stub_tools.log_lines() == []


def test_host_branch_named_like_the_package_main_branch_is_refused(
    project: Path, package_repo: Path, stub_tools: StubTools
) -> None:
    # Arrange
    git(project, "checkout", "--quiet", "-b", "main")

    # Act
    result = start(project, stub_tools)

    # Assert
    assert result.returncode != 0
    assert "pairs with no" in result.stderr
    assert stub_tools.log_lines() == []


def test_package_without_a_repo_is_refused(
    project: Path, stub_tools: StubTools
) -> None:
    # Arrange
    write_config(project, "config.md", package_section(PACKAGE, Tests="run tests"))

    # Act
    result = start(project, stub_tools)

    # Assert
    assert result.returncode != 0
    assert PACKAGE in result.stderr
    assert ".claude/xpkg/config" in result.stderr

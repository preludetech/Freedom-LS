"""Tests for `check_package_pins.py` of the extracted-packages plugin.

The script runs as a subprocess with `--lock` and `--direct-url-dir` files, so no network
or installed package is involved. Editable cases point the direct-URL record at a throwaway
git repo whose first commit is made with fixed author, committer and dates, so its sha is
the one the fixture `uv.lock` names.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from tests._script_trees import run_command, run_script
from tests.xpkg_helpers import REPO_ROOT, XPKG_SCRIPTS, package_section, write_config

pytestmark = pytest.mark.dev_tooling

SCRIPT = XPKG_SCRIPTS / "check_package_pins.py"
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "package_pins"
PACKAGE = "example-package"
LOCKED_COMMIT = "1eec040721306262c6ae4c7c395449d2d3222b1e"  # pragma: allowlist secret

FIXED_GIT_ENVIRONMENT = {
    **os.environ,
    "GIT_AUTHOR_NAME": "Fixture",
    "GIT_AUTHOR_EMAIL": "fixture@example.com",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00+0000",
    "GIT_COMMITTER_NAME": "Fixture",
    "GIT_COMMITTER_EMAIL": "fixture@example.com",
    "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+0000",
}


def git(repo: Path, *args: str) -> None:
    result = run_command(["git", "-C", str(repo), *args], repo, FIXED_GIT_ENVIRONMENT)
    assert result.returncode == 0, result.stderr


def make_package_repo(root: Path) -> Path:
    """A git repo on `main` whose first commit has the sha the fixture lock records."""
    repo = root / "package_repo"
    repo.mkdir()
    git(repo, "init", "--quiet", "--initial-branch", "main")
    (repo / "README").write_text("hello\n")
    git(repo, "add", "README")
    git(repo, "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "first")
    return repo


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    write_config(root, "config.md", package_section(PACKAGE, Tests="run tests"))
    return root


def write_direct_urls(root: Path, record: dict[str, object] | None) -> Path:
    directory = root / "direct_urls"
    directory.mkdir()
    if record is None:
        shutil.copy(FIXTURES / f"{PACKAGE}.json", directory)
    else:
        (directory / f"{PACKAGE}.json").write_text(json.dumps(record))
    return directory


def editable(repo: Path) -> dict[str, object]:
    return {"url": repo.as_uri(), "dir_info": {"editable": True}}


def run_check(
    project: Path, direct_urls: Path, *extra: str, lock: Path | None = None
) -> subprocess.CompletedProcess[str]:
    return run_script(
        SCRIPT,
        project,
        "--project",
        str(project),
        "--lock",
        str(lock or FIXTURES / "uv.lock"),
        "--direct-url-dir",
        str(direct_urls),
        *extra,
    )


def test_locked_git_install_passes(project: Path, tmp_path: Path) -> None:
    result = run_check(project, write_direct_urls(tmp_path, None))

    assert result.returncode == 0, result.stdout + result.stderr


def test_clean_editable_copy_at_locked_commit_passes(
    project: Path, tmp_path: Path
) -> None:
    repo = make_package_repo(tmp_path)

    result = run_check(project, write_direct_urls(tmp_path, editable(repo)))

    assert result.returncode == 0, result.stdout + result.stderr


def add_second_commit(repo: Path) -> None:
    (repo / "second").write_text("more\n")
    git(repo, "add", "second")
    git(repo, "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "second")


def add_uncommitted_file(repo: Path) -> None:
    (repo / "scratch").write_text("untracked\n")


@pytest.mark.parametrize("change", [add_second_commit, add_uncommitted_file])
def test_editable_copy_off_the_locked_state_fails_with_next_step(
    project: Path, tmp_path: Path, change: Callable[[Path], None]
) -> None:
    repo = make_package_repo(tmp_path)
    change(repo)

    result = run_check(project, write_direct_urls(tmp_path, editable(repo)))

    assert result.returncode != 0
    assert f"{PACKAGE}: installed" in result.stdout
    assert f"locked {LOCKED_COMMIT}" in result.stdout
    assert "/xpkg:sync_pin" in result.stdout


def test_package_that_is_not_installed_fails(project: Path, tmp_path: Path) -> None:
    empty = tmp_path / "direct_urls"
    empty.mkdir()

    result = run_check(project, empty)

    assert result.returncode != 0
    assert f"{PACKAGE}: not installed" in result.stdout


def test_project_with_no_packages_passes(tmp_path: Path) -> None:
    empty = tmp_path / "direct_urls"
    empty.mkdir()

    result = run_check(tmp_path, empty)

    assert result.returncode == 0, result.stdout + result.stderr


def test_landing_passes_for_a_release_on_the_package_main_branch(
    project: Path, tmp_path: Path
) -> None:
    repo = make_package_repo(tmp_path)
    git(repo, "tag", "v0.1.0")
    write_config(project, "config.local.md", package_section(PACKAGE, Repo=repo))

    result = run_check(project, write_direct_urls(tmp_path, None), "--landing")

    assert result.returncode == 0, result.stdout + result.stderr


def test_landing_passes_when_the_release_tag_is_only_on_origin(
    project: Path, tmp_path: Path
) -> None:
    origin = make_package_repo(tmp_path)
    stale_repo = tmp_path / "stale_repo"
    git(tmp_path, "clone", "--quiet", str(origin), str(stale_repo))
    git(origin, "tag", "v0.1.0")
    write_config(project, "config.local.md", package_section(PACKAGE, Repo=stale_repo))

    result = run_check(project, write_direct_urls(tmp_path, None), "--landing")

    assert result.returncode == 0, result.stdout + result.stderr


def test_landing_fails_while_the_pin_is_a_branch(project: Path, tmp_path: Path) -> None:
    repo = make_package_repo(tmp_path)
    write_config(project, "config.local.md", package_section(PACKAGE, Repo=repo))
    lock = tmp_path / "uv.lock"
    lock.write_text(
        (FIXTURES / "uv.lock").read_text().replace("rev=v0.1.0", "rev=main")
    )

    result = run_check(
        project, write_direct_urls(tmp_path, None), "--landing", lock=lock
    )

    assert result.returncode != 0
    assert f"{PACKAGE}: pinned to main, which is not a release tag" in result.stdout
    assert "/xpkg:finish_packages" in result.stdout


def test_landing_fails_while_the_pin_is_a_commit(project: Path, tmp_path: Path) -> None:
    lock = tmp_path / "uv.lock"
    lock.write_text(
        (FIXTURES / "uv.lock").read_text().replace("rev=v0.1.0", f"rev={LOCKED_COMMIT}")
    )

    result = run_check(
        project, write_direct_urls(tmp_path, None), "--landing", lock=lock
    )

    assert result.returncode != 0
    assert "not a release" in result.stdout
    assert "/xpkg:finish_packages" in result.stdout


def test_commit_pin_passes_without_landing(project: Path, tmp_path: Path) -> None:
    lock = tmp_path / "uv.lock"
    lock.write_text(
        (FIXTURES / "uv.lock").read_text().replace("rev=v0.1.0", f"rev={LOCKED_COMMIT}")
    )

    result = run_check(project, write_direct_urls(tmp_path, None), lock=lock)

    assert result.returncode == 0, result.stdout + result.stderr


def test_landing_fails_when_the_locked_commit_is_off_the_main_branch(
    project: Path, tmp_path: Path
) -> None:
    repo = make_package_repo(tmp_path)
    git(repo, "checkout", "--quiet", "--orphan", "other")
    git(repo, "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "unrelated")
    git(repo, "branch", "--force", "main", "other")
    write_config(project, "config.local.md", package_section(PACKAGE, Repo=repo))

    result = run_check(project, write_direct_urls(tmp_path, None), "--landing")

    assert result.returncode != 0
    assert "is not on the package's main branch" in result.stdout


def test_landing_fails_while_the_paired_worktree_remains(tmp_path: Path) -> None:
    # Arrange: the project is a git repo on a branch the package repo has a directory for.
    project = tmp_path / "project"
    project.mkdir()
    git(project, "init", "--quiet", "--initial-branch", "my_spec")
    repo = make_package_repo(tmp_path)
    (repo / "my_spec").mkdir()
    write_config(project, "config.md", package_section(PACKAGE, Repo=repo))

    # Act
    result = run_check(project, write_direct_urls(tmp_path, None), "--landing")

    # Assert
    assert result.returncode != 0
    assert f"paired worktree {repo / 'my_spec'} remains" in result.stdout


def test_branch_and_lock_come_from_the_project_not_the_working_directory(
    tmp_path: Path,
) -> None:
    # Arrange: as above, but the check runs from a directory outside the project and
    # is given only `--project`.
    project = tmp_path / "project"
    project.mkdir()
    git(project, "init", "--quiet", "--initial-branch", "my_spec")
    shutil.copy(FIXTURES / "uv.lock", project)
    repo = make_package_repo(tmp_path)
    git(repo, "tag", "v0.1.0")
    (repo / "my_spec").mkdir()
    write_config(project, "config.md", package_section(PACKAGE, Repo=repo))
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()

    # Act
    result = run_script(
        SCRIPT,
        elsewhere,
        "--project",
        str(project),
        "--direct-url-dir",
        str(write_direct_urls(tmp_path, None)),
        "--landing",
    )

    # Assert
    assert result.stdout.splitlines() == [
        f"{PACKAGE}: paired worktree {repo / 'my_spec'} remains. "
        "Run /xpkg:finish_packages."
    ]

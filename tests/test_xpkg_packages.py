"""Tests for `packages.py`, the config reader of the extracted-packages plugin.

The script runs as a subprocess against a throwaway project named with `--project`. `git`
is a stub on `PATH` that prints the branch a test chooses.
"""

from __future__ import annotations

import subprocess
import sys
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

SCRIPT = XPKG_SCRIPTS / "packages.py"


@pytest.fixture
def stub_tools(tmp_path: Path) -> StubTools:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    write_stub(
        bin_dir / "git", exit_var="STUB_GIT_EXIT_CODE", output_var="STUB_GIT_OUTPUT"
    )
    return StubTools(bin_dir=bin_dir, log_file=tmp_path / "log.txt")


def run_packages(
    project: Path, stub_tools: StubTools, *args: str, branch: str = "some_branch"
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, str(SCRIPT), "--project", str(project), *args],
        cwd=project,
        env=stub_tools.env(STUB_GIT_OUTPUT=branch),
        capture_output=True,
        text=True,
        check=False,
    )


def test_list_names_every_package_in_config_order(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    write_config(
        tmp_path,
        "config.md",
        package_section("first-package", Tests="run first"),
        package_section("second-package", Tests="run second"),
    )

    result = run_packages(tmp_path, stub_tools, "list")

    assert result.stdout.splitlines() == ["first-package", "second-package"]


def test_get_reads_the_key_of_the_named_package_only(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    write_config(
        tmp_path,
        "config.md",
        package_section("first-package", Repo="/repos/first"),
        package_section("second-package", Repo="/repos/second"),
    )

    result = run_packages(tmp_path, stub_tools, "get", "second-package", "Repo")

    assert result.stdout.strip() == "/repos/second"


def test_local_config_overrides_one_key_and_keeps_the_rest(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    write_config(
        tmp_path,
        "config.md",
        package_section("first-package", Repo="/repos/shared", Tests="run tests"),
    )
    write_config(
        tmp_path, "config.local.md", package_section("first-package", Repo="/mine")
    )

    repo = run_packages(tmp_path, stub_tools, "get", "first-package", "Repo")
    tests = run_packages(tmp_path, stub_tools, "get", "first-package", "Tests")

    assert repo.stdout.strip() == "/mine"
    assert tests.stdout.strip() == "run tests"


def test_blank_key_in_local_config_does_not_hide_the_committed_value(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    write_config(
        tmp_path, "config.md", package_section("first-package", Repo="/repos/shared")
    )
    write_config(tmp_path, "config.local.md", package_section("first-package", Repo=""))

    result = run_packages(tmp_path, stub_tools, "get", "first-package", "Repo")

    assert result.stdout.strip() == "/repos/shared"


def test_main_branch_defaults_to_main(tmp_path: Path, stub_tools: StubTools) -> None:
    write_config(tmp_path, "config.md", package_section("first-package", Repo="/r"))

    result = run_packages(tmp_path, stub_tools, "get", "first-package", "Main branch")

    assert result.stdout.strip() == "main"


def test_unknown_package_fails_naming_it(tmp_path: Path, stub_tools: StubTools) -> None:
    write_config(tmp_path, "config.md", package_section("first-package", Repo="/r"))

    result = run_packages(tmp_path, stub_tools, "get", "missing-package", "Repo")

    assert result.returncode != 0
    assert "missing-package" in result.stderr


def test_keys_outside_the_packages_section_are_ignored(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    config_dir = tmp_path / ".claude" / "xpkg"
    config_dir.mkdir(parents=True)
    (config_dir / "config.md").write_text(
        "## Other\n\n### not-a-package\n\n- Repo: /elsewhere\n\n"
        "## Packages\n\n### first-package\n\n- Repo: /r\n"
    )

    result = run_packages(tmp_path, stub_tools, "list")

    assert result.stdout.splitlines() == ["first-package"]


def test_worktree_pairs_the_current_branch(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    write_config(tmp_path, "config.md", package_section("first-package", Repo="/r"))

    result = run_packages(
        tmp_path, stub_tools, "worktree", "first-package", branch="my_spec"
    )

    assert result.stdout.strip() == "/r/my_spec"


def test_worktree_reads_the_branch_of_the_project_not_the_working_directory(
    tmp_path: Path,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    subprocess.run(  # noqa: S603
        ["git", "-C", str(project), "init", "--quiet", "--initial-branch", "my_spec"],  # noqa: S607
        check=True,
    )
    write_config(project, "config.md", package_section("first-package", Repo="/r"))
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()

    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(SCRIPT),
            "--project",
            str(project),
            "worktree",
            "first-package",
        ],
        cwd=elsewhere,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.stdout.strip() == "/r/my_spec"


def test_branch_named_like_the_package_main_branch_pairs_with_nothing(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    write_config(tmp_path, "config.md", package_section("first-package", Repo="/r"))

    result = run_packages(
        tmp_path, stub_tools, "worktree", "first-package", branch="main"
    )

    assert result.returncode == 1
    assert result.stdout == ""


def test_link_worktree_overrides_the_branch_pairing(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    write_config(
        tmp_path,
        "config.md",
        package_section("first-package", Repo="/r", Link_worktree="main"),
    )

    result = run_packages(
        tmp_path, stub_tools, "worktree", "first-package", branch="my_spec"
    )

    assert result.stdout.strip() == "/r/main"


def test_links_lists_only_paired_worktrees_that_exist(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    paired = make_package_dir(tmp_path / "first_repo" / "my_spec")
    (tmp_path / "second_repo").mkdir()
    write_config(
        tmp_path,
        "config.md",
        package_section("first-package", Repo=tmp_path / "first_repo"),
        package_section("second-package", Repo=tmp_path / "second_repo"),
    )

    result = run_packages(tmp_path, stub_tools, "links", branch="my_spec")

    assert result.stdout.splitlines() == [str(paired)]


PYPROJECT = """[project]
dependencies = [
    "django>=6.0",
    "first-package @ git+https://example.com/first-package.git@v0.1.0",
    "second-package @ git+https://example.com/second-package.git@v2.0.0",
]
"""


def test_pin_script_locks_the_project_it_pinned_not_the_working_directory(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    # Arrange
    project = tmp_path / "project"
    write_config(project, "config.md", package_section("example-package"))
    (project / "pyproject.toml").write_text(
        'dependencies = ["example-package @ git+https://example.com/x.git@v1"]\n'
    )
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    write_stub(stub_tools.bin_dir / "uv", exit_var="STUB_UV_EXIT_CODE")
    environment = stub_tools.env(CLAUDE_PROJECT_DIR=str(project))

    # Act
    result = subprocess.run(  # noqa: S603
        [str(XPKG_SCRIPTS / "pin_package.sh"), "example-package", "v2"],
        cwd=elsewhere,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    # Assert
    assert result.returncode == 0, result.stderr
    assert "x.git@v2" in (project / "pyproject.toml").read_text()
    assert stub_tools.log_lines() == [f"uv lock --directory {project}"]


def test_pin_rewrites_only_the_named_package_ref(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    write_config(
        tmp_path,
        "config.md",
        package_section("first-package", Repo="/r"),
        package_section("second-package", Repo="/s"),
    )
    (tmp_path / "pyproject.toml").write_text(PYPROJECT)

    result = run_packages(tmp_path, stub_tools, "pin", "first-package", "abc1234")

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "pyproject.toml").read_text() == PYPROJECT.replace(
        "first-package.git@v0.1.0", "first-package.git@abc1234"
    )


def test_pin_keeps_a_git_url_that_holds_an_at_sign(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    write_config(tmp_path, "config.md", package_section("first-package", Repo="/r"))
    (tmp_path / "pyproject.toml").write_text(
        'dependencies = ["first-package @ git+ssh://git@example.com/first.git@v0.1.0"]\n'
    )

    result = run_packages(tmp_path, stub_tools, "pin", "first-package", "v0.2.0")

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "pyproject.toml").read_text() == (
        'dependencies = ["first-package @ git+ssh://git@example.com/first.git@v0.2.0"]\n'
    )


def test_pin_fails_when_the_requirement_is_missing(
    tmp_path: Path, stub_tools: StubTools
) -> None:
    write_config(tmp_path, "config.md", package_section("third-package", Repo="/r"))
    (tmp_path / "pyproject.toml").write_text(PYPROJECT)

    result = run_packages(tmp_path, stub_tools, "pin", "third-package", "v1.0.0")

    assert result.returncode != 0
    assert (tmp_path / "pyproject.toml").read_text() == PYPROJECT

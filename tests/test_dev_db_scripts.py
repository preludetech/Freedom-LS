"""Tests for the fls-dev plugin's dev-database maintenance scripts.

This test assumes `claude_plugins/` sits at the project root. No database is needed:
`psql` is replaced with a stub executable that logs its own invocation and, when asked,
prints a canned result set, so the real dev Postgres server is never touched.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from tests.stub_tools import StubTools, run_script, write_stub

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
DELETE_SCRIPT = (
    REPO_ROOT / "claude_plugins" / "fls-dev" / "scripts" / "dev_db_delete.sh"
)
INIT_SCRIPT = REPO_ROOT / "claude_plugins" / "fls-dev" / "scripts" / "dev_db_init.sh"

GIT_ENV_OVERRIDES = {
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
}
SCRIPT_ENV = {**GIT_ENV_OVERRIDES, "DB_PREFIX": "fls"}


@pytest.fixture
def repo_on_branch(tmp_path: Path) -> Path:
    env = {**os.environ, **GIT_ENV_OVERRIDES, "HOME": str(tmp_path)}
    subprocess.run(  # noqa: S603
        ["git", "init", "-q", "-b", "feature/x", str(tmp_path)],  # noqa: S607
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return tmp_path


@pytest.fixture
def stub_tools(tmp_path: Path) -> StubTools:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    write_stub(
        bin_dir / "psql",
        exit_var="STUB_PSQL_EXIT_CODE",
        output_var="STUB_PSQL_OUTPUT",
        capture_stdin=True,
    )
    return StubTools(bin_dir=bin_dir, log_file=tmp_path / "log.txt")


def test_branch_databases_are_dropped_with_force(
    stub_tools: StubTools, repo_on_branch: Path
) -> None:
    # Arrange
    env = stub_tools.env(**SCRIPT_ENV)

    # Act
    result = run_script(DELETE_SCRIPT, repo_on_branch, env)

    # Assert
    log = stub_tools.log_file.read_text()
    assert result.returncode == 0
    assert "DROP DATABASE IF EXISTS db_fls_feature_x WITH (FORCE);" in log
    assert "DROP DATABASE IF EXISTS test_db_fls_feature_x WITH (FORCE);" in log
    assert "DROP DATABASE IF EXISTS test_db_fls_feature_x_mutmut WITH (FORCE);" in log


def test_worker_test_databases_are_dropped_with_force_and_listed_in_the_summary(
    stub_tools: StubTools, repo_on_branch: Path
) -> None:
    # Arrange
    env = stub_tools.env(
        STUB_PSQL_OUTPUT="test_db_fls_feature_x_gw0\ntest_db_fls_feature_x_gw1",
        **SCRIPT_ENV,
    )

    # Act
    result = run_script(DELETE_SCRIPT, repo_on_branch, env)

    # Assert
    log = stub_tools.log_file.read_text()
    assert result.returncode == 0
    assert "DROP DATABASE IF EXISTS test_db_fls_feature_x_gw0 WITH (FORCE);" in log
    assert "DROP DATABASE IF EXISTS test_db_fls_feature_x_gw1 WITH (FORCE);" in log
    [summary] = [
        line for line in result.stdout.splitlines() if line.startswith("Dropped:")
    ]
    assert summary.removeprefix("Dropped: ").split(", ") == [
        "db_fls_feature_x",
        "test_db_fls_feature_x",
        "test_db_fls_feature_x_mutmut",
        "test_db_fls_feature_x_gw0",
        "test_db_fls_feature_x_gw1",
    ]


def test_failing_psql_stops_the_script_before_any_drop_runs(
    stub_tools: StubTools, repo_on_branch: Path
) -> None:
    # Arrange
    env = stub_tools.env(STUB_PSQL_EXIT_CODE=1, **SCRIPT_ENV)

    # Act
    result = run_script(DELETE_SCRIPT, repo_on_branch, env)

    # Assert
    assert result.returncode == 1
    assert "DROP DATABASE" not in stub_tools.log_file.read_text()


def test_init_on_an_empty_server_creates_the_role_and_stamps_the_databases(
    stub_tools: StubTools, repo_on_branch: Path
) -> None:
    # Arrange
    env = stub_tools.env(**SCRIPT_ENV)

    # Act
    result = run_script(INIT_SCRIPT, repo_on_branch, env)

    # Assert
    log = stub_tools.log_file.read_text()
    assert result.returncode == 0
    assert "IF NOT EXISTS" in log
    assert "CREATE ROLE fls_dev LOGIN PASSWORD 'password' CREATEDB" in log
    assert "$$" in log
    assert "ALTER ROLE fls_dev SET idle_in_transaction_session_timeout = '15min'" in log
    assert "CREATE DATABASE db_fls_feature_x OWNER fls_dev" in log
    assert "CREATE DATABASE test_db_fls_feature_x OWNER fls_dev" in log
    assert "GRANT" not in log
    match = re.search(r"COMMENT ON DATABASE db_fls_feature_x IS '(.*)';", log)
    assert match is not None
    stamp = json.loads(match.group(1))
    assert stamp["repo"] == str(repo_on_branch.resolve() / ".git")
    assert stamp["worktree"] == str(repo_on_branch.resolve())


def test_init_reassigns_owner_of_existing_databases_to_fls_dev(
    stub_tools: StubTools, repo_on_branch: Path
) -> None:
    # Arrange
    env = stub_tools.env(STUB_PSQL_OUTPUT="1", **SCRIPT_ENV)

    # Act
    result = run_script(INIT_SCRIPT, repo_on_branch, env)

    # Assert
    log = stub_tools.log_file.read_text()
    assert result.returncode == 0
    assert "ALTER DATABASE db_fls_feature_x OWNER TO fls_dev" in log
    assert "ALTER DATABASE test_db_fls_feature_x OWNER TO fls_dev" in log
    assert "CREATE DATABASE" not in log


@pytest.mark.parametrize(
    ("script", "expected_sqls"),
    [
        (
            INIT_SCRIPT,
            ["CREATE DATABASE db_fls_user_manual_bugs_render_2026_12_09_ma_75aa927b "],
        ),
        (
            DELETE_SCRIPT,
            [
                "DROP DATABASE IF EXISTS "
                "db_fls_user_manual_bugs_render_2026_12_09_ma_75aa927b ",
                "DROP DATABASE IF EXISTS "
                "test_db_fls_user_manual_bugs_render_2026_12_09__2852f562_mutmut ",
            ],
        ),
    ],
)
def test_long_branch_name_is_cut_to_a_prefix_and_a_hash_of_the_full_name(
    stub_tools: StubTools, tmp_path: Path, script: Path, expected_sqls: list[str]
) -> None:
    # Arrange
    repo = tmp_path / "repo"
    subprocess.run(  # noqa: S603
        [  # noqa: S607
            "git",
            "init",
            "-q",
            "-b",
            "user-manual-bugs-render-2026-12-09-manual-render-1-upstream",
            str(repo),
        ],
        env={**os.environ, **GIT_ENV_OVERRIDES, "HOME": str(tmp_path)},
        capture_output=True,
        text=True,
        check=True,
    )
    env = stub_tools.env(**SCRIPT_ENV)

    # Act
    result = run_script(script, repo, env)

    # Assert
    assert result.returncode == 0
    log = stub_tools.log_file.read_text()
    assert [sql for sql in expected_sqls if sql not in log] == []


def test_init_does_not_stamp_the_fallback_database_with_no_branch(
    stub_tools: StubTools, tmp_path: Path
) -> None:
    # Arrange
    env = stub_tools.env(**SCRIPT_ENV)

    # Act
    result = run_script(INIT_SCRIPT, tmp_path, env)

    # Assert
    assert result.returncode == 0
    assert "COMMENT ON DATABASE" not in stub_tools.log_file.read_text()


@pytest.mark.parametrize("script", [INIT_SCRIPT, DELETE_SCRIPT])
def test_script_without_db_prefix_fails_before_touching_the_server(
    stub_tools: StubTools, repo_on_branch: Path, script: Path
) -> None:
    # Arrange
    env = stub_tools.env(**GIT_ENV_OVERRIDES)
    env.pop("DB_PREFIX", None)

    # Act
    result = run_script(script, repo_on_branch, env)

    # Assert
    assert result.returncode != 0
    assert "DB_PREFIX" in result.stderr
    assert not stub_tools.log_file.exists()

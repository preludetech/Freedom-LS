"""The Security Checks workflow installs the committed lock and runs each tool as the project configures it."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.workflow_yaml import load_jobs

pytestmark = pytest.mark.dev_tooling

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/security.yml"

LOCKED_SYNC_JOBS = ["bandit"]


def _run_commands(job_name: str) -> list[str]:
    return [
        step["run"] for step in load_jobs(WORKFLOW)[job_name]["steps"] if "run" in step
    ]


@pytest.mark.parametrize("job_name", LOCKED_SYNC_JOBS)
def test_uv_sync_step_uses_locked(job_name: str) -> None:
    sync_commands = [c for c in _run_commands(job_name) if "uv sync" in c]

    assert sync_commands == ["uv sync --locked"]


def test_bandit_reads_the_project_config_and_passes_no_exclude_flag() -> None:
    bandit_command = next(c for c in _run_commands("bandit") if "bandit" in c)

    assert ("-c pyproject.toml" in bandit_command, " -x " in bandit_command) == (
        True,
        False,
    )

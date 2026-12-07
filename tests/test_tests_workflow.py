"""Every `uv sync` in the Tests workflow installs exactly what `uv.lock` records."""

from __future__ import annotations

from pathlib import Path
from typing import NotRequired, TypedDict, cast

import pytest
import yaml

pytestmark = pytest.mark.dev_tooling


Step = TypedDict(
    "Step",
    {
        "name": NotRequired[str],
        "uses": NotRequired[str],
        "run": NotRequired[str],
        "env": NotRequired[dict[str, str]],
        "with": NotRequired[dict[str, str]],
    },
)


class Job(TypedDict):
    steps: list[Step]


WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/tests.yml"


def _uv_sync_steps() -> list[tuple[str, str]]:
    jobs = yaml.safe_load(WORKFLOW.read_text())["jobs"]
    return [
        (f"{job_name}-step{index}", step["run"])
        for job_name, job in jobs.items()
        for index, step in enumerate(job.get("steps", []))
        if "uv sync" in step.get("run", "")
    ]


UV_SYNC_STEPS = _uv_sync_steps()


def test_workflow_has_uv_sync_steps() -> None:
    assert UV_SYNC_STEPS


@pytest.mark.parametrize(
    "command",
    [command for _, command in UV_SYNC_STEPS],
    ids=[step_id for step_id, _ in UV_SYNC_STEPS],
)
def test_uv_sync_step_uses_locked(command: str) -> None:
    assert "uv sync --locked" in command


def _workflow_jobs() -> dict[str, Job]:
    return cast("dict[str, Job]", yaml.safe_load(WORKFLOW.read_text())["jobs"])


def _run_commands() -> list[str]:
    return [
        step["run"]
        for job in _workflow_jobs().values()
        for step in job.get("steps", [])
        if "run" in step
    ]


@pytest.mark.parametrize("forbidden", ["claude_plugins/", ".claude/"])
def test_no_run_step_names_a_plugin_path(forbidden: str) -> None:
    assert [command for command in _run_commands() if forbidden in command] == []


@pytest.mark.parametrize(
    "job_name", ["unit-tests", "playwright-tests", "standalone-tests"]
)
def test_test_job_records_and_uploads_its_group_report(job_name: str) -> None:
    steps = _workflow_jobs()[job_name]["steps"]
    run_step = next(step for step in steps if step.get("name") == "Run tests")
    uploaded = [
        step["with"]["name"]
        for step in steps
        if str(step.get("uses", "")).startswith("actions/upload-artifact")
    ]

    assert (
        "-p run_record" in run_step["run"],
        run_step["env"]["PYTHONPATH"],
        [name for name in uploaded if name.startswith("group-report-")] != [],
    ) == (True, "scripts", True)


def test_workflow_has_no_partition_check_step() -> None:
    names = [
        step.get("name")
        for job in _workflow_jobs().values()
        for step in job.get("steps", [])
    ]

    assert "Check the partition" not in names

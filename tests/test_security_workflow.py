"""The Security Checks workflow installs the committed lock and runs each tool as the project configures it."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.workflow_yaml import load_jobs

pytestmark = pytest.mark.dev_tooling

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/security.yml"

LOCKED_SYNC_JOBS = ["bandit", "django-check-deploy", "pip-audit"]

DEPLOY_JOB = "django-check-deploy"

BUCKET_NAME_VARS = [
    "AWS_S3_PUBLIC_BUCKET_NAME",
    "AWS_S3_COURSE_MEDIA_BUCKET_NAME",
    "AWS_S3_USER_UPLOADS_BUCKET_NAME",
    "AWS_S3_CERTIFICATES_BUCKET_NAME",
    "AWS_S3_PROFILE_PICTURES_BUCKET_NAME",
    "AWS_S3_GENERATED_BUCKET_NAME",
    "AWS_S3_DEFAULT_BUCKET_NAME",
]


def _deploy_env() -> dict[str, str]:
    return load_jobs(WORKFLOW)[DEPLOY_JOB].get("env", {})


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


def test_pip_audit_run_step_is_not_strict() -> None:
    audit_command = next(c for c in _run_commands("pip-audit") if "pip-audit" in c)

    assert "--strict" not in audit_command


def test_every_ignored_vulnerability_has_a_comment_naming_its_id() -> None:
    audit_command = next(c for c in _run_commands("pip-audit") if "pip-audit" in c)
    ignored_ids = re.findall(r"--ignore-vuln\s+(\S+)", audit_command)
    comment_lines = [
        line
        for line in WORKFLOW.read_text().splitlines()
        if line.strip().startswith("#")
    ]

    uncommented = [
        vuln_id
        for vuln_id in ignored_ids
        if not any(vuln_id in line for line in comment_lines)
    ]

    assert uncommented == []


def test_deploy_check_names_a_distinct_bucket_for_each_storage_purpose() -> None:
    env = _deploy_env()

    bucket_names = [env.get(var) for var in BUCKET_NAME_VARS]

    assert (None in bucket_names, len(set(bucket_names))) == (
        False,
        len(BUCKET_NAME_VARS),
    )


def test_deploy_check_sets_no_shared_bucket_credentials_or_settings_module() -> None:
    forbidden = [
        name
        for name in _deploy_env()
        if name
        in {
            "AWS_STORAGE_BUCKET_NAME",
            "AWS_QUERYSTRING_AUTH",
            "AWS_S3_CUSTOM_DOMAIN",
            "DJANGO_SETTINGS_MODULE",
        }
        or name.endswith(("ACCESS_KEY_ID", "SECRET_ACCESS_KEY"))
    ]

    assert forbidden == []


def test_deploy_check_builds_tailwind_between_npm_ci_and_the_check() -> None:
    commands = _run_commands(DEPLOY_JOB)

    positions = [
        next(i for i, c in enumerate(commands) if needle in c)
        for needle in ("npm ci", "npm run tailwind_build", "check --deploy")
    ]

    assert positions == sorted(positions)

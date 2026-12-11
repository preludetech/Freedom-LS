"""Load a GitHub Actions workflow file into typed jobs and steps."""

from __future__ import annotations

from pathlib import Path
from typing import NotRequired, TypedDict, cast

import yaml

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
    env: NotRequired[dict[str, str]]


def load_jobs(path: Path) -> dict[str, Job]:
    return cast("dict[str, Job]", yaml.safe_load(path.read_text())["jobs"])

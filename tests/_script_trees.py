"""Helpers for the tests that run a script or command as a subprocess.

Sharing them here keeps `subprocess.run` (and its `S603` exemption) to one place.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def run_command(
    command: list[str], project: Path, environment: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        command,
        cwd=project,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def run_script(
    script: Path, project: Path, *args: str, environment: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return run_command([sys.executable, str(script), *args], project, environment)

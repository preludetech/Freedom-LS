"""The files `.claude/sdd/config.md` points at exist.

A value outside the repository comes from a plugin checkout that CI does not have, so a missing
one skips and names the key.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.plugin_directories import REPO_ROOT, configured_path

pytestmark = pytest.mark.dev_tooling

SDD_CONFIG = REPO_ROOT / ".claude/sdd/config.md"


def configured_file(key: str) -> Path:
    path = configured_path(SDD_CONFIG, key)
    if not path.is_file() and not path.is_relative_to(REPO_ROOT):
        pytest.skip(
            f"{path} is missing: `{key}` in .claude/sdd/config.md points outside the repo"
        )
    return path


def test_configured_flaky_test_guide_exists() -> None:
    assert configured_file("Flaky test guide").is_file()


def test_configured_test_runner_exists() -> None:
    assert configured_file("Test runner").is_file()

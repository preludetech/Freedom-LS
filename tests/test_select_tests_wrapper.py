"""The committed `select_tests.sh` and `run_tests.sh` wrappers match the plugin's templates."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.plugin_directories import plugin_directory

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
WRAPPER_DIR = REPO_ROOT / ".claude" / "ds" / "scripts"
DS_DIRECTORY = plugin_directory("ds directory")
TEMPLATE_DIR = DS_DIRECTORY / "templates" / "wrapper_scripts"


@pytest.mark.parametrize("name", ["select_tests", "run_tests"])
def test_template_differs_from_the_generated_wrapper_only_on_the_plugin_line(
    name: str,
) -> None:
    # Arrange
    template_lines = (TEMPLATE_DIR / f"{name}.sh").read_text().splitlines()
    wrapper_lines = (WRAPPER_DIR / f"{name}.sh").read_text().splitlines()

    # Act
    differing = [
        (t, w) for t, w in zip(template_lines, wrapper_lines, strict=True) if t != w
    ]

    # Assert
    assert differing == [('PLUGIN="{{plugin}}"', f'PLUGIN="{DS_DIRECTORY}"')]

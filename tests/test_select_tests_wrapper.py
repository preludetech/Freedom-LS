"""Tests for the generated `select_tests.sh` and `run_tests.sh` wrappers.

`uv` is replaced with a stub executable that only logs its own invocation, so the
real plugin scripts never run.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import pytest

from tests.plugin_directories import plugin_directory
from tests.stub_tools import StubTools, run_script, write_stub

REPO_ROOT = Path(__file__).resolve().parents[1]
WRAPPER_DIR = REPO_ROOT / ".claude" / "ds" / "scripts"
DS_DIRECTORY = plugin_directory("ds directory")
TEMPLATE_DIR = DS_DIRECTORY / "templates" / "wrapper_scripts"
PLUGIN_SCRIPT_DIR = DS_DIRECTORY / "scripts"


@dataclass(frozen=True)
class WrapperCase:
    template: Path
    wrapper: Path
    plugin_script: Path


WRAPPER_CASES = [
    pytest.param(
        WrapperCase(
            template=TEMPLATE_DIR / f"{name}.sh",
            wrapper=WRAPPER_DIR / f"{name}.sh",
            plugin_script=PLUGIN_SCRIPT_DIR / f"{name}.py",
        ),
        id=name,
    )
    for name in ("select_tests", "run_tests")
]


@pytest.fixture
def stub_tools(tmp_path: Path) -> StubTools:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    write_stub(bin_dir / "uv", exit_var="STUB_UV_EXIT_CODE")
    return StubTools(bin_dir=bin_dir, log_file=tmp_path / "log.txt")


@pytest.mark.parametrize("case", WRAPPER_CASES)
def test_wrapper_runs_the_plugin_script_with_its_arguments_through_uv(
    case: WrapperCase, stub_tools: StubTools, tmp_path: Path
) -> None:
    # Arrange
    environment = stub_tools.env()

    # Act
    result = run_script(case.wrapper, tmp_path, environment, args=["a.py", "b.py"])

    # Assert
    (logged,) = stub_tools.log_lines()
    command, subcommand, interpreter, script, *arguments = logged.split()
    assert result.returncode == 0
    assert [command, subcommand, interpreter] == ["uv", "run", "python"]
    assert os.path.normpath(script) == str(case.plugin_script)
    assert arguments == ["a.py", "b.py"]


@pytest.mark.parametrize("case", WRAPPER_CASES)
def test_wrapper_exits_with_the_exit_code_of_uv(
    case: WrapperCase, stub_tools: StubTools, tmp_path: Path
) -> None:
    # Arrange
    environment = stub_tools.env(STUB_UV_EXIT_CODE=2)

    # Act
    result = run_script(case.wrapper, tmp_path, environment)

    # Assert
    assert result.returncode == 2


@pytest.mark.parametrize("case", WRAPPER_CASES)
def test_template_differs_from_the_generated_wrapper_only_on_the_plugin_line(
    case: WrapperCase,
) -> None:
    # Arrange
    template_lines = case.template.read_text().splitlines()
    wrapper_lines = case.wrapper.read_text().splitlines()

    # Act
    differing = [
        (t, w) for t, w in zip(template_lines, wrapper_lines, strict=True) if t != w
    ]

    # Assert
    assert differing == [('PLUGIN="{{plugin}}"', f'PLUGIN="{DS_DIRECTORY}"')]


@pytest.mark.parametrize("case", WRAPPER_CASES)
def test_wrapper_runs_the_plugin_script_from_the_project_root(
    case: WrapperCase, stub_tools: StubTools, tmp_path: Path
) -> None:
    # Arrange
    (stub_tools.bin_dir / "uv").write_text(
        '#!/bin/sh\nprintf \'%s\\n\' "$PWD" >> "$STUB_LOG_FILE"\n'
    )
    environment = stub_tools.env()

    # Act
    result = run_script(case.wrapper, tmp_path, environment)

    # Assert
    assert result.returncode == 0
    assert stub_tools.log_lines() == [str(REPO_ROOT)]


def test_select_tests_wrapper_passes_the_remote_switch_to_the_script(
    stub_tools: StubTools, tmp_path: Path
) -> None:
    # Arrange
    (stub_tools.bin_dir / "uv").write_text(
        '#!/bin/sh\nprintf \'%s\\n\' "$DS_TEST_REMOTE" >> "$STUB_LOG_FILE"\n'
    )
    environment = stub_tools.env(DS_TEST_REMOTE="off")

    # Act
    result = run_script(WRAPPER_DIR / "select_tests.sh", tmp_path, environment)

    # Assert
    assert result.returncode == 0
    assert stub_tools.log_lines() == ["off"]

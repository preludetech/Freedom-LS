"""`claude.sh` loads the control-plane plugins and refuses to start without them."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._script_trees import run_command

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which("bash") or "/bin/bash"
LAUNCHER = REPO_ROOT / "claude.sh"
CONTROL_PLANE_PLUGIN_NAMES = [
    "writing",
    "drawio",
    "django-stack",
    "sdd",
    "plugin-base",
    "user-docs",
    "ux-practice",
    "eng-practice",
]


def write_stub_claude(bin_dir: Path, record: Path) -> None:
    bin_dir.mkdir()
    stub = bin_dir / "claude"
    stub.write_text(f'#!/bin/sh\nprintf \'%s\\n\' "$@" > "{record}"\n')
    stub.chmod(0o755)


def run_launcher(
    tmp_path: Path, plugins_root: Path, *args: str
) -> tuple[subprocess.CompletedProcess[str], Path]:
    record = tmp_path / "claude_args.txt"
    bin_dir = tmp_path / "bin"
    write_stub_claude(bin_dir, record)
    launcher_variables = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "CONTROL_PLANE_PLUGINS": str(plugins_root),
        # A missing checkout keeps the optional panel-framework plugin out of the arguments.
        "PANEL_FRAMEWORK_PLUGINS": str(tmp_path / "no_panel_framework"),
    }
    result = run_command([BASH, str(LAUNCHER), *args], REPO_ROOT, launcher_variables)
    return result, record


def write_manifests(plugins_root: Path, names: list[str]) -> None:
    for name in names:
        manifest_dir = plugins_root / name / ".claude-plugin"
        manifest_dir.mkdir(parents=True)
        (manifest_dir / "plugin.json").write_text("{}")


def test_refuses_to_start_when_a_control_plane_plugin_is_missing(
    tmp_path: Path,
) -> None:
    plugins_root = tmp_path / "plugins"
    plugins_root.mkdir()

    result, record = run_launcher(tmp_path, plugins_root)

    assert result.returncode != 0
    assert f"{plugins_root}/writing/.claude-plugin/plugin.json" in result.stderr
    assert "CONTROL_PLANE_PLUGINS" in result.stderr
    assert not record.exists()


def test_passes_a_plugin_dir_for_every_plugin_then_the_callers_arguments(
    tmp_path: Path,
) -> None:
    plugins_root = tmp_path / "plugins"
    write_manifests(plugins_root, CONTROL_PLANE_PLUGIN_NAMES)

    result, record = run_launcher(tmp_path, plugins_root, "--resume", "abc")

    assert result.returncode == 0, result.stderr
    expected_plugin_dirs = [
        *(str(plugins_root / name) for name in CONTROL_PLANE_PLUGIN_NAMES),
        *(
            str(REPO_ROOT / "claude_plugins" / name)
            for name in ["fls-dev", "extracted-packages"]
        ),
    ]
    arguments = record.read_text().splitlines()
    plugin_dirs = [
        os.path.normpath(arguments[index + 1])
        for index, argument in enumerate(arguments)
        if argument == "--plugin-dir"
    ]
    assert plugin_dirs == expected_plugin_dirs
    assert arguments[-2:] == ["--resume", "abc"]

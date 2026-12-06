"""Tests for `init_plugin.py`, the script every plugin's init runs through `plugin-base`.

The script runs as a subprocess against a throwaway plugin directory and a throwaway project
named with `--project`.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "claude_plugins" / "plugin-base" / "scripts" / "init_plugin.py"

CONFIG_TEMPLATE = """# Example Configuration

## Server

- Base URL: http://127.0.0.1:8000
- Port finder:

## Hooks

-
"""


@pytest.fixture
def project(tmp_path: Path) -> Path:
    path = tmp_path / "project"
    path.mkdir()
    return path


def make_plugin(plugin: Path, **templates: str) -> Path:
    """A plugin named `example`; a keyword's `__` becomes `.` in the template's file name."""
    (plugin / ".claude-plugin").mkdir(parents=True)
    (plugin / ".claude-plugin" / "plugin.json").write_text('{"name": "example"}')
    (plugin / "templates").mkdir()
    for name, text in templates.items():
        (plugin / "templates" / name.replace("__", ".")).write_text(text)
    return plugin


def run_init(plugin: Path, project: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, str(SCRIPT), str(plugin), "--project", str(project)],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )


def read_settings(project: Path) -> dict[str, dict[str, list[str]]]:
    loaded: dict[str, dict[str, list[str]]] = json.loads(
        (project / ".claude" / "settings.json").read_text()
    )
    return loaded


def test_absent_settings_file_is_created_from_the_template(
    tmp_path: Path, project: Path
) -> None:
    plugin = make_plugin(
        tmp_path / "plugin",
        settings__json='{"permissions": {"allow": ["Skill(example:*)"]}}',
    )

    result = run_init(plugin, project)

    assert result.returncode == 0, result.stderr
    assert read_settings(project) == {"permissions": {"allow": ["Skill(example:*)"]}}


def test_existing_settings_keep_their_entries_and_gain_the_missing_ones(
    tmp_path: Path, project: Path
) -> None:
    plugin = make_plugin(
        tmp_path / "plugin",
        settings__json=json.dumps(
            {
                "permissions": {"allow": ["Bash(ls:*)", "Skill(example:*)"]},
                "worktree": {"baseRef": "head"},
            }
        ),
    )
    (project / ".claude").mkdir()
    (project / ".claude" / "settings.json").write_text(
        json.dumps(
            {
                "permissions": {
                    "_comment": "kept",
                    "allow": ["Bash(pwd:*)", "Bash(ls:*)"],
                    "deny": ["Read(.env)"],
                },
                "worktree": {"baseRef": "main"},
            }
        )
    )

    run_init(plugin, project)

    assert read_settings(project) == {
        "permissions": {
            "_comment": "kept",
            "allow": ["Bash(pwd:*)", "Bash(ls:*)", "Skill(example:*)"],
            "deny": ["Read(.env)"],
        },
        "worktree": {"baseRef": "main"},
    }


def test_invalid_settings_json_stops_before_anything_is_written(
    tmp_path: Path, project: Path
) -> None:
    plugin = make_plugin(
        tmp_path / "plugin",
        settings__json='{"permissions": {"allow": ["Skill(example:*)"]}}',
        config__md=CONFIG_TEMPLATE,
        gitignore=".claude/example/config.local.md\n",
    )
    (project / ".claude").mkdir()
    (project / ".claude" / "settings.json").write_text("{not json")

    result = run_init(plugin, project)

    assert result.returncode != 0
    assert "settings.json" in result.stderr
    assert sorted(path.name for path in project.rglob("*")) == [
        ".claude",
        "settings.json",
    ]


def test_plugin_placeholder_is_relative_for_a_plugin_inside_the_project(
    project: Path,
) -> None:
    plugin = make_plugin(
        project / "plugins" / "example",
        settings__json='{"permissions": {"allow": ["Bash({{plugin}}/scripts/a.sh:*)"]}}',
    )

    run_init(plugin, project)

    assert read_settings(project)["permissions"]["allow"] == [
        "Bash(plugins/example/scripts/a.sh:*)"
    ]


def test_plugin_placeholder_is_absolute_for_a_plugin_outside_the_project(
    tmp_path: Path, project: Path
) -> None:
    plugin = make_plugin(
        tmp_path / "plugin",
        settings__json='{"permissions": {"allow": ["Bash({{plugin}}/scripts/a.sh:*)"]}}',
    )

    run_init(plugin, project)

    assert read_settings(project)["permissions"]["allow"] == [
        f"Bash({tmp_path}/plugin/scripts/a.sh:*)"
    ]


def test_wrapper_script_is_installed_executable_and_names_the_plugin(
    project: Path,
) -> None:
    plugin = make_plugin(project / "plugins" / "example")
    (plugin / "templates" / "wrapper_scripts").mkdir()
    (plugin / "templates" / "wrapper_scripts" / "hello.sh").write_text(
        '#!/bin/sh\necho "{{plugin}}"\n'
    )

    run_init(plugin, project)

    wrapper = project / ".claude" / "example" / "scripts" / "hello.sh"
    printed = subprocess.run(  # noqa: S603
        [str(wrapper)], capture_output=True, text=True, check=True
    )
    assert printed.stdout == "plugins/example\n"


def test_existing_wrapper_script_is_kept(project: Path) -> None:
    plugin = make_plugin(project / "plugins" / "example")
    (plugin / "templates" / "wrapper_scripts").mkdir()
    (plugin / "templates" / "wrapper_scripts" / "hello.sh").write_text("new\n")
    wrapper = project / ".claude" / "example" / "scripts" / "hello.sh"
    wrapper.parent.mkdir(parents=True)
    wrapper.write_text("customised\n")

    run_init(plugin, project)

    assert wrapper.read_text() == "customised\n"


def test_absent_config_is_copied_from_the_template(
    tmp_path: Path, project: Path
) -> None:
    plugin = make_plugin(tmp_path / "plugin", config__md=CONFIG_TEMPLATE)

    run_init(plugin, project)

    assert (
        project / ".claude" / "example" / "config.md"
    ).read_text() == CONFIG_TEMPLATE


def test_existing_config_gains_a_missing_key_and_a_missing_section(
    tmp_path: Path, project: Path
) -> None:
    plugin = make_plugin(tmp_path / "plugin", config__md=CONFIG_TEMPLATE)
    config = project / ".claude" / "example" / "config.md"
    config.parent.mkdir(parents=True)
    config.write_text(
        "# Example Configuration\n\n"
        "## Server\n\n"
        "<!-- mine -->\n"
        "- Base URL: https://example.test\n\n"
        "## Own Section\n\n"
        "- Own key: kept\n"
    )

    run_init(plugin, project)

    assert config.read_text() == (
        "# Example Configuration\n\n"
        "## Server\n\n"
        "<!-- mine -->\n"
        "- Base URL: https://example.test\n"
        "- Port finder:\n\n"
        "## Own Section\n\n"
        "- Own key: kept\n\n"
        "## Hooks\n\n"
        "-\n"
    )


def test_local_config_is_copied_only_when_absent(tmp_path: Path, project: Path) -> None:
    plugin = make_plugin(tmp_path / "plugin", config__local__md="# Template\n")
    local = project / ".claude" / "example" / "config.local.md"
    local.parent.mkdir(parents=True)
    local.write_text("# Mine\n")

    run_init(plugin, project)

    assert local.read_text() == "# Mine\n"


def test_gitignore_gains_only_the_missing_lines(tmp_path: Path, project: Path) -> None:
    plugin = make_plugin(
        tmp_path / "plugin", gitignore=".claude/example/config.local.md\n.work/\n"
    )
    (project / ".gitignore").write_text("node_modules/\n.work/")

    run_init(plugin, project)

    assert (project / ".gitignore").read_text() == (
        "node_modules/\n.work/\n.claude/example/config.local.md\n"
    )


def test_absent_gitignore_is_created(tmp_path: Path, project: Path) -> None:
    plugin = make_plugin(tmp_path / "plugin", gitignore=".work/\n")

    run_init(plugin, project)

    assert (project / ".gitignore").read_text() == ".work/\n"


def test_second_run_reports_nothing_to_add(tmp_path: Path, project: Path) -> None:
    plugin = make_plugin(
        tmp_path / "plugin",
        settings__json='{"permissions": {"allow": ["Skill(example:*)"]}}',
        config__md=CONFIG_TEMPLATE,
        config__local__md="# Local\n",
        gitignore=".claude/example/config.local.md\n",
    )
    run_init(plugin, project)

    result = run_init(plugin, project)

    assert result.stdout.strip() == "nothing to add"


def test_plugin_with_no_templates_has_nothing_to_add(
    tmp_path: Path, project: Path
) -> None:
    plugin = make_plugin(tmp_path / "plugin")

    result = run_init(plugin, project)

    assert (result.returncode, result.stdout.strip()) == (0, "nothing to add")

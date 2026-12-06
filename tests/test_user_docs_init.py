"""The user-docs templates, init command, init steps and flow-map resource."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.dev_tooling

USER_DOCS = Path(__file__).resolve().parents[1] / "claude_plugins/user-docs"
TEMPLATE = USER_DOCS / "templates/config.md"
INIT = USER_DOCS / "commands/init.md"
INIT_STEPS = USER_DOCS / "resources/init_steps.md"
SETTINGS_TEMPLATE = USER_DOCS / "templates/settings.json"
GITIGNORE_TEMPLATE = USER_DOCS / "templates/gitignore"
FLOW_MAP = USER_DOCS / "resources/flow_map.md"

SINGLE_VALUE_KEYS = [
    "Manual directory",
    "Flow map",
    "Base branch",
    "Vocabulary",
    "Playwright MCP",
    "Screenshot directory",
    "Port finder",
    "Dev server start",
    "Dev server stop",
    "Base URL",
    "Screenshot prep",
    "Image compressor",
    "Image size limit (KB)",
    "Data helper",
    "Page sources guide",
    "Commit command",
    "Idea folder",
    "Idea standard",
    "Upstream name",
    "Upstream path",
    "Bug classification",
]
SECTIONS = [
    "Manual",
    "Audiences",
    "Browser and server",
    "Images",
    "Project guides",
    "Commits and ideas",
    "Upstream",
]
KEY_LINE = re.compile(r"^- ([^:\n]+):[ ]?(.*)$")


def template_lines() -> list[str]:
    return TEMPLATE.read_text().splitlines()


def key_values() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in template_lines():
        match = KEY_LINE.match(line)
        if match:
            values[match.group(1)] = match.group(2).strip()
    return values


def test_template_has_one_section_per_key_group() -> None:
    headings = [line[3:] for line in template_lines() if line.startswith("## ")]
    assert headings == SECTIONS


@pytest.mark.parametrize("key", SINGLE_VALUE_KEYS)
def test_template_holds_each_key(key: str) -> None:
    assert key in key_values()


@pytest.mark.parametrize("key", SINGLE_VALUE_KEYS)
def test_template_key_has_a_help_line_above_it(key: str) -> None:
    lines = template_lines()
    index = next(i for i, line in enumerate(lines) if line.startswith(f"- {key}:"))
    above = lines[index - 1]
    assert above.strip()
    assert not above.startswith(("#", "- "))


def test_only_the_flow_map_ships_with_a_value() -> None:
    filled = {key: value for key, value in key_values().items() if value}
    assert filled == {"Flow map": ".claude/user-docs/flows.md"}


def test_audiences_section_has_help_and_no_audience_lines() -> None:
    text = TEMPLATE.read_text()
    section = text.split("## Audiences", 1)[1].split("\n## ", 1)[0]
    assert "<folder> | <reader-facing name> | <description>" in section
    bullets = [line for line in section.splitlines() if line.startswith("- ")]
    assert bullets == []


@pytest.mark.parametrize(
    ("key", "placeholders"),
    [
        ("Port finder", []),
        ("Dev server start", ["<PORT>", "<PROJECT_ROOT>"]),
        ("Dev server stop", ["<PORT>", "<PROJECT_ROOT>"]),
        ("Base URL", ["<PORT>"]),
        ("Image compressor", ["<KB>", "<DIR>"]),
        ("Data helper", ["<agent name> | <guide path>"]),
    ],
)
def test_help_text_names_the_placeholders(key: str, placeholders: list[str]) -> None:
    lines = template_lines()
    index = next(i for i, line in enumerate(lines) if line.startswith(f"- {key}:"))
    help_line = lines[index - 1]
    for placeholder in placeholders:
        assert placeholder in help_line


def test_template_opening_says_local_file_wins() -> None:
    opening = "\n".join(template_lines()[:8])
    assert "config.local.md" in opening
    assert "key by key" in opening


def test_init_runs_the_shared_plugin_init() -> None:
    assert "/plugin-base:init ${CLAUDE_PLUGIN_ROOT}" in INIT.read_text()


def test_settings_template_allows_the_skill_and_each_script_in_three_forms() -> None:
    allow = json.loads(SETTINGS_TEMPLATE.read_text())["permissions"]["allow"]
    assert "Skill(user-docs:*)" in allow
    for script in sorted((USER_DOCS / "scripts").glob("*.sh")):
        path = f"{{{{plugin}}}}/scripts/{script.name}"
        for form in (f"Bash({path}:*)", f"Bash(bash {path}:*)", f"Bash(./{path}:*)"):
            assert form in allow


def test_gitignore_template_lists_the_local_config() -> None:
    assert ".claude/user-docs/config.local.md" in (
        GITIGNORE_TEMPLATE.read_text().splitlines()
    )


def test_init_steps_create_the_flow_map_and_list_blank_keys() -> None:
    text = INIT_STEPS.read_text()
    assert "<plugin>/resources/flow_map.md" in text
    assert "every blank key" in text
    assert "`Playwright MCP`" in text


def test_flow_map_resource_names_the_four_parts_of_a_flow() -> None:
    text = FLOW_MAP.read_text()
    for part in ("- Seed:", "- Start:", "- Personas:", "- Actors:"):
        assert part in text
    assert "## <flow-id>" in text

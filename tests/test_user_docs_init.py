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
CONFIG_KEYS = USER_DOCS / "resources/config_keys.md"

SINGLE_VALUE_KEYS = [
    "Manual directory",
    "Flow map",
    "Base branch",
    "Vocabulary",
    "Role table audiences",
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
    "Permission sources guide",
    "Commit command",
    "Hotfix command",
    "Idea folder",
    "Idea standard",
    "Diagram skill",
    "Baseline seed",
    "After seed",
    "Persona map",
    "Upstream name",
    "Upstream path",
    "Bug classification",
    "Upstream flow map",
    "Upstream manual",
]
SECTIONS = [
    "Manual",
    "Audiences",
    "Browser and server",
    "Images",
    "Project guides",
    "Commits and ideas",
    "Diagrams",
    "Project data",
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
def test_config_keys_resource_explains_each_key(key: str) -> None:
    assert f"- **{key}**:" in CONFIG_KEYS.read_text()


def test_config_keys_resource_has_the_template_sections() -> None:
    headings = [
        line[3:]
        for line in CONFIG_KEYS.read_text().splitlines()
        if line.startswith("## ")
    ]
    assert headings == SECTIONS


def test_only_the_flow_map_ships_with_a_value() -> None:
    filled = {key: value for key, value in key_values().items() if value}
    assert filled == {"Flow map": ".claude/user-docs/flows.md"}


def test_audiences_section_ships_empty() -> None:
    section = TEMPLATE.read_text().split("## Audiences", 1)[1].split("\n## ", 1)[0]
    assert section.strip() == ""


def test_config_keys_resource_gives_the_audience_line_shape() -> None:
    assert "<folder> | <reader-facing name> | <description>" in CONFIG_KEYS.read_text()


@pytest.mark.parametrize(
    ("key", "placeholders"),
    [
        ("Port finder", []),
        ("Dev server start", ["<PORT>", "<PROJECT_ROOT>"]),
        ("Dev server stop", ["<PORT>", "<PROJECT_ROOT>"]),
        ("Base URL", ["<PORT>"]),
        ("Image compressor", ["<KB>", "<DIR>"]),
        ("Data helper", ["<agent name> | <guide path>"]),
        ("After seed", ["<PERSONA_MAP>", "<FLOW_ID>"]),
    ],
)
def test_config_keys_resource_names_the_placeholders(
    key: str, placeholders: list[str]
) -> None:
    text = " ".join(CONFIG_KEYS.read_text().split())
    entry = text.split(f"- **{key}**:", 1)[1].split(" - **", 1)[0]
    for placeholder in placeholders:
        assert placeholder in entry


def test_config_keys_resource_says_what_a_blank_permission_guide_blocks() -> None:
    text = " ".join(CONFIG_KEYS.read_text().split())
    assert "status: blocked · needs: Permission sources guide" in text


def test_each_role_key_closes_its_section() -> None:
    keys: dict[str, list[str]] = {}
    section = ""
    for line in template_lines():
        if line.startswith("## "):
            section = line[3:]
            keys[section] = []
        match = KEY_LINE.match(line)
        if match:
            keys[section].append(match.group(1))
    assert keys["Manual"][-1] == "Role table audiences"
    assert keys["Project guides"][-1] == "Permission sources guide"


def test_init_steps_leave_both_role_keys_unlisted_when_blank_together() -> None:
    text = " ".join(INIT_STEPS.read_text().split())
    assert "`Role table audiences` and `Permission sources guide`" in text


def test_template_opening_points_at_the_key_meanings_and_says_local_file_wins() -> None:
    opening = "\n".join(template_lines()[:8])
    assert "resources/config_keys.md" in opening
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


def test_gitignore_template_lists_the_render_progress_file() -> None:
    assert ".claude/user-docs/render-progress.md" in (
        GITIGNORE_TEMPLATE.read_text().splitlines()
    )


def test_init_steps_create_the_flow_map_and_list_blank_keys() -> None:
    text = INIT_STEPS.read_text()
    assert "resources/flow_map.md" in text
    assert "<plugin>/resources/config_keys.md" in text
    assert "every blank key" in text
    assert "`Playwright MCP`" in text


def test_flow_map_resource_names_the_four_parts_of_a_flow() -> None:
    text = FLOW_MAP.read_text()
    for part in ("- Seed:", "- Start:", "- Personas:", "- Actors:"):
        assert part in text
    assert "## <flow-id>" in text

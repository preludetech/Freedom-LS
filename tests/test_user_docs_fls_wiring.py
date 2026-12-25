"""The user-docs plugin is loaded, permitted and configured in this repository."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from tests.plugin_directories import plugin_directory

pytestmark = pytest.mark.dev_tooling

ROOT = Path(__file__).resolve().parents[1]
USER_DOCS = plugin_directory("user-docs directory")
SETTINGS = ROOT / ".claude/settings.json"
CONFIG = ROOT / ".claude/user-docs/config.md"
TEMPLATE = USER_DOCS / "templates/config.md"
SCRIPTS = sorted((USER_DOCS / "scripts").glob("*.sh"))
KEY_LINE = re.compile(r"^- ([^:|]+):", re.MULTILINE)


def _settings() -> dict[str, object]:
    settings: dict[str, object] = json.loads(SETTINGS.read_text())
    return settings


def _allow() -> list[str]:
    permissions = _settings()["permissions"]
    assert isinstance(permissions, dict)
    allow = permissions["allow"]
    assert isinstance(allow, list)
    return allow


def _template_keys() -> list[str]:
    return KEY_LINE.findall(TEMPLATE.read_text())


def unallowed_script_commands(allow: list[str]) -> list[str]:
    return [
        command
        for script in SCRIPTS
        for command in (f"Bash({script}:*)", f"Bash(bash {script}:*)")
        if command not in allow
    ]


def test_settings_enable_the_plugin_and_allow_its_skills_scripts_and_browser() -> None:
    enabled = _settings()["enabledPlugins"]
    allow = _allow()

    assert isinstance(enabled, dict)
    assert enabled["user-docs"] is True
    assert "Skill(user-docs:*)" in allow
    assert "mcp__plugin_ds_playwright__*" in allow
    assert SCRIPTS, f"no scripts under {USER_DOCS / 'scripts'}"
    assert unallowed_script_commands(allow) == []


def test_settings_hooks_match_main() -> None:
    for ref in ("origin/main", "main"):
        shown = subprocess.run(  # noqa: S603
            ["git", "show", f"{ref}:.claude/settings.json"],  # noqa: S607
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if shown.returncode == 0:
            assert _settings()["hooks"] == json.loads(shown.stdout)["hooks"]
            return
    pytest.skip("neither origin/main nor main is available")


def test_config_holds_every_template_key() -> None:
    present = set(KEY_LINE.findall(CONFIG.read_text()))

    assert set(_template_keys()) - present == set()


INIT = ROOT / "claude_plugins/fls-dev/resources/init_steps.md"
UPSTREAM_KEYS = {
    "Upstream name",
    "Upstream path",
    "Bug classification",
    "Upstream flow map",
    "Upstream manual",
}
PATH_KEYS = (
    "Flow map",
    "Page sources guide",
    "Permission sources guide",
    "Vocabulary",
    "Idea standard",
    "Hotfix command",
)


def _config_values() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in CONFIG.read_text().splitlines():
        match = re.match(r"^- ([^:|]+):[ \t]*(.*)$", line)
        if match:
            values[match.group(1)] = match.group(2).strip()
    return values


def _plugins_path(value: str) -> Path:
    return ROOT / value.replace("<PLUGINS_ROOT>/", "")


def _project_data_keys() -> set[str]:
    section = TEMPLATE.read_text().split("## Project data", 1)[1].split("\n## ", 1)[0]
    return set(KEY_LINE.findall(section))


FILLED_PROJECT_DATA_KEYS = {"After seed", "Example organisation", "Persona map"}


def test_every_key_is_filled_except_upstream_keys_and_the_baseline_seed() -> None:
    values = _config_values()

    blank = {key for key, value in values.items() if not value}
    assert _project_data_keys() >= FILLED_PROJECT_DATA_KEYS
    assert blank == UPSTREAM_KEYS | (_project_data_keys() - FILLED_PROJECT_DATA_KEYS)


def _configured_path(key: str) -> Path:
    path = _plugins_path(_config_values()[key])
    if not path.exists() and not path.is_relative_to(ROOT):
        pytest.skip(
            f"{path} is missing: `{key}` in .claude/user-docs/config.md points outside the repo"
        )
    return path


@pytest.mark.parametrize("key", PATH_KEYS)
def test_each_path_value_that_fls_fills_exists(key: str) -> None:
    assert _config_values()[key]
    assert _configured_path(key).exists()


def test_data_helper_guide_exists() -> None:
    value = _config_values()["Data helper"]

    assert _plugins_path(value.split("|")[1].strip()).is_file()


def test_init_command_names_every_template_key() -> None:
    init = INIT.read_text()

    missing = [key for key in _template_keys() if f"`{key}`" not in init]
    assert missing == []


MANUAL = ROOT / "docs/user_manual"
PERMISSION_GUIDE = (
    ROOT / "claude_plugins/fls-dev/resources/user_manual_permission_sources.md"
)
PERMISSION_SOURCE_FILES = (
    "freedom_ls/base_roles/roles.py",
    "freedom_ls/learner_management/capabilities.py",
    "freedom_ls/learner_management/queries.py",
    "freedom_ls/learner_management/role_assignment.py",
    "freedom_ls/messaging_policy/policy.py",
)


def test_role_table_audiences_name_audience_folders_of_the_manual() -> None:
    value = _config_values()["Role table audiences"]
    folders = [folder.strip() for folder in value.split(",")]
    audiences = {
        line.split(" | ")[0].removeprefix("- ")
        for line in CONFIG.read_text().splitlines()
        if re.match(r"^- \w+ \| .+ \| ", line)
    }

    for folder in folders:
        assert (MANUAL / folder).is_dir()
        assert folder in audiences


def test_every_source_path_the_permission_guide_names_exists() -> None:
    paths = set(re.findall(r"`(freedom_ls/[\w/]+\.py)`", PERMISSION_GUIDE.read_text()))

    assert paths >= set(PERMISSION_SOURCE_FILES)
    assert [path for path in paths if not (ROOT / path).is_file()] == []

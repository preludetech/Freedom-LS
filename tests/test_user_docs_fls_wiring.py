"""The user-docs plugin is loaded, permitted and configured in this repository."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.dev_tooling

ROOT = Path(__file__).resolve().parents[1]
USER_DOCS = ROOT / "claude_plugins/user-docs"
SETTINGS = ROOT / ".claude/settings.json"
CONFIG = ROOT / ".claude/user-docs/config.md"
TEMPLATE = USER_DOCS / "templates/config.md"
LOCAL_CONFIG_LINE = ".claude/user-docs/config.local.md"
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


def test_launcher_has_exactly_one_user_docs_plugin_dir_line() -> None:
    lines = [
        line
        for line in (ROOT / "claude.sh").read_text().splitlines()
        if "--plugin-dir" in line
        and line.rstrip(" \\").endswith('claude_plugins/user-docs"')
    ]

    assert len(lines) == 1


def test_settings_enable_the_plugin_and_allow_its_skills() -> None:
    enabled = _settings()["enabledPlugins"]

    assert isinstance(enabled, dict)
    assert enabled["user-docs"] is True
    assert "Skill(user-docs:*)" in _allow()


@pytest.mark.parametrize(
    "script", sorted((USER_DOCS / "scripts").glob("*.sh")), ids=lambda p: p.name
)
def test_settings_allow_each_script_in_all_three_spellings(script: Path) -> None:
    path = f"claude_plugins/user-docs/scripts/{script.name}"
    allow = _allow()

    assert f"Bash({path}:*)" in allow
    assert f"Bash(bash {path}:*)" in allow
    assert f"Bash(./{path}:*)" in allow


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


def test_gitignore_lists_the_local_config() -> None:
    lines = (ROOT / ".gitignore").read_text().splitlines()

    assert LOCAL_CONFIG_LINE in lines

"""No plugin depends on how Claude Code was started.

A plugin that is running is loaded. Its files never name a project's launcher script, so the
launcher can be renamed or deleted and the plugins loaded another way. Init adds a plugin to a
launcher only by following what the project already does, without naming it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGINS = REPO_ROOT / "claude_plugins"
TEXT_SUFFIXES = frozenset({".md", ".py", ".sh", ".js", ".json"})

BANNED = {
    "the launcher script": re.compile(r"claude\.sh"),
    "a plugin-loading flag": re.compile(r"--plugin-dir"),
    "the launcher's sentinel variable": re.compile(r"CLAUDE_PLUGINS_LOADED"),
}


# The settings template carries the project's session-start hook, which tells a user who
# started Claude Code without the plugins how to start it with them.
SESSION_HOOK_TEMPLATE = PLUGINS / "django-stack/templates/settings.json"


def _plugin_files() -> list[Path]:
    return sorted(
        path
        for path in PLUGINS.rglob("*")
        if path.is_file()
        and path.suffix in TEXT_SUFFIXES
        and path != SESSION_HOOK_TEMPLATE
    )


@pytest.mark.parametrize("label", sorted(BANNED))
def test_no_plugin_file_names(label: str) -> None:
    pattern = BANNED[label]
    offenders = [
        f"{path.relative_to(REPO_ROOT)}:{number}"
        for path in _plugin_files()
        for number, line in enumerate(path.read_text().splitlines(), start=1)
        if pattern.search(line)
    ]

    assert offenders == [], f"{label} is named in: {offenders}"

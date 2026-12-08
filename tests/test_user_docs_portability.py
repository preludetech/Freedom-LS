"""The user-docs plugin names no other plugin, project or tool, and no other plugin names it.

user-docs is copied into projects that share none of our tooling. It reaches a project's tools only
through the keys in `.claude/user-docs/config.md`. The generic plugins stay free of user-docs, so
a project can install them without it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.plugin_directories import plugin_directory
from tests.portability_helpers import (
    assert_every_exception_still_names_one,
    assert_no_file_names_a_banned_name,
    banned_names,
    text_files,
)

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
USER_DOCS = REPO_ROOT / "claude_plugins/user-docs"

BANNED = {
    "another plugin's path": re.compile(r"claude_plugins/(?!user-docs\b)"),
    "another plugin's name": re.compile(
        r"\b(?:sdd|fls-dev|django-stack|productivity)\b"
    ),
    "another plugin's skill": re.compile(r"\b(?:sdd|ds|fls-dev|productivity):[a-z]"),
    "another plugin's tool": re.compile(r"mcp__plugin_\w+"),
    "another plugin's config": re.compile(
        r"\.claude/(?:sdd|ds|fls-dev|productivity)\b"
    ),
    "spec folder": re.compile(r"spec_dd"),
    "product docs": re.compile(r"docs/product"),
    "seed command": re.compile(r"qa_create_"),
    "project name": re.compile(r"FLS|freedom_ls|Freedom-LS|DemoDev"),
    "manage.py": re.compile(r"manage\.py"),
    "uv": re.compile(r"uv run"),
    "django": re.compile(r"django", re.IGNORECASE),
    "pytest": re.compile(r"pytest"),
    "project role or screen name": re.compile(
        r"roles\.py|site admin|organisation admin|cohort admin|cohort viewer"
        r"|staff viewer|question bank|mark moderator|needs permission"
        r"|educator interface",
        re.IGNORECASE,
    ),
}

# A file that still names something banned, and why. An entry whose file is clean fails the test.
EXCEPTIONS: dict[str, str] = {}

GENERIC_PLUGIN_KEYS = ["sdd directory", "ds directory"]


def test_no_user_docs_file_names_a_banned_name() -> None:
    assert_no_file_names_a_banned_name(USER_DOCS, BANNED, EXCEPTIONS)


def test_every_exception_still_names_a_banned_name() -> None:
    assert_every_exception_still_names_one(USER_DOCS, BANNED, EXCEPTIONS)


@pytest.mark.parametrize("key", GENERIC_PLUGIN_KEYS)
def test_no_generic_plugin_names_user_docs(key: str) -> None:
    plugin = plugin_directory(key)
    naming_it = [
        path.relative_to(plugin).as_posix()
        for path in text_files(plugin)
        if "user-docs" in path.read_text(encoding="utf-8")
    ]

    assert naming_it == []


@pytest.mark.parametrize(
    ("label", "text"),
    [
        ("another plugin's path", "see claude_plugins/sdd/commands/init.md"),
        ("another plugin's name", "as the sdd init does"),
        ("another plugin's skill", "use the ds:testing skill"),
        ("another plugin's tool", "allowed-tools: Read, mcp__plugin_ds_playwright__*"),
        ("another plugin's config", "read .claude/sdd/config.md"),
        ("spec folder", "write it under spec_dd/1. next"),
        ("product docs", "update docs/product first"),
        ("seed command", "run qa_create_course_player_learner"),
        ("project name", "the DemoDev site"),
        ("manage.py", "python manage.py runserver"),
        ("uv", "start it with uv run"),
        ("django", "a Django project"),
        ("pytest", "the pytest summary line"),
        ("project role or screen name", "the Question bank viewer role"),
        ("project role or screen name", "a row shows Needs permission"),
        ("project role or screen name", "open the Educator interface"),
        ("project role or screen name", "read roles.py"),
    ],
)
def test_banned_names_catches_each_label(label: str, text: str) -> None:
    assert label in banned_names(text, BANNED)


@pytest.mark.parametrize(
    "text",
    [
        "claude_plugins/user-docs/commands/init.md",
        "read .claude/user-docs/config.md",
        "spawn the `Data helper` agent",
        "use only tools under the `Playwright MCP` prefix",
        "write <audience folder>/<page-slug>.md for <reader-facing name>",
    ],
)
def test_banned_names_passes_neutral_wording(text: str) -> None:
    assert banned_names(text, BANNED) == []

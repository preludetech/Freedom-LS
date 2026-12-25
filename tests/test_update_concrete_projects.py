"""The settings allow and deny lists cover the commands update_concrete_projects runs."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tests.plugin_directories import FLS_DEV_CONFIG, configured_path
from tests.plugin_markdown import code_fragments

REPO_ROOT = Path(__file__).resolve().parents[1]
FLS_DEV = REPO_ROOT / "claude_plugins/fls-dev"
COMMAND = FLS_DEV / "commands/update_concrete_projects.md"


SETTINGS = REPO_ROOT / ".claude/settings.json"


pytestmark = pytest.mark.dev_tooling


def command_form_sources() -> list[Path]:
    """The docs whose command forms the allow list must cover.

    sdd's `do_qa.md` joins only when the sdd checkout is present, so CI still checks FLS's own docs.
    """
    sources = [
        COMMAND,
        FLS_DEV / "resources/concrete_spec_integration.md",
        FLS_DEV / "resources/init_steps.md",
        FLS_DEV / "commands/concrete/update_fls.md",
    ]
    sdd = configured_path(FLS_DEV_CONFIG, "sdd directory")
    if sdd.is_dir():
        sources.append(sdd / "commands/do_qa.md")
    return sources


PROJECT_FORM_PREFIXES = (
    "git -C ",
    "uv run --directory ",
    "uv sync --directory ",
    "npm --prefix ",
)
# The Permissions section says these keep prompting by design.
PROMPTS_BY_DESIGN = [
    re.compile(r"git -C \S+ reset --hard .*"),
    re.compile(r"git -C \S+ clean -f .*"),
    re.compile(r"git -C \S+ push"),
    re.compile(r"git -C \S+/submodules/Freedom-LS checkout \S+"),
    re.compile(r"uv run --directory \S+ python manage\.py (migrate|makemigrations)"),
    re.compile(r"npm --prefix \S+ install"),
]


def allow_pattern_to_regex(pattern: str) -> re.Pattern[str]:
    """A `*` matches any run of characters, spaces included, as Claude Code's wildcard does.

    A trailing `:*` is Claude Code's prefix form: the command, then optionally its arguments.
    """
    if pattern.endswith(":*"):
        return re.compile(re.escape(pattern.removesuffix(":*")) + r"(?: .*)?")
    trailing = pattern.endswith("*")
    body = pattern.removesuffix("*")
    regex = r".+".join(re.escape(part) for part in body.split("*"))
    return re.compile(regex + (".*" if trailing else ""))


def first_lines_of_command_forms() -> list[str]:
    return [
        fragment.splitlines()[0]
        for path in command_form_sources()
        for fragment in code_fragments(path.read_text())
        if fragment.strip()
    ]


@pytest.mark.parametrize(
    "entry",
    [
        "Bash(git -C * status*)",
        "Bash(git -C * rev-parse *)",
        "Bash(git -C * log*)",
        "Bash(git -C * diff*)",
        "Bash(git -C * fetch origin main)",
        "Bash(git -C * remote get-url *)",
        "Bash(git -C * add *)",
        "Bash(git -C * branch --show-current)",
        "Bash(git -C * rm *)",
        "Bash(git -C * checkout -- *)",
        "Bash(git -C * checkout HEAD -- *)",
        "Bash(uv run --directory * pytest*)",
        "Bash(uv run --directory * python manage.py migrate --check*)",
        "Bash(git -C * submodule update*)",
        "Bash(uv run --directory * python manage.py check*)",
        "Bash(uv run --directory * python manage.py makemigrations --check*)",
        "Bash(uv run --directory * git commit *)",
        "Bash(uv sync *)",
        "Bash(npm --prefix * run tailwind_build*)",
        "Bash(claude_plugins/fls-dev/scripts/concrete_pointer_move.sh:*)",
        "Bash(claude_plugins/fls-dev/scripts/concrete_rollback.sh:*)",
        "Bash(uv run --directory * python manage.py runserver*)",
        "Bash(uv run --directory * python manage.py shell -c "
        '"from django.conf import settings as s; print(list(s.INSTALLED_APPS)); '
        "print([str(d) for t in s.TEMPLATES for d in t.get('DIRS', [])])\")",
    ],
)
def test_every_new_allow_verb_matches_a_spelled_command_form(entry: str) -> None:
    allow = json.loads(SETTINGS.read_text())["permissions"]["allow"]
    pattern = allow_pattern_to_regex(entry.removeprefix("Bash(").removesuffix(")"))

    assert entry in allow
    assert any(pattern.fullmatch(line) for line in first_lines_of_command_forms())


def test_every_spelled_project_command_form_is_allowed_or_prompts_by_design() -> None:
    allow = json.loads(SETTINGS.read_text())["permissions"]["allow"]
    allowed = [
        allow_pattern_to_regex(entry.removeprefix("Bash(").removesuffix(")"))
        for entry in allow
        if entry.startswith("Bash(")
    ]
    # A form with an ellipsis is prose shorthand, not a command the run executes.
    forms = [
        line
        for line in first_lines_of_command_forms()
        if line.startswith(PROJECT_FORM_PREFIXES) and "…" not in line
    ]

    assert [
        line
        for line in forms
        if not any(p.fullmatch(line) for p in allowed + PROMPTS_BY_DESIGN)
    ] == []


@pytest.mark.parametrize(
    "entry",
    [
        "Bash(git -C * commit --no-verify*)",
        "Bash(uv run --directory * git commit --no-verify*)",
        "Bash(git -C * commit * --no-verify*)",
        "Bash(uv run --directory * git commit * --no-verify*)",
    ],
)
def test_deny_list_blocks_no_verify_in_projects(entry: str) -> None:
    deny = json.loads(SETTINGS.read_text())["permissions"]["deny"]

    assert entry in deny

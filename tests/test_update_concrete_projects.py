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


ALLOW_VERBS = [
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
]

NO_VERIFY_DENIES = [
    "Bash(git -C * commit --no-verify*)",
    "Bash(uv run --directory * git commit --no-verify*)",
    "Bash(git -C * commit * --no-verify*)",
    "Bash(uv run --directory * git commit * --no-verify*)",
]


def bash_regex(entry: str) -> re.Pattern[str]:
    return allow_pattern_to_regex(entry.removeprefix("Bash(").removesuffix(")"))


def matches_a_form(entry: str, forms: list[str]) -> bool:
    pattern = bash_regex(entry)
    return any(pattern.fullmatch(form) for form in forms)


def test_allow_list_and_the_spelled_command_forms_cover_each_other() -> None:
    allow = json.loads(SETTINGS.read_text())["permissions"]["allow"]
    forms = first_lines_of_command_forms()
    allowed = [bash_regex(entry) for entry in allow if entry.startswith("Bash(")]
    # A form with an ellipsis is prose shorthand, not a command the run executes.
    project_forms = [
        line
        for line in forms
        if line.startswith(PROJECT_FORM_PREFIXES) and "…" not in line
    ]

    assert [entry for entry in ALLOW_VERBS if entry not in allow] == []
    assert [entry for entry in ALLOW_VERBS if not matches_a_form(entry, forms)] == []
    assert [
        line
        for line in project_forms
        if not any(p.fullmatch(line) for p in allowed + PROMPTS_BY_DESIGN)
    ] == []


def test_deny_list_blocks_no_verify_in_projects() -> None:
    deny = json.loads(SETTINGS.read_text())["permissions"]["deny"]

    assert [entry for entry in NO_VERIFY_DENIES if entry not in deny] == []

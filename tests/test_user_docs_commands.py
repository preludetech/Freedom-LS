"""The user-docs commands and the page standard they share."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGIN = REPO_ROOT / "claude_plugins/user-docs"
DOCUMENT_FLOW = PLUGIN / "commands/document_flow.md"
PAGE_STANDARD = PLUGIN / "resources/page_standard.md"
CONFIG_TEMPLATE = PLUGIN / "templates/config.md"
CHECK_SCRIPT = PLUGIN / "scripts/check_manual.py"

# Every config key document_flow reads by name.
KEYS_READ_BY_DOCUMENT_FLOW = [
    "Manual directory",
    "Audiences",
    "Flow map",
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
    "Commit command",
    "Todo helper",
    "Hotfix command",
    "Idea folder",
    "Idea standard",
    "Upstream name",
    "Upstream path",
    "Bug classification",
    "Page sources guide",
    "Role table audiences",
    "Permission sources guide",
    "Baseline seed",
    "After seed",
    "Persona map",
]


def template_keys() -> set[str]:
    """Each `- Key:` line and each `## Section` heading of the template."""
    text = CONFIG_TEMPLATE.read_text(encoding="utf-8")
    pairs = re.findall(r"^(?:- ([^:\n]+):|## (\w+))", text, re.MULTILINE)
    return {key or section for key, section in pairs}


def command_text() -> str:
    """The command with line wraps collapsed, so a phrase matches across them."""
    return " ".join(DOCUMENT_FLOW.read_text(encoding="utf-8").split())


def frontmatter(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return text.split("---", 2)[1]


def test_document_flow_names_each_browser_rule() -> None:
    text = command_text()
    assert "Playwright MCP" in text
    assert "no other browser" in text
    assert re.search(r"never\s+both", text)
    assert "Bash" in text
    assert re.search(
        r"server start.*solo.*background|solo.*background.*server start",
        text,
        re.S | re.I,
    )
    assert re.search(r"pass(?:es)? paths?, never (?:file )?contents", text, re.I)
    assert re.search(r"never pass `filename`|takes no `filename`", text)


def test_document_flow_reads_only_keys_the_template_defines() -> None:
    text = command_text()
    template = template_keys()
    for key in KEYS_READ_BY_DOCUMENT_FLOW:
        assert key in template, key
        assert key in text, key


def test_document_flow_frontmatter_lists_no_mcp_tool() -> None:
    header = frontmatter(DOCUMENT_FLOW)
    assert "mcp__" not in header
    assert re.search(r"allowed-tools:.*AskUserQuestion", header)


def test_document_flow_points_at_the_shared_resources() -> None:
    text = DOCUMENT_FLOW.read_text(encoding="utf-8")
    assert "resources/page_standard.md" in text
    assert "resources/flow_map.md" in text
    # The page shape and the flow-map shape live in their resources only.
    assert "## Who this is for" not in text
    assert "- Seed:" not in text


def test_document_flow_handles_hook_mode_and_bugs() -> None:
    text = command_text()
    assert "mode: hook" in text
    assert "base-url=" in text
    assert "changed:" in text
    assert "Fix in: upstream" in text
    assert "KEY|SECRET|TOKEN|PASSWORD|DATABASE_URL" in text
    assert "never writes under `Upstream path`" in text
    assert "`Hotfix command`" in text
    assert "A blank `Hotfix command`" in text


def test_page_standard_names_every_front_matter_key_the_check_requires() -> None:
    script = CHECK_SCRIPT.read_text(encoding="utf-8")
    match = re.search(r"FRONT_MATTER_KEYS = \[(.*?)\]", script, re.S)
    assert match
    required = re.findall(r'"(\w+)"', match.group(1))
    assert required
    text = PAGE_STANDARD.read_text(encoding="utf-8")
    for key in [*required, "part", "ends_on"]:
        assert f"`{key}`" in text, key


def test_page_standard_holds_the_shared_rules() -> None:
    text = PAGE_STANDARD.read_text(encoding="utf-8")
    for phrase in [
        "Part N of M",
        "What happens next",
        "Page sources guide",
        "Related pages",
        "Result",
        "Who this is for",
        "Before you start",
        "Vocabulary",
        "<audience folder>",
        "<reader-facing name>",
        "Explaining a choice",
        "kind: concept",
        "# About <subject>",
        "Several tasks on one page",
        "Name the whole area that responds",
        "linked step",
        "## Who can do this",
        "| Role | Can do this |",
        "Repeat or link",
        "orientation sentence",
        "Role table audiences",
        "Permission sources guide",
        "two levels deep",
    ]:
        assert phrase in text, phrase


def test_page_standard_example_puts_a_blank_line_above_the_caption() -> None:
    text = PAGE_STANDARD.read_text(encoding="utf-8")
    assert re.search(r"!\[[^\]]*\]\([^)]*\)\n\s*\n\s+\*As <reader-facing name>:", text)


def test_document_flow_lists_choices_and_writes_concept_pages() -> None:
    text = command_text()
    assert "List every choice the flow makes" in text
    assert "Write each choice section" in text
    assert "`Concepts`" in text
    assert "Outline the whole area that responds" in text
    assert "<Manual directory>/reference/" in text
    assert "reference/index.md" in text


def test_page_standard_puts_concept_pages_in_reference() -> None:
    text = " ".join(PAGE_STANDARD.read_text(encoding="utf-8").split())
    assert "`<Manual directory>/reference/<page-slug>.md`" in text
    assert "`## Reference` section" in text
    assert "`reference/index.md`" in text


UPDATE_USER_MANUAL = PLUGIN / "commands/update_user_manual.md"
README = PLUGIN / "README.md"


def hook_text() -> str:
    """The hook command with line wraps collapsed, so a phrase matches across them."""
    return " ".join(UPDATE_USER_MANUAL.read_text(encoding="utf-8").split())


def test_update_user_manual_has_the_same_tools_as_document_flow() -> None:
    assert frontmatter(UPDATE_USER_MANUAL).split("allowed-tools:")[1].strip() == (
        frontmatter(DOCUMENT_FLOW).split("allowed-tools:")[1].strip()
    )


def test_update_user_manual_names_its_inputs_and_endings() -> None:
    text = hook_text()
    for phrase in ["spec-dir=", "todo-path=", "mode: hook", "no change"]:
        assert phrase in text, phrase
    for ending in ["status: failed", "status: needs-approval", "changed:"]:
        assert ending in text, ending
    assert "/user-docs:init" in text


def test_update_user_manual_selects_by_diff_and_asks_when_unsure() -> None:
    text = hook_text()
    assert "Base branch" in text
    assert "...HEAD --name-only" in text
    assert "source_files" in text
    assert "AskUserQuestion" in text
    assert re.search(r"unanswered.*not re-run", text, re.I)
    assert "kind: concept" in text


def test_update_user_manual_writes_the_three_todo_lines() -> None:
    text = hook_text()
    assert "- [x] Refresh the manual flow <flow id> (affected by <file>)" in text
    assert (
        "- [ ] Decide whether <flow id> needs /user-docs:document_flow "
        "(shares <file>)" in text
    )
    assert "- [ ] Document <flow> with /user-docs:document_flow" in text


def test_update_user_manual_defers_to_document_flow() -> None:
    text = hook_text()
    assert "${CLAUDE_PLUGIN_ROOT}/commands/document_flow.md" in text
    assert "user-manual-bugs-<spec name>-<date>" in text
    assert "Commit command" in text
    assert "Fix in: upstream" not in text


def test_update_user_manual_skips_a_seed_of_none() -> None:
    assert "run its seed command, unless it is `none`" in hook_text()


def test_update_user_manual_adds_todo_lines_through_the_todo_helper() -> None:
    text = hook_text()
    assert "`Todo helper`" in text
    assert "A blank `Todo helper`" in text


def test_document_flow_dates_bug_ideas_and_adds_to_an_existing_one() -> None:
    text = command_text()
    assert "user-manual-bugs-<flow id>-<date>/idea.md" in text
    assert "user-manual-bugs-<flow id>-<date>-upstream/idea.md" in text
    assert "user-manual-bugs-<flow id>-<date>-project/idea.md" in text
    assert "`<date>` is today as `YYYY-MM-DD`" in text
    assert "keep the bugs already in it" in text


def test_document_flow_sets_earlier_and_bug_captures_aside() -> None:
    text = command_text()
    assert "--set-aside" in text
    assert "earlier-<flow id>" in text
    assert "bugs-<flow id>" in text


def test_readme_counts_equal_the_files_on_disk() -> None:
    text = README.read_text(encoding="utf-8")
    for heading, folder in [
        ("Commands", "commands"),
        ("Resources", "resources"),
        ("Scripts", "scripts"),
        ("Templates", "templates"),
    ]:
        count = len([p for p in (PLUGIN / folder).iterdir() if p.is_file()])
        assert f"### {heading} ({count})" in text, heading


RENDER_MANUAL = PLUGIN / "commands/render_manual.md"
FLOW_MAP = PLUGIN / "resources/flow_map.md"


def collapsed(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def test_render_manual_has_the_same_tools_as_document_flow() -> None:
    assert frontmatter(RENDER_MANUAL).split("allowed-tools:")[1].strip() == (
        frontmatter(DOCUMENT_FLOW).split("allowed-tools:")[1].strip()
    )


def test_render_manual_runs_document_flow_in_render_mode_and_resumes() -> None:
    text = collapsed(RENDER_MANUAL)
    assert "${CLAUDE_PLUGIN_ROOT}/commands/document_flow.md" in text
    assert "`render`" in text
    assert "Layering on an upstream flow map" in text
    assert ".claude/user-docs/render-progress.md" in text
    for status in ["pending", "done", "failed: <reason>"]:
        assert status in text, status
    assert "user-manual-bugs-render-<date>" in text
    assert "check_manual.sh" in text
    for ending in ["changed: <paths>", "status: needs-approval"]:
        assert ending in text, ending


def test_flow_map_defines_each_layering_form() -> None:
    text = collapsed(FLOW_MAP)
    assert "## Layering on an upstream flow map" in text
    for form in ["Inherit", "Override", "- Replaces:", "- Omit:", "Project flow"]:
        assert form in text, form
    assert "inherited flow" in text
    assert "`Upstream flow map`" in text
    assert "- Uses:" in text
    assert "needs-approval" in text
    assert "(`Personas`, `Actors`, `Uses`, `Concepts`)" in text


def test_document_flow_treats_an_inherited_flow_as_a_hint() -> None:
    text = command_text()
    assert "### An inherited flow" in text
    assert "customised" in text
    assert "`Upstream manual`" in text
    assert "`upstream_flow`" in text
    assert "Omit:" in text
    assert "Replaces:" in text
    assert "An upstream image is never copied" in text
    assert "except under `render`" in text


def test_update_user_manual_expands_a_moved_upstream_pointer() -> None:
    text = hook_text()
    assert "git -C <Upstream path> diff --name-only <old> <new>" in text
    assert "prefixed with `<Upstream path>/`" in text
    assert "Layering on an upstream flow map" in text


def test_page_standard_keeps_a_project_manual_standalone() -> None:
    text = PAGE_STANDARD.read_text(encoding="utf-8")
    assert "`upstream_flow`" in text
    assert "Link only pages and images inside the manual directory" in text


def test_document_flow_writes_linked_steps_orientation_and_roles_tables() -> None:
    text = command_text()
    for phrase in [
        "linked step",
        "`Uses`",
        "orientation sentence",
        "roles table",
        "`ends_on`",
        "--role-table-audience",
        "repeat-or-link",
        "status: blocked · needs: Permission sources guide",
    ]:
        assert phrase in text, phrase
    assert "## Who can do this" not in text


def test_update_user_manual_selects_shared_pages_and_refreshes_roles_by_text() -> None:
    text = hook_text()
    for phrase in ["shared page", "Permission sources guide", "no browser run"]:
        assert phrase in text, phrase


def test_render_manual_checks_roles_tables_and_follows_the_refresh_rule() -> None:
    text = collapsed(RENDER_MANUAL)
    assert "--role-table-audience" in text
    assert "refresh rule" in text
    assert "Text changes only where the screen did" not in text


FLOW_MAP = PLUGIN / "resources/flow_map.md"
CONFIG_KEYS = PLUGIN / "resources/config_keys.md"
PERSONA_MAP_COMMANDS = ["render_manual", "document_flow", "update_user_manual"]


def _collapsed(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _persona_map_section() -> str:
    text = _collapsed(FLOW_MAP)
    return text.split("## Persona map", 1)[1]


def test_flow_map_holds_the_persona_map_line_shape_and_parse_rule() -> None:
    section = _persona_map_section()
    assert "- <email> | <new email> | <new password> | <new display name>" in section
    assert "pragma: allowlist secret" in section
    assert re.search(r"lines starting `- `.*split on `\|`.*four fields", section)
    assert "status: blocked" in section
    assert "line number" in section
    assert "unused" in section


def test_flow_map_keeps_map_passwords_out_of_every_output() -> None:
    section = _persona_map_section()
    assert re.search(r"password.*appear in no table, file, question or report", section)


@pytest.mark.parametrize("command", PERSONA_MAP_COMMANDS)
def test_commands_apply_the_persona_map_section(command: str) -> None:
    text = _collapsed(PLUGIN / f"commands/{command}.md")
    assert "`Persona map` section" in text
    assert "`Persona map`" in text


def test_document_flow_data_helper_brief_names_mapped_emails() -> None:
    assert "mapped email" in command_text()


@pytest.mark.parametrize("command", ["render_manual", "update_user_manual"])
def test_end_report_gives_persona_map_counts(command: str) -> None:
    text = _collapsed(PLUGIN / f"commands/{command}.md")
    assert "applied and unused counts" in text


def test_config_keys_says_map_passwords_are_for_development_only() -> None:
    text = _collapsed(CONFIG_KEYS)
    assert "- **Persona map**:" in text
    assert "development only" in text


README = PLUGIN / "README.md"
PROJECT_DATA_KEYS = ["Baseline seed", "After seed", "Persona map"]
PROJECT_DATA_COMMANDS = ["render_manual", "document_flow", "update_user_manual"]


@pytest.mark.parametrize("command", PROJECT_DATA_COMMANDS)
def test_commands_name_the_three_project_data_keys(command: str) -> None:
    text = _collapsed(PLUGIN / f"commands/{command}.md")
    for key in PROJECT_DATA_KEYS:
        assert f"`{key}`" in text, key


def _project_data_section() -> str:
    text = command_text()
    return text.split("## Project data", 1)[1].split(" ## Step 1", 1)[0]


def test_document_flow_project_data_section_sits_after_config() -> None:
    text = command_text()
    assert (
        text.index("## Config")
        < text.index("## Project data")
        < text.index("## Step 1")
    )


def test_document_flow_checks_the_placeholders_and_blocks() -> None:
    section = _project_data_section()
    assert "<PERSONA_MAP>" in section
    assert "<FLOW_ID>" in section
    assert "status: blocked" in section
    assert re.search(r"single or double quotes", section)
    assert "path that does not exist" in section


def test_document_flow_runs_the_baseline_and_after_seeds() -> None:
    section = _project_data_section()
    assert "Baseline seed exited" in section
    assert "shell-quotes" in section
    assert "Seed: none" in section
    assert re.search(r"hook mode runs neither", command_text(), re.I)


def test_document_flow_data_helper_step_follows_the_seed_step() -> None:
    text = command_text()
    assert text.index("## Step 2: Start the server") < text.index(
        "Create the data the seed does not"
    )
    assert text.index("Create the data the seed does not") < text.index(
        "## Step 3: Drive the flow"
    )


@pytest.mark.parametrize("command", ["render_manual", "update_user_manual"])
def test_end_report_says_which_project_data_keys_were_set(command: str) -> None:
    text = _collapsed(PLUGIN / f"commands/{command}.md")
    assert "which of the three project data keys were set" in text
    assert "`Project data` section of `document_flow.md`" in text


def test_readme_names_the_project_data_keys_and_their_trust() -> None:
    text = _collapsed(README)
    for key in PROJECT_DATA_KEYS:
        assert f"`{key}`" in text, key
    assert "same trust as a flow's `Seed` line" in text
    assert "are expected, not bugs" in text

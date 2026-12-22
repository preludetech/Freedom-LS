"""The update_concrete_projects command, its config template and the settings it relies on."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tests.plugin_directories import FLS_DEV_CONFIG, configured_path, plugin_directory
from tests.plugin_markdown import code_fragments

REPO_ROOT = Path(__file__).resolve().parents[1]
FLS_DEV = REPO_ROOT / "claude_plugins/fls-dev"
COMMAND = FLS_DEV / "commands/update_concrete_projects.md"


def do_qa() -> Path:
    return plugin_directory("sdd directory") / "commands/do_qa.md"


def roadmap() -> Path:
    return plugin_directory("sdd directory") / "commands/roadmap.md"


CONFIG_TEMPLATE = FLS_DEV / "templates/config.local.md"
SETTINGS = REPO_ROOT / ".claude/settings.json"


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


def test_config_local_template_has_an_empty_concrete_projects_section() -> None:
    lines = CONFIG_TEMPLATE.read_text().splitlines()

    assert "## Concrete Projects" in lines
    assert not [line for line in lines if line.startswith("- /")]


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
    "spelled",
    [
        "--show-toplevel",
        "remote get-url origin",
        "merge-base --is-ancestor",
        "additionalDirectories",
        "migrate --check",
        "--diff-filter=A",
        "--grep='^Update FLS: '",
        "needs: Concrete Projects in .claude/fls-dev/config.local.md",
    ],
)
def test_command_spells_every_preflight_check_and_the_pending_spec_log(
    spelled: str,
) -> None:
    text = COMMAND.read_text()

    assert spelled in text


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


@pytest.mark.parametrize(
    "spelled",
    [
        "-rf",
        "Update FLS:",
        "integrated",
        "blocked-on-fix",
        "blocked-on-spec",
        "skipped",
        "delete_sdd_work_files.sh",
        "update_concrete_workarounds_",
        "update_concrete_specdiff_",
        "declined_pull_ins.md",
        "update_concrete_pullin_",
        "update_concrete_baseline_",
        "update_concrete_answers.md",
        "final-failing-ids",
        "failing:",
        "concrete_pointer_move.sh <p> <target>",
        "concrete_rollback.sh <p> <last-good-sha>",
    ],
)
def test_loop_names_the_gate_flags_and_every_cell_result(spelled: str) -> None:
    text = COMMAND.read_text()

    assert spelled in text


@pytest.mark.parametrize(
    "spelled",
    [
        "land_on_main.sh land",
        "rebase origin/main",
        "git worktree add -b fix-<slug> <wt> origin/main",
        "Setup script",
        "Teardown script",
        "git worktree remove <wt>",
        "git branch -d fix-<slug>",
        "idea_standard.md",
        "blocked-on-spec",
        "parked on",
        "Update FLS: <spec>, <spec>",
        "## Splitting a cell",
    ],
)
def test_failure_handling_names_every_path(spelled: str) -> None:
    text = COMMAND.read_text()

    assert spelled in text


def test_small_fix_never_moves_the_main_worktree_off_main() -> None:
    text = COMMAND.read_text()

    assert "git switch" not in text
    assert "git checkout -b" not in text


def project_root_section() -> str:
    text = do_qa().read_text()
    start = text.index("## Project-root mode")
    ends = [m.start() for m in re.finditer(r"^(## |---)", text[start + 1 :], re.M)]
    return text[start : start + 1 + ends[0]] if ends else text[start:]


@pytest.mark.parametrize(
    "heading",
    ["Inputs from the caller: `project-root:", "## Project-root mode"],
)
def test_do_qa_declares_the_project_root_inputs_and_section(heading: str) -> None:
    assert heading in do_qa().read_text()


def test_project_root_bullets_never_change_directory() -> None:
    fragments = code_fragments(project_root_section())

    assert [f for f in fragments if re.search(r"\bcd\s", f)] == []


def test_dev_server_start_form_carries_the_project_directory() -> None:
    """A project-root QA run must start the other project's server, not this one's."""
    forms = [
        f
        for f in code_fragments((FLS_DEV / "resources/init_steps.md").read_text())
        if "manage.py runserver" in f
    ]

    assert forms
    assert [f for f in forms if "--directory <PROJECT_ROOT>" not in f] == []


@pytest.mark.parametrize(
    "spelled",
    [
        "Skill(sdd:do_qa)",
        "project-root:",
        "diff-range:",
        "update_concrete_settings_",
        "## Not walked",
    ],
)
def test_qa_cell_names_do_qa_project_root_mode(spelled: str) -> None:
    assert spelled in COMMAND.read_text()


def test_gate_starts_in_the_background_before_the_qa_walk() -> None:
    step_4 = section(COMMAND.read_text(), "## Step 4: Integrate")

    assert "`run_in_background`" in step_4
    assert step_4.index("Start the gate") < step_4.index("## QA in the concrete")


def test_command_never_uses_diffsettings() -> None:
    fragments = code_fragments(COMMAND.read_text())

    assert [f for f in fragments if "diffsettings" in f] == []


def section(text: str, heading: str) -> str:
    """From the line that starts with `heading` to the next heading or bold lead-in."""
    found = re.search("^" + re.escape(heading), text, re.M)
    assert found, heading
    start = found.start()
    ends = [m.start() for m in re.finditer(r"^#{2,3} |^\*\*", text[start + 1 :], re.M)]
    return text[start : start + 1 + ends[0]] if ends else text[start:]


def test_roadmap_sync_runs_once_at_the_end_of_the_run() -> None:
    text = COMMAND.read_text()

    assert "Skill(sdd:roadmap)" not in section(text, "**Large fix.**")
    assert "Skill(sdd:roadmap)" not in section(text, "## Pull-in scan")
    assert "Skill(sdd:roadmap)" in section(text, "## End of run")


def test_questions_are_asked_in_step_3_or_for_a_project_fix_decision() -> None:
    text = COMMAND.read_text()
    step_3 = section(text, "## Step 3: Preview and questions")
    project_fix = section(text, "**Project fix.**")

    assert step_3.count("`AskUserQuestion`") > 0
    assert project_fix.count("`AskUserQuestion`") == 1
    assert text.count("`AskUserQuestion`") == (
        step_3.count("`AskUserQuestion`") + project_fix.count("`AskUserQuestion`")
    )


def test_stale_project_code_is_fixed_not_reported() -> None:
    text = COMMAND.read_text()
    classify = section(text, "**Classify.**")

    assert "| project fix |" in BUG_CLASSIFICATION.read_text()
    assert "report it" not in classify
    assert "upgrade_notes.md" in section(text, "**Project fix.**")


@pytest.mark.parametrize("question", ["Confirm the plan", "Push policy"])
def test_always_yes_questions_are_not_asked(question: str) -> None:
    assert question not in COMMAND.read_text()


def test_roadmap_sync_applies_without_asking() -> None:
    end_of_run = section(COMMAND.read_text(), "## End of run")

    assert "`Skill(sdd:roadmap)` with args `apply`" in end_of_run
    assert "With the `apply` argument, continue to S6" in roadmap().read_text()


def test_scans_start_before_the_steps_that_do_not_feed_them() -> None:
    text = COMMAND.read_text()
    order = [
        text.index("Then spawn the pull-in workers"),
        text.index("## Step 1: Project preflight"),
        text.index("Then spawn the workaround workers"),
        text.index("## Step 3: Preview and questions"),
        text.index("## Step 3b: Environment and baseline"),
        text.index("## Step 4: Integrate"),
    ]

    assert order == sorted(order)


def test_pull_in_scan_skips_code_an_fls_idea_already_covers() -> None:
    text = COMMAND.read_text()
    section = text[
        text.index("## Pull-in scan") : text.index("## Step 5: After the last spec")
    ]

    assert "`<fls-next>/`" in section
    assert "`<fls-in-progress>/`" in section
    assert "## Already in FLS" in section
    assert "Step 3 asks nothing about the `## Already in FLS` lines" in section


BUG_CLASSIFICATION = FLS_DEV / "resources/user_manual_bug_classification.md"
BUG_CLASSIFICATION_LINK = "resources/user_manual_bug_classification.md"


def test_command_links_the_bug_classification_file() -> None:
    classify = section(COMMAND.read_text(), "**Classify.**")

    assert BUG_CLASSIFICATION_LINK in classify


def test_classification_file_holds_the_fls_fix_and_project_fix_rows() -> None:
    text = BUG_CLASSIFICATION.read_text()
    rows = [line for line in text.splitlines() if line.startswith("| ")]

    assert "not a bug" in rows[2]
    assert [row.count("FLS fix") for row in rows[3:5]] == [1, 1]
    assert "project fix" in rows[5]
    assert len(rows) == 6
    assert "baseline" not in text.lower()
    assert "environment" not in text.lower()


def test_command_keeps_only_the_baseline_and_environment_rows_in_its_table() -> None:
    classify = section(COMMAND.read_text(), "**Classify.**")
    rows = [line for line in classify.splitlines() if line.startswith("| ")][2:]

    assert len(rows) == 2
    assert "baseline" in rows[0]
    assert "environment" in rows[1]


def test_init_bug_classification_path_exists() -> None:
    init_steps = (FLS_DEV / "resources/init_steps.md").read_text()
    written = "<plugin>/resources/user_manual_bug_classification.md"

    assert written in init_steps
    assert (FLS_DEV / written.replace("<plugin>/", "")).is_file()


def test_readme_resource_count_matches_the_files_on_disk() -> None:
    readme = (FLS_DEV / "README.md").read_text()
    on_disk = len(list((FLS_DEV / "resources").glob("*.md")))

    assert f"### Resources ({on_disk})" in readme
    assert "user_manual_bug_classification" in readme


def pull_in_section() -> str:
    text = COMMAND.read_text()
    return text[
        text.index("\n## Pull-in scan") : text.index("## Step 5: After the last spec")
    ]


def step_5_items() -> str:
    text = COMMAND.read_text()
    return text[
        text.index("## Step 5: After the last spec") : text.index(
            "### The integration report"
        )
    ]


def test_pull_in_read_set_names_the_upstream_idea_glob_and_marker() -> None:
    worker = section(pull_in_section(), "**Worker.**")

    assert "`<p-next>/*/idea.md`" in worker
    assert "`Fix in: upstream`" in worker
    assert "`# title`" in worker


@pytest.mark.parametrize(
    "field",
    [
        "slug (the idea's directory name)",
        "title",
        "the project path of the idea",
        "first paragraph",
    ],
)
def test_idea_card_lists_its_four_fields(field: str) -> None:
    idea_card = section(pull_in_section(), "**Idea card.**")

    assert field in idea_card
    assert "outside the ten-card limit" in idea_card


def test_idea_slug_check_is_spelled() -> None:
    slug_check = section(pull_in_section(), "**Slug check.**")

    assert "`[a-z0-9-]+`" in slug_check
    assert "symlink" in slug_check
    assert "skipped" in slug_check
    assert "recursive delete" in slug_check


def test_idea_cards_are_keyed_by_slug_in_the_declined_list_and_already_in_fls() -> None:
    text = pull_in_section()

    assert "`- idea:<slug> | <title> | <date>`" in text
    assert "directory of the same slug puts the card under `## Already in FLS`" in text


def test_idea_handover_commit_subject_is_spelled() -> None:
    questions = section(pull_in_section(), "**Questions.**")

    assert "idea: <slug> (handed over from <project>)" in questions
    assert "`<fls-next>/<slug>/idea.md`" in questions
    assert "`Fix in:` line" in questions


def test_step_5_deletes_and_stages_the_handed_over_directory() -> None:
    items = step_5_items()

    assert "git -C <p> rm -r" in items
    assert "no force flag" in items
    assert "`git -C <p> add spec_dd/fls_integration`" in items
    assert "already staged the handed-over deletions" in items


def test_report_section_7_lists_each_handover() -> None:
    report = COMMAND.read_text().split("### The integration report")[1]
    section_7 = report[report.index("\n7. ") : report.index("\n8. ")]

    assert "handover" in section_7
    assert "slug" in section_7

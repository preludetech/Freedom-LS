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
        and line.rstrip(" \\").endswith('$CONTROL_PLANE_PLUGINS/user-docs"')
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
def test_settings_allow_each_script_by_absolute_path(script: Path) -> None:
    allow = _allow()

    assert f"Bash({script}:*)" in allow
    assert f"Bash(bash {script}:*)" in allow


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


INIT = ROOT / "claude_plugins/fls-dev/resources/init_steps.md"
SDD_CONFIG = ROOT / ".claude/sdd/config.md"
FLOW_MAP = ROOT / ".claude/user-docs/flows.md"
PERSONA_MAP = ROOT / ".claude/user-docs/personas.md"
SEED_COMMANDS = ROOT / "freedom_ls/qa_helpers/management/commands"
SHARED_ACCOUNT_EMAIL = "demodev@email.com"
FLOW_CREATED_EMAILS = [
    "sam.taylor@yourbrand.test",
    "rory.flynn@yourbrand.test",
    "ines.duarte@yourbrand.test",
    "chloe.martin@yourbrand.test",
    "kofi.mensah@yourbrand.test",
    "maria.santos@yourbrand.test",
    "rachel.ndlovu@yourbrand.test",
    "david.botha@yourbrand.test",
    "aisha.khan@yourbrand.test",
    "mina.park@yourbrand.test",
]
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
EXPECTED_FLOWS = {
    "create-an-account": ["learner/create-an-account.md"],
    "reset-a-password": ["learner/reset-a-password.md"],
    "navigate-to-educator-interface": [
        "educator/navigate-to-the-educator-interface.md",
    ],
    "open-the-admin-panel": ["admin/open-the-admin-panel.md"],
    "open-a-course": ["learner/open-a-course.md"],
    "open-a-cohort-report": ["educator/open-a-cohort-report.md"],
    "continue-a-course": ["learner/continue-a-course.md"],
    "read-a-course-details-page": ["learner/read-a-course-details-page.md"],
    "view-course-content": ["educator/view-course-content.md"],
    "comment-on-course-content": ["educator/comment-on-course-content.md"],
    "triage-content-comments": ["educator/triage-content-comments.md"],
    "add-media-to-a-topic": ["author/add-media-to-a-topic.md"],
    "minimum-learning-time": [
        "author/set-a-minimum-learning-time.md",
        "learner/meet-a-minimum-learning-time.md",
        "educator/see-a-learners-learning-time.md",
    ],
    "save-a-content-repo": ["admin/save-a-content-repo.md"],
    "retire-content": [
        "author/retire-course-content.md",
        "educator/spot-retired-content.md",
    ],
    "follow-a-learners-progress": ["educator/follow-a-learners-progress.md"],
    "read-a-learners-form-answers": ["educator/read-a-learners-form-answers.md"],
    "message-a-learner": [
        "educator/message-a-learner.md",
        "learner/reply-to-a-message.md",
    ],
    "configure-messaging": [
        "admin/choose-who-learners-can-message.md",
        "learner/start-a-conversation.md",
    ],
    "read-a-learners-conversations": ["educator/read-a-learners-conversations.md"],
    "educator-messaging-settings": ["educator/set-who-learners-can-message.md"],
    "organisation-settings": ["educator/change-your-organisations-logos-and-bio.md"],
    "turn-registration-rules-on-or-off": [
        "educator/turn-registration-rules-on-or-off.md",
    ],
    "take-a-quiz": ["learner/take-a-quiz.md"],
    "resume-a-form": ["learner/resume-a-form.md"],
    "shuffle-a-quiz": ["author/shuffle-a-quiz.md", "none"],
    "draw-quiz-questions": [
        "author/draw-quiz-questions-from-a-pool.md",
        "none",
    ],
    "quiz-declaration": [
        "author/require-a-quiz-declaration.md",
        "none",
    ],
    "quiz-time-limit": [
        "author/set-a-quiz-time-limit.md",
        "none",
    ],
    "quiz-pass-mark": ["author/set-a-quiz-pass-mark.md"],
    "quiz-attempt-limits": [
        "author/limit-quiz-attempts.md",
        "learner/retake-a-quiz.md",
    ],
    "quiz-show-incorrect": ["author/show-incorrect-answers-after-a-quiz.md"],
    "open-a-quiz-attempt": ["educator/open-a-quiz-attempt.md"],
    "review-a-quiz-attempt": ["educator/review-a-quiz-attempt.md"],
    "moderate-a-quiz-mark": ["educator/moderate-a-quiz-mark.md"],
    "give-extra-attempts": ["educator/give-extra-quiz-attempts.md"],
    "question-bank-access": [
        "educator/give-access-to-quiz-questions.md",
        "educator/view-quiz-questions.md",
    ],
    "inactivity-auto-exit": [
        "author/set-an-inactivity-rule.md",
        "learner/stay-active-on-a-timed-page.md",
        "educator/review-automatic-exits.md",
    ],
    "quiz-disturbance": [
        "author/set-quiz-disturbance.md",
        "none",
        "educator/review-a-disturbed-quiz-attempt.md",
    ],
    "give-a-staff-role": ["educator/give-a-staff-role.md"],
    "give-the-content-maintainer-role": ["admin/give-the-content-maintainer-role.md"],
    "force-delete-a-user": ["admin/force-delete-a-user.md"],
    "deactivate-a-learner": ["educator/deactivate-a-learner.md"],
    "restart-a-learners-course": [
        "educator/restart-a-learners-course.md",
        "educator/read-an-earlier-course-run.md",
    ],
    "read-the-audit-log": ["educator/read-the-audit-log.md"],
    "read-a-learners-history": ["educator/read-a-learners-history.md"],
    "set-a-deadline-policy": ["admin/set-a-deadline-policy.md"],
    "change-a-learners-deadlines": ["educator/change-a-learners-deadlines.md"],
    "pause-a-learners-course": ["educator/pause-a-learners-course.md"],
    "set-deadlines-for-a-cohort": ["educator/set-deadlines-for-a-cohort.md"],
    "fix-a-learners-email": ["educator/fix-a-learners-email.md"],
    "change-a-learners-or-cohorts-name": [
        "educator/change-a-learners-or-cohorts-name.md",
    ],
}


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


def test_audiences_list_the_four_fls_audiences() -> None:
    lines = [
        line
        for line in CONFIG.read_text().splitlines()
        if re.match(r"^- (learner|educator|author|admin) \| ", line)
    ]

    assert [line.split(" | ")[:2] for line in lines] == [
        ["- learner", "Learner"],
        ["- educator", "Educator"],
        ["- author", "Course author"],
        ["- admin", "Administrator"],
    ]


@pytest.mark.parametrize(
    "audience",
    [
        "learner \\| Learner",
        "educator \\| Educator",
        "author \\| Course author",
        "admin \\| Administrator",
    ],
)
def test_fls_init_fills_each_audience(audience: str) -> None:
    assert f"`{audience} " in INIT.read_text()


def test_todo_helper_is_the_sdd_update_todo_file() -> None:
    assert (
        "- Todo helper: /home/sheena/workspace/control_plane_plugins/plugins/sdd/commands/protected/update_todo.md"
        in CONFIG.read_text().splitlines()
    )
    assert (
        "| `Todo helper` | `<plugins>/sdd/commands/protected/update_todo.md` |"
        in INIT.read_text()
    )


def test_sdd_config_lists_the_user_manual_documentation_hook() -> None:
    assert "- User manual: user-docs:update_user_manual" in (
        SDD_CONFIG.read_text().splitlines()
    )


def test_init_command_names_every_template_key() -> None:
    init = INIT.read_text()

    missing = [key for key in _template_keys() if f"`{key}`" not in init]
    assert missing == []


def test_settings_allow_the_browser_mcp_prefix() -> None:
    assert "mcp__plugin_ds_playwright__*" in _allow()


def test_page_sources_guide_is_listed_in_the_readme() -> None:
    readme = (ROOT / "claude_plugins/fls-dev/README.md").read_text()

    assert "user_manual_page_sources" in readme


def _flow_map() -> dict[str, list[str]]:
    flows: dict[str, list[str]] = {}
    current: str | None = None
    for line in FLOW_MAP.read_text().splitlines():
        heading = re.match(r"^## (\S+)\s*$", line)
        if heading:
            current = heading.group(1)
            flows[current] = []
        elif current and re.match(r"^\s+\d+\. .+->\s*(\S+)\s*$", line):
            flows[current].append(line.rsplit("->", 1)[1].strip())
    return flows


def test_flow_map_holds_the_fls_flows_once_it_has_any() -> None:
    flows = _flow_map()
    if not flows:
        pytest.skip("the flow map has no flow section yet")

    assert flows == EXPECTED_FLOWS
    assert list(flows) == list(EXPECTED_FLOWS)


def test_question_access_seeds_pass_the_your_brand_organisation() -> None:
    seeding_flows = [
        flow
        for flow in _flow_map()
        if "qa_create_question_access_scenario" in _flow_field_value(flow, "Seed")
    ]

    assert seeding_flows == [
        "open-a-cohort-report",
        "view-course-content",
        "comment-on-course-content",
        "question-bank-access",
        "give-a-staff-role",
    ]
    for flow in seeding_flows:
        assert "qa_create_question_access_scenario --organisation-slug your-brand" in (
            _flow_field_value(flow, "Seed")
        )


def _flow_section_lines(flow: str) -> list[str]:
    """Return the lines of one flow's section in the flow map, without its heading."""
    lines: list[str] = []
    in_flow = False
    for line in FLOW_MAP.read_text().splitlines():
        heading = re.match(r"^## (\S+)\s*$", line)
        if heading:
            in_flow = heading.group(1) == flow
        elif in_flow:
            lines.append(line)
    return lines


def _flow_field_lines(flow: str, field: str) -> list[str]:
    """Return the indented list lines under `- <field>:` in one flow section."""
    lines: list[str] = []
    in_field = False
    for line in _flow_section_lines(flow):
        if re.match(r"^- ", line):
            in_field = line.startswith(f"- {field}:")
        elif in_field and line.startswith("  - "):
            lines.append(line.removeprefix("  - ").strip())
    return lines


def _flow_uses() -> dict[str, list[tuple[str, str]]]:
    """Map each flow to the (persona, used flow) pairs on its `Uses` lines."""
    uses: dict[str, list[tuple[str, str]]] = {}
    for flow in _flow_map():
        pairs = [
            (persona.strip(), used.strip())
            for persona, used in (
                line.split("|", 1) for line in _flow_field_lines(flow, "Uses")
            )
        ]
        if pairs:
            uses[flow] = pairs
    return uses


def _flow_actor_personas(flow: str) -> set[str]:
    return {
        line.split("->")[0].split(".", 1)[1].strip()
        for line in _flow_field_lines_numbered(flow)
    }


def _flow_field_lines_numbered(flow: str) -> list[str]:
    return [
        line.strip()
        for line in _flow_section_lines(flow)
        if re.match(r"^\s+\d+\. .+->", line)
    ]


def test_signing_in_and_getting_around_are_the_first_two_topics() -> None:
    topics = list(dict.fromkeys(_flow_field_value(f, "Topic") for f in _flow_map()))

    assert topics[:2] == ["Signing in", "Getting around"]


def _flow_field_value(flow: str, field: str) -> str:
    for line in _flow_section_lines(flow):
        if line.startswith(f"- {field}:"):
            return line.split(":", 1)[1].strip()
    raise AssertionError(f"{flow} has no {field} line")


def test_every_used_flow_exists_and_comes_earlier_in_the_file() -> None:
    order = list(_flow_map())

    for flow, pairs in _flow_uses().items():
        for _, used in pairs:
            assert used in order
            assert order.index(used) < order.index(flow)


def test_every_uses_persona_is_an_actor_of_its_flow() -> None:
    for flow, pairs in _flow_uses().items():
        actors = _flow_actor_personas(flow)
        assert {persona for persona, _ in pairs} <= actors


def test_shared_flows_are_each_used_and_the_staff_role_flow_is_not() -> None:
    used = {used for pairs in _flow_uses().values() for _, used in pairs}

    assert used >= {
        "navigate-to-educator-interface",
        "open-the-admin-panel",
        "open-a-course",
        "view-course-content",
        "open-a-cohort-report",
        "open-a-quiz-attempt",
    }
    assert "give-a-staff-role" not in used


MANUAL = ROOT / "docs/user_manual"
PERMISSION_GUIDE = (
    ROOT / "claude_plugins/fls-dev/resources/user_manual_permission_sources.md"
)
PERMISSION_ROWS = (
    "Site admin",
    "Organisation admin",
    "Cohort admin",
    "Cohort viewer",
    "Organisation staff viewer",
    "Organisation staff and roles viewer",
    "Question bank viewer",
    "Mark moderator",
)
PERMISSION_SOURCE_FILES = (
    "freedom_ls/role_based_permissions/roles.py",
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

    assert folders == ["educator"]
    for folder in folders:
        assert (MANUAL / folder).is_dir()
        assert folder in audiences


def test_init_table_fills_both_role_keys() -> None:
    init = INIT.read_text()

    assert "| `Role table audiences` | `educator` |" in init
    assert (
        "| `Permission sources guide` | `<plugin>/resources/user_manual_permission_sources.md` |"
        in init
    )


def test_permission_guide_names_the_eight_role_rows_in_order() -> None:
    text = " ".join(PERMISSION_GUIDE.read_text().split())
    section = text.split("**Rows, in order.**", 1)[1].split("**Pages.**", 1)[0]

    positions = [section.index(f"**{row}**") for row in PERMISSION_ROWS]
    assert positions == sorted(positions)


@pytest.mark.parametrize("path", PERMISSION_SOURCE_FILES)
def test_permission_guide_names_each_permission_source_file(path: str) -> None:
    assert f"`{path}`" in PERMISSION_GUIDE.read_text()


@pytest.mark.parametrize(
    "manual_page",
    ["reference/about-educator-roles.md", "educator/give-a-staff-role.md"],
)
def test_permission_guide_names_the_role_pages(manual_page: str) -> None:
    assert f"`{manual_page}`" in PERMISSION_GUIDE.read_text()


def test_every_source_path_the_permission_guide_names_exists() -> None:
    paths = set(re.findall(r"`(freedom_ls/[\w/]+\.py)`", PERMISSION_GUIDE.read_text()))

    assert paths >= set(PERMISSION_SOURCE_FILES)
    assert [path for path in paths if not (ROOT / path).is_file()] == []


def _persona_map_source_emails() -> list[str]:
    return [
        line[2:].split("|")[0].strip()
        for line in PERSONA_MAP.read_text().splitlines()
        if line.startswith("- ")
    ]


@pytest.mark.parametrize("email", _persona_map_source_emails())
def test_each_persona_map_line_names_an_email_something_still_creates(
    email: str,
) -> None:
    seed_text = "\n".join(
        path.read_text() for path in sorted(SEED_COMMANDS.glob("*.py"))
    )

    assert (
        email == SHARED_ACCOUNT_EMAIL
        or email in FLOW_CREATED_EMAILS
        or email in seed_text
    )


TEST_DATA_IN_FLOW_MAP = re.compile(r"QA|qa\.test|qa_|qa-|example\.com|DemoDev")


def _flow_identities() -> list[str]:
    """Every persona email and display name, and every email a seed passes, in the flow map."""
    identities: list[str] = []
    for flow in _flow_map():
        for line in _flow_field_lines(flow, "Personas"):
            fields = [field.strip() for field in line.split("  #")[0].split("|")]
            identities += [fields[2], fields[4]]
        identities += re.findall(
            r"--email(?:-a)?\s+(\S+)", _flow_field_value(flow, "Seed")
        )
    return [
        identity
        for identity in identities
        if identity not in (SHARED_ACCOUNT_EMAIL, "none")
    ]


def test_flow_map_personas_and_seed_emails_read_as_real_people() -> None:
    assert [
        identity
        for identity in _flow_identities()
        if TEST_DATA_IN_FLOW_MAP.search(identity)
    ] == []

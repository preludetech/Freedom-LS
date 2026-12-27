"""Every QA seed, run twice over the shipped demo content and then the persona map,
leaves people, cohorts and organisations that read as real ones.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.test import override_settings

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.tests.demo_content_fixtures import (  # noqa: F401
    _isolate_media_root,
    demo_media_root,
    demo_site,
    loaded_demo_content,
    site,
)
from freedom_ls.learner_management.models import Cohort
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)

pytestmark = [pytest.mark.dev_tooling, pytest.mark.fls_internal]

PERSONA_MAP = settings.BASE_DIR / ".claude/user-docs/personas.md"
SHARED_ACCOUNT_EMAIL = "demodev@email.com"

PREREQUISITES: list[str] = ["qa_create_form_question_types"]

SEEDS: list[tuple[str, tuple[str, ...]]] = [
    ("qa_create_multiselect_quiz_scoring", ()),
    ("qa_create_disturbance_quizzes", ()),
    ("qa_create_attempt_review_scenario", ()),
    ("qa_create_mark_moderation_scenario", ()),
    ("qa_create_extra_attempts_scenario", ()),
    ("qa_create_direct_messaging_scenario", ()),
    ("qa_create_learner_administration_scenario", ()),
    ("qa_create_course_restart_scenario", ()),
    ("qa_create_deadlines_seed", ()),
    ("qa_create_retire_walkthrough_scenario", ()),
    ("qa_create_audit_log_history", ()),
    ("qa_create_force_delete_users", ()),
    ("qa_create_course_content_preview", ()),
    ("qa_create_question_access_scenario", ()),
    ("qa_create_quiz_declaration_scenario", ()),
    (
        "qa_create_fresh_course_learners",
        (
            "--email",
            "rachel.ndlovu@yourbrand.test",
            "--course-slug",
            "functionality-demo-shuffled-quiz",
        ),
    ),
]


def _seeds_made_by(
    seed_site: Site,
) -> tuple[list[User], list[Cohort], list[Organisation]]:
    users = list(
        User._base_manager.exclude(email=SHARED_ACCOUNT_EMAIL).order_by("email")
    )
    cohorts = list(Cohort._base_manager.filter(organisation__site=seed_site))
    organisations = list(Organisation._base_manager.filter(site=seed_site))
    return users, cohorts, organisations


# Several of the seeds read progress records that on-commit receivers create
# mid-run, so the test database must really commit.
@pytest.mark.django_db(transaction=True)
def test_seeds_and_persona_map_leave_no_test_data_and_no_shared_email(
    site: Site,  # noqa: F811
    loaded_demo_content: Site,  # noqa: F811
    mock_site_context: object,
) -> None:
    UserFactory(email=SHARED_ACCOUNT_EMAIL)

    with override_settings(FORCE_SITE_NAME=site.name):
        for prerequisite in PREREQUISITES:
            call_command(prerequisite)
        for _ in range(2):
            for command, arguments in SEEDS:
                call_command(command, *arguments)
        call_command("qa_apply_persona_map", str(Path(PERSONA_MAP)))

    users, cohorts, organisations = _seeds_made_by(site)
    assert users
    assert identities_that_read_as_test_data(users, cohorts, organisations) == []
    duplicated = [
        email
        for email, count in Counter(
            (user.site_id, user.email.lower()) for user in users
        ).items()
        if count > 1
    ]
    assert duplicated == []

"""The form answers seed gives one learner one completed report with a file and a skipped
question, and a re-run adds no row."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.models import (
    Form,
    FormProgress,
    FormQuestion,
    QuestionAnswer,
    QuestionAnswerFile,
)
from freedom_ls.qa_helpers.management.commands.qa_create_form_answers_scenario import (
    LEARNER_EMAIL,
    PHOTO_NAME,
    SKIPPED_QUESTION,
)
from freedom_ls.qa_helpers.tests.seed_identity import identities_that_read_as_test_data

pytestmark = [pytest.mark.dev_tooling, pytest.mark.django_db(transaction=True)]


@pytest.fixture
def qa_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


def _row_counts() -> dict[str, int]:
    return {
        model.__name__: model._base_manager.count()
        for model in (
            User,
            Course,
            Form,
            FormProgress,
            QuestionAnswer,
            QuestionAnswerFile,
            AuditLogEntry,
        )
    }


def test_learner_has_one_completed_report_with_a_file_and_a_skipped_question(
    qa_site: Site,
) -> None:
    call_command("qa_create_form_answers_scenario")

    sitting = FormProgress._base_manager.get(user__email=LEARNER_EMAIL)
    assert sitting.completed_time is not None
    answered = {a.question.question for a in sitting.answers.select_related("question")}
    assert SKIPPED_QUESTION not in answered
    assert len(answered) == 4
    assert QuestionAnswerFile._base_manager.get().original_filename == PHOTO_NAME


def test_second_run_adds_no_rows(qa_site: Site) -> None:
    call_command("qa_create_form_answers_scenario")
    before = _row_counts()

    call_command("qa_create_form_answers_scenario")

    assert _row_counts() == before


def test_the_seed_reads_as_real_data(qa_site: Site) -> None:
    call_command("qa_create_form_answers_scenario")

    assert (
        identities_that_read_as_test_data(
            User._base_manager.filter(email=LEARNER_EMAIL),
            courses=Course._base_manager.filter(slug="incident-reporting"),
            topics=Topic._base_manager.filter(slug__startswith="incident-reporting"),
            forms=Form._base_manager.filter(slug__startswith="incident-reporting"),
            form_questions=FormQuestion._base_manager.filter(
                form_page__form__slug__startswith="incident-reporting"
            ),
        )
        == []
    )

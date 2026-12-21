"""The form answer file download: educator_interface/panels/learner/form_answer_download.py."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

import pytest
from pytest_mock import MockerFixture

from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import subject_key
from freedom_ls.educator_interface.tests.helpers import organisation_admin_viewer
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionAnswerFileFactory,
)
from freedom_ls.form_engine.models import (
    FormProgress,
    FormStrategy,
    QuestionAnswerFile,
)
from freedom_ls.learner_management.factories import CohortFactory, LearnerFactory
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_object_role

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]


def _sitting_with_file(
    organisation: Organisation,
    strategy: str = FormStrategy.UNSCORED,
    title: str = "Intake form",
) -> tuple[FormProgress, QuestionAnswerFile]:
    attempt = CourseFormAttemptFactory(
        form=FormFactory(title=title, strategy=strategy),
        course_progress=CourseProgressFactory(
            learner=LearnerFactory(organisation=organisation)
        ),
        form_progress__completed_time=timezone.now(),
    )
    sitting = cast(FormProgress, attempt.form_progress)
    question = FormQuestionFactory(
        form_page=FormPageFactory(form=sitting.form),
        type="file_upload",
        question="Licence",
    )
    answer = QuestionAnswerFactory(form_progress=sitting, question=question)
    stored = cast(
        QuestionAnswerFile,
        QuestionAnswerFileFactory(answer=answer, original_filename="licence.pdf"),
    )
    return sitting, stored


def _url(organisation: Organisation, sitting: FormProgress, stored: object) -> str:
    return reverse(
        "educator_interface:form_answer_file_download",
        kwargs={
            "organisation_slug": organisation.slug,
            "sitting_pk": sitting.pk,
            "file_pk": getattr(stored, "pk", stored),
        },
    )


def _question_viewer(organisation: Organisation) -> User:
    viewer = organisation_admin_viewer(organisation)
    assign_object_role(viewer, organisation, "question_bank_viewer")
    return viewer


def _views() -> list[AuditLogEntry]:
    return list(AuditLogEntry.unscoped.filter(action="question.viewed"))


def test_the_file_streams_as_an_attachment_and_the_download_is_recorded(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, stored = _sitting_with_file(organisation)

    response = logged_in_client(_question_viewer(organisation)).get(
        _url(organisation, sitting, stored)
    )

    assert response.status_code == 200
    assert response["Cache-Control"] == "private, no-store, must-revalidate"
    assert response["Content-Disposition"].startswith("attachment")
    assert 'filename="licence.jpg"' in response["Content-Disposition"]
    assert b"".join(response.streaming_content) == b"stored bytes"
    (entry,) = _views()
    assert entry.target == sitting
    assert entry.organisation == organisation
    assert subject_key(sitting.course_attempt.course_progress.learner) in entry.subjects
    assert entry.details == {
        "surface": "form_answers",
        "forms": [{"id": str(sitting.form.pk), "title": "Intake form"}],
        "file": {"id": str(stored.pk), "name": "licence.pdf"},
    }


def test_a_learner_outside_the_educators_cohorts_is_a_404_and_logs_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, stored = _sitting_with_file(organisation)
    educator = cast(User, UserFactory(staff=True))
    assign_object_role(
        educator, CohortFactory(organisation=organisation), "cohort_admin"
    )
    assign_object_role(educator, organisation, "question_bank_viewer")

    response = logged_in_client(educator).get(_url(organisation, sitting, stored))

    assert response.status_code == 404
    assert _views() == []


def test_another_organisations_educator_gets_a_404_and_logs_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, stored = _sitting_with_file(organisation)
    other = OrganisationFactory()

    response = logged_in_client(_question_viewer(other)).get(
        _url(other, sitting, stored)
    )

    assert response.status_code == 404
    assert _views() == []


def test_a_viewer_without_view_learner_gets_a_404_and_logs_nothing(
    logged_in_client: Callable[[User], Client],
    mocker: MockerFixture,
) -> None:
    organisation = OrganisationFactory()
    sitting, stored = _sitting_with_file(organisation)
    mocker.patch(
        "freedom_ls.educator_interface.panels.learner.form_answer_download.can",
        return_value=False,
    )

    response = logged_in_client(_question_viewer(organisation)).get(
        _url(organisation, sitting, stored)
    )

    assert response.status_code == 404
    assert _views() == []


def test_a_viewer_without_question_permission_gets_a_404_and_logs_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, stored = _sitting_with_file(organisation)

    response = logged_in_client(organisation_admin_viewer(organisation)).get(
        _url(organisation, sitting, stored)
    )

    assert response.status_code == 404
    assert _views() == []


def test_a_quiz_sittings_file_is_a_404_and_logs_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, stored = _sitting_with_file(organisation, FormStrategy.QUIZ)

    response = logged_in_client(_question_viewer(organisation)).get(
        _url(organisation, sitting, stored)
    )

    assert response.status_code == 404
    assert _views() == []


def test_a_file_of_another_sitting_is_a_404_and_logs_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _ = _sitting_with_file(organisation)
    _, other_file = _sitting_with_file(organisation, title="Other form")

    response = logged_in_client(_question_viewer(organisation)).get(
        _url(organisation, sitting, other_file)
    )

    assert response.status_code == 404
    assert _views() == []


def test_a_file_missing_from_storage_is_a_404_and_logs_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, stored = _sitting_with_file(organisation)
    stored.file.storage.delete(stored.file.name)

    response = logged_in_client(_question_viewer(organisation)).get(
        _url(organisation, sitting, stored)
    )

    assert response.status_code == 404
    assert _views() == []

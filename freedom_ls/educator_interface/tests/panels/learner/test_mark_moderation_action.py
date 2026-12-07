"""The moderate-mark action: educator_interface/panels/learner/mark_moderation_action.py."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import TYPE_CHECKING, cast

import lxml.html
import pytest

from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.educator_interface.events import MARK_MODERATED
from freedom_ls.educator_interface.panels.learner import mark_moderation_action
from freedom_ls.educator_interface.panels.learner.quiz_attempt import (
    moderate_mark_action_url,
)
from freedom_ls.educator_interface.tests.helpers import _grant, _interface_url
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    FormProgress,
    FormQuestion,
    FormStrategy,
    MarkModeration,
)
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
)
from freedom_ls.learner_progress.mark_moderation import moderate_mark
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_object_role

if TYPE_CHECKING:
    from django.test.client import _MonkeyPatchedWSGIResponse

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]


def _staff_with(*roles: str, organisation: Organisation) -> User:
    viewer = cast(User, UserFactory(staff=True))
    for role in roles:
        _grant(viewer, role, organisation)
    return viewer


def _sitting_of(
    organisation: Organisation,
    *,
    learner_user: User | None = None,
    pass_percentage: int = 50,
    has_correct_option: bool = True,
) -> tuple[FormProgress, FormQuestion]:
    """A completed one-question quiz the learner answered wrongly, stored 0 of 1.

    With `has_correct_option` False no option is correct, so the system does
    not mark the question."""
    form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=pass_percentage)
    page = FormPageFactory(form=form, order=1)
    question = cast(
        FormQuestion,
        FormQuestionFactory(
            form_page=page, question="Which?", order=1, type="multiple_choice"
        ),
    )
    QuestionOptionFactory(
        question=question, text="A", correct=has_correct_option, order=0
    )
    wrong = QuestionOptionFactory(question=question, text="B", correct=False, order=1)
    learner = (
        LearnerFactory(organisation=organisation, user=learner_user)
        if learner_user
        else LearnerFactory(organisation=organisation)
    )
    attempt = CourseFormAttemptFactory(
        form=form,
        course_progress=CourseProgressFactory(learner=learner),
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 0, "max_score": 1},
    )
    sitting = cast(FormProgress, attempt.form_progress)
    answer = QuestionAnswerFactory(form_progress=sitting, question=question)
    answer.selected_options.add(wrong)
    return sitting, question


def _url(organisation: Organisation, sitting: FormProgress) -> str:
    return moderate_mark_action_url(organisation, sitting)


def _open(
    client: Client,
    organisation: Organisation,
    sitting: FormProgress,
    question: FormQuestion,
) -> _MonkeyPatchedWSGIResponse:
    return client.get(
        _url(organisation, sitting),
        {"question": str(question.id)},
        HTTP_HX_REQUEST="true",
    )


def _dialog(
    client: Client,
    organisation: Organisation,
    sitting: FormProgress,
    question: FormQuestion,
) -> lxml.html.HtmlElement:
    response = _open(client, organisation, sitting, question)
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


def _rows(dialog: lxml.html.HtmlElement) -> dict[str, str]:
    return {
        " ".join(dt.text_content().split()): " ".join(
            dt.getnext().text_content().split()
        )
        for dt in dialog.cssselect("dt")
    }


def _post(
    client: Client,
    organisation: Organisation,
    sitting: FormProgress,
    question: FormQuestion,
    **fields: str,
) -> _MonkeyPatchedWSGIResponse:
    return client.post(
        _url(organisation, sitting),
        {"question": str(question.id), "expected_current": "", **fields},
        HTTP_HX_REQUEST="true",
    )


def _moderator(organisation: Organisation) -> User:
    """A mark moderator who can enter the organisation's interface. The role
    grants no organisation-level view, so the entry comes from the staff
    viewer role, which adds nothing to what a mark moderator may do on a
    sitting."""
    return _staff_with(
        "mark_moderator", "organisation_staff_viewer", organisation=organisation
    )


def test_the_action_url_is_the_paper_panels_moderate_mark_path() -> None:
    organisation = OrganisationFactory()
    sitting, _ = _sitting_of(organisation)

    assert _url(organisation, sitting) == _interface_url(
        organisation.slug,
        f"quiz-attempts/{sitting.pk}/__panels/paper/__actions/moderate-mark",
    )


def test_a_mark_moderator_without_any_other_moderating_role_opens_the_dialog_and_moderates(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    client = logged_in_client(_moderator(organisation))

    dialog = _dialog(client, organisation, sitting, question)
    response = _post(client, organisation, sitting, question, reason="Right answer")

    assert "Award the mark for question 1?" in dialog.text_content()
    assert response.status_code == 204
    assert MarkModeration.objects.filter(form_progress=sitting).count() == 1


def test_a_successful_moderation_navigates_back_to_the_review() -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    client = Client()
    client.force_login(_moderator(organisation))
    review = _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}")

    response = client.post(
        _url(organisation, sitting),
        {"question": str(question.id), "expected_current": "", "reason": "Why"},
        HTTP_HX_REQUEST="true",
        HTTP_HX_CURRENT_URL=f"http://testserver{review}",
    )

    assert response["HX-Location"] == (
        '{"path": "' + review + '", "target": "#main-content", "swap": "outerHTML"}'
    )


def test_a_successful_moderation_tells_an_open_quick_view_of_the_sitting_to_refresh() -> (
    None
):
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    client = Client()
    client.force_login(_moderator(organisation))

    response = _post(client, organisation, sitting, question, reason="Why")

    assert json.loads(response["HX-Trigger"])[MARK_MODERATED] == {
        "ids": [str(sitting.pk)]
    }


def test_the_dialog_rows_show_both_scores_and_statuses_and_the_notify_line(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    learner = sitting.course_attempt.course_progress.learner
    client = logged_in_client(_moderator(organisation))

    dialog = _dialog(client, organisation, sitting, question)

    assert _rows(dialog) == {
        "Learner": learner.user.display_name,
        "Current mark": "Marked incorrect",
        "Current quiz score": "0/1",
        "Next quiz score": "1/1",
        "Current quiz status": "Failed",
        "Next quiz status": "Passed",
    }
    assert f"{learner.user.display_name} will be notified." in dialog.text_content()
    assert [
        button.text_content().split()[0]
        for button in dialog.cssselect("button[type=submit]")
    ] == ["Award"]
    assert "Award mark" in " ".join(dialog.text_content().split())


def test_the_dialog_has_no_notify_line_when_the_status_stays_the_same(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation, pass_percentage=0)
    client = logged_in_client(_moderator(organisation))

    dialog = _dialog(client, organisation, sitting, question)

    assert "will be notified." not in dialog.text_content()


def test_the_dialog_of_a_moderated_question_names_the_last_moderator_and_offers_to_remove(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    moderate_mark(
        sitting=sitting,
        question=question,
        awarded=True,
        moderator=cast(User, UserFactory(first_name="Mo", last_name="Derator")),
        reason="Overlooked",
        expected_current_id=None,
    )
    client = logged_in_client(_moderator(organisation))

    dialog = _dialog(client, organisation, sitting, question)
    rows = _rows(dialog)

    assert rows["Current mark"] == "Marked correct"
    assert rows["Current quiz score"] == "1/1"
    assert rows["Next quiz score"] == "0/1"
    assert rows["Last moderated by"] == "Mo Derator"
    assert "Last moderated at" in rows
    assert "Remove the mark for question 1?" in dialog.text_content()
    assert "Remove mark" in " ".join(dialog.text_content().split())


def test_the_dialog_of_an_unmoderated_question_has_no_last_moderated_rows(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    client = logged_in_client(_moderator(organisation))

    rows = _rows(_dialog(client, organisation, sitting, question))

    assert "Last moderated by" not in rows
    assert "Last moderated at" not in rows


def test_a_question_the_system_does_not_mark_is_refused_when_the_dialog_opens(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation, has_correct_option=False)
    client = logged_in_client(_moderator(organisation))

    response = _open(client, organisation, sitting, question)

    assert response.status_code == 422


def test_a_question_bank_viewer_cannot_moderate_and_writes_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    client = logged_in_client(
        _staff_with("question_bank_viewer", organisation=organisation)
    )

    response = _post(client, organisation, sitting, question, reason="Why")

    assert response.status_code in (403, 404)
    assert MarkModeration.objects.count() == 0


def test_a_moderator_who_may_not_see_question_detail_is_refused_and_writes_nothing(
    logged_in_client: Callable[[User], Client], monkeypatch: pytest.MonkeyPatch
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    client = logged_in_client(_moderator(organisation))
    monkeypatch.setattr(
        mark_moderation_action, "can_view_course_questions", lambda *_: False
    )

    response = _post(client, organisation, sitting, question, reason="Why")

    assert response.status_code in (403, 404)
    assert MarkModeration.objects.count() == 0


def test_a_cohort_grant_never_satisfies_the_check(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    learner = sitting.course_attempt.course_progress.learner
    cohort = CohortFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    viewer = cast(User, UserFactory(staff=True))
    assign_object_role(viewer, cohort, "cohort_admin")
    client = logged_in_client(viewer)

    response = _post(client, organisation, sitting, question, reason="Why")

    assert response.status_code in (403, 404)
    assert MarkModeration.objects.count() == 0


def test_a_sitting_of_another_organisation_is_a_404_and_writes_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(OrganisationFactory())
    client = logged_in_client(_moderator(organisation))

    response = _post(client, organisation, sitting, question, reason="Why")

    assert response.status_code == 404
    assert MarkModeration.objects.count() == 0


def test_the_viewers_own_sitting_is_refused(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    viewer = _moderator(organisation)
    sitting, question = _sitting_of(organisation, learner_user=viewer)
    client = logged_in_client(viewer)

    response = _post(client, organisation, sitting, question, reason="Why")

    assert response.status_code == 422
    assert "your own attempt" in response.content.decode()
    assert MarkModeration.objects.count() == 0


def test_a_stale_expected_current_is_refused_with_a_422(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    moderate_mark(
        sitting=sitting,
        question=question,
        awarded=True,
        moderator=cast(User, UserFactory()),
        reason="First",
        expected_current_id=None,
    )
    client = logged_in_client(_moderator(organisation))

    response = _post(client, organisation, sitting, question, reason="Second")

    assert response.status_code == 422
    assert "changed since you opened it" in response.content.decode()
    assert MarkModeration.objects.count() == 1


def test_an_expected_current_that_is_not_an_id_is_a_refusal_not_an_error(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    client = logged_in_client(_moderator(organisation))

    response = _post(
        client, organisation, sitting, question, reason="Why", expected_current="x"
    )

    assert response.status_code == 422
    assert MarkModeration.objects.count() == 0


@pytest.mark.parametrize("reason", ["", "x" * 501])
def test_a_missing_or_too_long_reason_re_renders_the_dialog_keeping_the_typed_reason(
    logged_in_client: Callable[[User], Client], reason: str
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    client = logged_in_client(_moderator(organisation))

    response = _post(client, organisation, sitting, question, reason=reason)

    dialog = lxml.html.fromstring(response.content.decode())
    assert response.status_code == 422
    assert [field.value or "" for field in dialog.cssselect("[name=reason]")] == [
        reason
    ]
    assert dialog.cssselect("[role=alert], [data-error-summary]") != []
    assert MarkModeration.objects.count() == 0


def test_a_question_outside_the_sitting_is_a_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _ = _sitting_of(organisation)
    _, foreign = _sitting_of(organisation)
    client = logged_in_client(_moderator(organisation))

    response = _post(client, organisation, sitting, foreign, reason="Why")

    assert response.status_code == 404


def test_a_success_writes_one_row_and_one_audit_entry(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, question = _sitting_of(organisation)
    client = logged_in_client(_moderator(organisation))

    _post(client, organisation, sitting, question, reason="Why")

    assert MarkModeration.objects.get().awarded is True
    assert AuditLogEntry.unscoped.filter(action="mark.moderated").count() == 1

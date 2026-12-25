"""The form answers page: educator_interface/panels/learner/form_answers.py."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast
from unittest.mock import patch

import lxml.html
import pytest

from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import subject_key
from freedom_ls.educator_interface.panels.common.question_detail import (
    QUESTION_DETAIL_HIDDEN_NOTE,
)
from freedom_ls.educator_interface.panels.learner import form_answers
from freedom_ls.educator_interface.panels.learner.form_answers import (
    form_answers_context,
)
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _grant,
    _interface_url,
    organisation_admin_viewer,
)
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionAnswerFileFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import FormProgress, FormQuestion, FormStrategy
from freedom_ls.form_engine.queries import AnswerGroup, answer_groups
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_object_role

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]


def _sitting(
    learner: Learner,
    *,
    strategy: str = FormStrategy.UNSCORED,
    completed: bool = True,
) -> FormProgress:
    attempt = CourseFormAttemptFactory(
        form=FormFactory(title="Intake form", strategy=strategy),
        course_progress=CourseProgressFactory(learner=learner),
        form_progress__completed_time=timezone.now() if completed else None,
    )
    return cast(FormProgress, attempt.form_progress)


def _question(
    sitting: FormProgress, text: str, order: int, type: str = "short_text"
) -> FormQuestion:
    page = sitting.form.pages.first() or FormPageFactory(form=sitting.form, order=1)
    return cast(
        FormQuestion,
        FormQuestionFactory(form_page=page, question=text, order=order, type=type),
    )


def _holder_client(
    organisation: Organisation, logged_in_client: Callable[[User], Client]
) -> Client:
    viewer = organisation_admin_viewer(organisation)
    _grant(viewer, "question_bank_viewer", organisation)
    return logged_in_client(viewer)


def _url(organisation: Organisation, sitting: FormProgress, suffix: str = "") -> str:
    return _interface_url(organisation.slug, f"form-answers/{sitting.pk}{suffix}")


def _region(
    client: Client, organisation: Organisation, sitting: FormProgress
) -> lxml.html.HtmlElement:
    response = client.get(
        f"{_url(organisation, sitting, '/__panels/answers')}?loaded=1",
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


def _text(element: lxml.html.HtmlElement) -> str:
    return " ".join(element.text_content().split())


def _views() -> list[AuditLogEntry]:
    return list(AuditLogEntry.unscoped.filter(action="question.viewed"))


def _answered_sitting(organisation: Organisation) -> FormProgress:
    sitting = _sitting(LearnerFactory(organisation=organisation))
    first = _question(sitting, "What is your name?", 1)
    _question(sitting, "Anything else?", 2)
    QuestionAnswerFactory(form_progress=sitting, question=first, text_answer="Ada")
    return sitting


def test_the_page_heads_each_question_with_its_number_and_wording_and_no_id(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _answered_sitting(organisation)

    region = _region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    headings = [
        _text(heading.getparent())
        for heading in region.cssselect("[data-testid=question-text]")
    ]
    assert headings == ["1. What is your name?", "2. Anything else?"]
    for question in FormQuestion.objects.filter(form_page__form=sitting.form):
        assert str(question.id) not in region.text_content()
    assert "Ada" in _text(region)


def test_a_skipped_question_reads_not_answered_under_its_heading(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _answered_sitting(organisation)

    region = _region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    (skipped,) = region.cssselect("[data-testid=unanswered-question]")
    assert skipped.get("data-asked") == "true"
    assert (
        _text(skipped.cssselect("[data-testid=question-text]")[0]) == "Anything else?"
    )


def test_a_choice_answer_lists_the_options(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation))
    question = _question(sitting, "Pick one", 1, type="multiple_choice")
    chosen = QuestionOptionFactory(question=question, text="Red", order=1)
    QuestionOptionFactory(question=question, text="Blue", order=2)
    answer = QuestionAnswerFactory(form_progress=sitting, question=question)
    answer.selected_options.add(chosen)

    region = _region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    text = _text(region)
    assert "Red" in text
    assert "Blue" in text


def test_an_open_sitting_shows_what_the_learner_has_answered_so_far(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation), completed=False)
    question = _question(sitting, "What is your name?", 1)
    QuestionAnswerFactory(form_progress=sitting, question=question, text_answer="Ada")

    region = _region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert "Ada" in _text(region)


def test_loading_the_answers_writes_one_entry_naming_the_form_the_sitting_and_the_learner(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _answered_sitting(organisation)

    _region(_holder_client(organisation, logged_in_client), organisation, sitting)

    (entry,) = _views()
    assert entry.target == sitting
    assert entry.organisation == organisation
    assert subject_key(sitting.course_attempt.course_progress.learner) in entry.subjects
    assert entry.details == {
        "surface": "form_answers",
        "forms": [{"id": str(sitting.form.pk), "title": "Intake form"}],
    }


def test_the_first_render_holds_the_skeleton_and_no_answers(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _answered_sitting(organisation)

    response = _holder_client(organisation, logged_in_client).get(
        _url(organisation, sitting)
    )

    content = response.content.decode()
    deferred = lxml.html.fromstring(content).xpath("//*[@hx-get]")
    assert [el for el in deferred if "/__panels/answers?loaded=1" in el.get("hx-get")]
    assert "What is your name?" not in content
    assert _views() == []


def test_a_viewer_without_question_detail_sees_the_note_and_nothing_is_logged(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _answered_sitting(organisation)

    region = _region(
        logged_in_client(organisation_admin_viewer(organisation)), organisation, sitting
    )

    assert QUESTION_DETAIL_HIDDEN_NOTE in _text(region)
    assert "What is your name?" not in _text(region)
    assert _views() == []


def test_the_page_names_the_form_and_links_back_to_the_learner_course_page(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _answered_sitting(organisation)

    document = _get_document(
        _holder_client(organisation, logged_in_client), _url(organisation, sitting)
    )

    assert _text(document.cssselect("#instance-title")[0]) == "Intake form"
    record = sitting.course_attempt.course_progress
    hrefs = [a.get("href") for a in document.cssselect("a")]
    assert _interface_url(organisation.slug, f"learner-courses/{record.pk}") in hrefs


def _outside_cohort(organisation: Organisation) -> tuple[User, FormProgress]:
    educator = cast(User, UserFactory(staff=True))
    assign_object_role(
        educator, CohortFactory(organisation=organisation), "cohort_admin"
    )
    return educator, _sitting(LearnerFactory(organisation=organisation))


def _other_organisations_educator(
    organisation: Organisation,
) -> tuple[User, FormProgress]:
    return (
        organisation_admin_viewer(OrganisationFactory()),
        _sitting(LearnerFactory(organisation=organisation)),
    )


def _a_quiz(organisation: Organisation) -> tuple[User, FormProgress]:
    return organisation_admin_viewer(organisation), _sitting(
        LearnerFactory(organisation=organisation), strategy=FormStrategy.QUIZ
    )


def _sat_by_someone_else(organisation: Organisation) -> tuple[User, FormProgress]:
    sitting = _sitting(LearnerFactory(organisation=organisation))
    sitting.user = UserFactory()
    sitting.save()
    return organisation_admin_viewer(organisation), sitting


def _in_a_cohort_the_educator_administers(
    organisation: Organisation,
) -> tuple[User, FormProgress]:
    cohort = CohortFactory(organisation=organisation)
    educator = cast(User, UserFactory(staff=True))
    assign_object_role(educator, cohort, "cohort_admin")
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    return educator, _sitting(learner)


@pytest.mark.parametrize(
    "build",
    [_outside_cohort, _other_organisations_educator, _a_quiz, _sat_by_someone_else],
)
@pytest.mark.parametrize("suffix", ["", "/__panels/answers?loaded=1"])
def test_a_sitting_the_educator_may_not_open_is_a_404_and_logs_nothing(
    build: Callable[[Organisation], tuple[User, FormProgress]],
    suffix: str,
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    educator, sitting = build(organisation)

    response = logged_in_client(educator).get(
        _url(organisation, sitting, suffix), HTTP_HX_REQUEST="true"
    )

    assert response.status_code == 404
    assert _views() == []


def test_a_file_answer_links_its_name_to_the_download(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation))
    question = _question(sitting, "Licence", 1, type="file_upload")
    answer = QuestionAnswerFactory(form_progress=sitting, question=question)
    stored = QuestionAnswerFileFactory(answer=answer, original_filename="licence.pdf")

    region = _region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    (link,) = [a for a in region.cssselect("a") if _text(a) == "licence.pdf"]
    assert link.get("href") == _interface_url(
        organisation.slug, f"form-answers/{sitting.pk}/files/{stored.pk}/download/"
    )


def test_a_file_uploaded_while_the_page_loads_does_not_break_it() -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation), completed=False)
    question = _question(sitting, "Upload your ID", 1, type="file_upload")

    def groups_then_upload(form_progress: FormProgress) -> list[AnswerGroup]:
        groups = answer_groups(form_progress)
        QuestionAnswerFileFactory(
            answer=QuestionAnswerFactory(form_progress=sitting, question=question)
        )
        return groups

    with patch.object(form_answers, "answer_groups", groups_then_upload):
        context = form_answers_context(sitting, organisation)

    assert context["download_urls"] == {}

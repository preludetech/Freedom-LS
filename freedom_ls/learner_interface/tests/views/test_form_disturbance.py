"""The results page of a sitting that a disturbance ended."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
import time_machine

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.form_engine.enums import Disturbance, DisturbanceKind
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import FormProgress, FormStrategy
from freedom_ls.learner_interface.tests.helpers import course_with_form, form_attempt
from freedom_ls.learner_progress.tests.helpers import course_progress_record

DISTURBED_AT = datetime(2026, 3, 2, 10, 17, tzinfo=UTC)


def _disturbed_results(client: Client, outcome: Disturbance) -> str:
    """The results page of a quiz sitting, with one wrong answer, that a logout ended."""
    user = UserFactory()
    form = FormFactory(
        strategy=FormStrategy.QUIZ, quiz_pass_percentage=70, quiz_show_incorrect=True
    )
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(form_page=page, type="multiple_choice", order=0)
    QuestionOptionFactory(question=question, correct=True)
    wrong = QuestionOptionFactory(question=question, correct=False)
    course = course_with_form(form)
    course_progress_record(course, user)
    sitting: FormProgress = form_attempt(course, user, form)
    QuestionAnswerFactory(
        form_progress=sitting, question=question
    ).selected_options.add(wrong)
    sitting.complete_disturbed(DisturbanceKind.LOGOUT, DISTURBED_AT, outcome)
    client.force_login(user)
    url = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    return client.get(url).content.decode()


@pytest.mark.django_db
@time_machine.travel(DISTURBED_AT, tick=False)
def test_the_results_page_of_a_logout_disturbed_sitting_shows_the_note_and_time(
    mock_site_context: object, client: Client
) -> None:
    content = _disturbed_results(client, Disturbance.AUTO_FAIL)

    assert 'data-testid="disturbance-note"' in content
    assert "You signed out during the quiz at" in content
    assert 'datetime="2026-03-02T10:17:00' in content


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("outcome", "text"),
    [
        (Disturbance.AUTO_FAIL, "failed with a score of 0"),
        (Disturbance.AUTO_MARK, "marked with the answers you had saved"),
    ],
)
def test_the_note_says_what_was_done_with_the_attempt(
    mock_site_context: object, client: Client, outcome: Disturbance, text: str
) -> None:
    content = _disturbed_results(client, outcome)

    assert text in content


@pytest.mark.django_db
def test_a_disturbed_sitting_is_not_called_changed_since_it_was_sat(
    mock_site_context: object, client: Client
) -> None:
    content = _disturbed_results(client, Disturbance.AUTO_FAIL)

    assert 'data-testid="stored-score-note"' not in content


@pytest.mark.django_db
def test_an_auto_failed_sitting_lists_no_incorrect_answers(
    mock_site_context: object, client: Client
) -> None:
    content = _disturbed_results(client, Disturbance.AUTO_FAIL)

    assert 'data-testid="incorrect-answers-section"' not in content


@pytest.mark.django_db
def test_an_auto_marked_sitting_lists_its_incorrect_answers(
    mock_site_context: object, client: Client
) -> None:
    content = _disturbed_results(client, Disturbance.AUTO_MARK)

    assert 'data-testid="incorrect-answers-section"' in content

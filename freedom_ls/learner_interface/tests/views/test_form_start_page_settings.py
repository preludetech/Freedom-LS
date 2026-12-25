"""The quiz start page lists the quiz's settings in one definition list, each row
only when it applies."""

from __future__ import annotations

import lxml.html
import pytest

from django.http import HttpResponse
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import Disturbance, Form, FormProgress, FormStrategy
from freedom_ls.learner_interface.tests.helpers import course_with_form, form_attempt
from freedom_ls.learner_management.tests.helpers import register_user_for_course


def _quiz(**fields: object) -> Form:
    form: Form = FormFactory(
        **{"strategy": FormStrategy.QUIZ, "quiz_pass_percentage": 80, **fields}
    )
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(form_page=page, type="multiple_choice", order=0)
    QuestionOptionFactory(question=question, correct=True)
    QuestionOptionFactory(question=question, correct=False)
    return form


def _start(client: Client, form: Form) -> tuple[HttpResponse, Course]:
    user = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    response: HttpResponse = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    return response, course


def _tree(response: HttpResponse) -> lxml.html.HtmlElement:
    return lxml.html.fromstring(response.content)


def _row(response: HttpResponse, name: str) -> str | None:
    """The whitespace-normalised value of a setting row, None when it is absent."""
    rows = _tree(response).xpath(f"//*[@data-testid='quiz-setting-{name}']")
    if not rows:
        return None
    return " ".join(rows[0].xpath("./dd")[0].text_content().split())


def _notes(response: HttpResponse) -> list[str]:
    """The note hooks under the settings list, the disturbance one with its outcome."""
    spans = _tree(response).xpath(
        "//dl[@data-testid='quiz-settings']/following-sibling::p"
        "/*[starts-with(@data-testid, 'quiz-')]"
    )
    return [
        ":".join(filter(None, [span.get("data-testid"), span.get("data-outcome")]))
        for span in spans
    ]


@pytest.mark.django_db
def test_a_plain_quiz_lists_questions_and_pass_mark_only(
    mock_site_context: object, client: Client
) -> None:
    response, _ = _start(client, _quiz())

    rows = {
        name: _row(response, name)
        for name in (
            "questions",
            "pages",
            "pass-mark",
            "time-limit",
            "attempts",
            "auto-exit",
            "stay-active",
        )
    }
    assert rows == {
        "questions": "1",
        "pages": None,
        "pass-mark": "80%",
        "time-limit": None,
        "attempts": None,
        "auto-exit": None,
        "stay-active": None,
    }


@pytest.mark.django_db
def test_a_quiz_of_several_pages_lists_how_many(
    mock_site_context: object, client: Client
) -> None:
    form = _quiz()
    second_page = FormPageFactory(form=form, order=1)
    FormQuestionFactory(form_page=second_page, type="multiple_choice", order=0)

    response, _ = _start(client, form)

    assert _row(response, "pages") == "2"


@pytest.mark.django_db
def test_a_quiz_without_a_pass_mark_has_no_pass_mark_row(
    mock_site_context: object, client: Client
) -> None:
    response, _ = _start(client, _quiz(quiz_pass_percentage=None))

    assert _row(response, "pass-mark") is None


@pytest.mark.django_db
def test_a_timed_quiz_lists_its_time_limit_and_says_the_clock_keeps_running(
    mock_site_context: object, client: Client
) -> None:
    response, _ = _start(client, _quiz(time_limit_minutes=90))

    assert (_row(response, "time-limit"), _notes(response)) == (
        "1 hour 30 minutes",
        ["quiz-clock-note"],
    )


@pytest.mark.django_db
def test_a_capped_quiz_lists_the_attempts_used(
    mock_site_context: object, client: Client
) -> None:
    response, _ = _start(client, _quiz(max_attempts=4))

    assert "0 of 4" in (_row(response, "attempts") or "")


@pytest.mark.django_db
def test_a_quiz_under_a_presence_rule_lists_stay_active(
    mock_site_context: object, client: Client
) -> None:
    response, _ = _start(
        client,
        _quiz(presence_timeout_seconds=120, disturbance=Disturbance.NONE),
    )

    assert "2 minutes" in (_row(response, "stay-active") or "")


@pytest.mark.django_db
def test_a_quiz_under_a_disturbance_rule_lists_auto_exit_and_the_auto_fail_outcome(
    mock_site_context: object, client: Client
) -> None:
    response, _ = _start(
        client,
        _quiz(presence_timeout_seconds=300, disturbance=Disturbance.AUTO_FAIL),
    )

    assert "5 minutes" in (_row(response, "auto-exit") or "")
    assert _notes(response) == ["quiz-disturbance-note:auto_fail"]


@pytest.mark.django_db
def test_the_auto_mark_outcome_names_the_saved_answers(
    mock_site_context: object, client: Client
) -> None:
    response, _ = _start(
        client,
        _quiz(presence_timeout_seconds=300, disturbance=Disturbance.AUTO_MARK),
    )

    assert _notes(response) == ["quiz-disturbance-note:auto_mark"]


@pytest.mark.django_db
def test_a_timed_quiz_under_a_rule_has_one_sentence_under_the_list(
    mock_site_context: object, client: Client
) -> None:
    response, _ = _start(
        client,
        _quiz(
            time_limit_minutes=30,
            presence_timeout_seconds=300,
            disturbance=Disturbance.AUTO_FAIL,
        ),
    )

    assert _notes(response) == [
        "quiz-clock-note",
        "quiz-disturbance-note:auto_fail",
    ]


@pytest.mark.django_db
def test_no_sentence_sits_under_the_list_without_a_time_limit_or_rule(
    mock_site_context: object, client: Client
) -> None:
    response, _ = _start(client, _quiz())

    assert _notes(response) == []


@pytest.mark.django_db
def test_a_passed_quiz_with_no_cap_shows_the_attempts_row_holding_the_badge_alone(
    mock_site_context: object, client: Client
) -> None:
    form = _quiz(retry_wait_minutes=[30])
    user = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    form_attempt(course, user, form, scores={"score": 1, "max_score": 1})
    FormProgress.objects.filter(completed_time__isnull=True).update(
        completed_time="2030-01-01T00:00:00Z"
    )

    response: HttpResponse = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert (
        _row(response, "attempts") is not None,
        bool(_tree(response).xpath("//*[@data-testid='attempt-passed-note']")),
        bool(_tree(response).xpath("//*[@data-testid='attempt-count']")),
    ) == (True, True, False)

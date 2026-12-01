"""A quiz that caps sittings refuses a start once they are used, on every route
that starts one, and its start page says how many are left."""

from __future__ import annotations

from typing import cast

import lxml.html
import pytest

from django.http import HttpResponse
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.declarations import declaration_text_hash
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormDeclaration,
    FormProgress,
    FormStrategy,
)
from freedom_ls.learner_interface.tests.helpers import course_with_form, form_attempt
from freedom_ls.learner_management.tests.helpers import register_user_for_course
from freedom_ls.learner_progress.models import CourseFormAttempt

MAX_ATTEMPTS = 2


def _quiz(**fields: object) -> Form:
    """A one-question quiz."""
    form: Form = FormFactory(
        strategy=FormStrategy.QUIZ, quiz_pass_percentage=70, **fields
    )
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(form_page=page, type="multiple_choice", order=0)
    QuestionOptionFactory(question=question, correct=True)
    QuestionOptionFactory(question=question, correct=False)
    return form


def _learner_course(client: Client, form: Form) -> tuple[Course, User]:
    user: User = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    return course, user


def _use_up_sittings(course: Course, user: User, form: Form, count: int) -> None:
    for _ in range(count):
        form_attempt(course, user, form, scores={"score": 0, "max_score": 1})
        FormProgress.objects.filter(completed_time__isnull=True).update(
            completed_time="2030-01-01T00:00:00Z"
        )


def _kwargs(course: Course) -> dict[str, object]:
    return {"course_slug": course.slug, "index": 1}


def _start_page_url(course: Course) -> str:
    return reverse("learner_interface:view_course_item", kwargs=_kwargs(course))


def _written() -> tuple[int, int, int]:
    return (
        FormProgress.objects.count(),
        CourseFormAttempt.objects.count(),
        FormDeclaration.objects.count(),
    )


def _location(response: HttpResponse) -> str:
    return cast("str", response["Location"])


def _testids(response: HttpResponse) -> set[str]:
    tree = lxml.html.fromstring(response.content)
    return {str(element) for element in tree.xpath("//@data-testid")}


@pytest.fixture
def capped_course(
    mock_site_context: object, client: Client
) -> tuple[Course, Form, User]:
    form = _quiz(max_attempts=MAX_ATTEMPTS)
    course, user = _learner_course(client, form)
    return course, form, user


@pytest.mark.django_db
def test_form_start_at_the_cap_redirects_to_the_start_page_and_writes_nothing(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS)
    written = _written()

    response = client.get(
        reverse("learner_interface:form_start", kwargs=_kwargs(course))
    )

    assert _location(response) == _start_page_url(course)
    assert _written() == written


@pytest.mark.django_db
def test_the_start_page_at_the_cap_says_no_attempts_are_left_and_offers_no_retry(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS)

    testids = _testids(client.get(_start_page_url(course)))

    assert "attempt-no-attempts-left" in testids
    assert "try-again-button" not in testids


@pytest.mark.django_db
def test_the_start_page_with_sittings_left_shows_the_count_and_try_again(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS - 1)

    testids = _testids(client.get(_start_page_url(course)))

    assert {"attempt-count", "try-again-button"} <= testids
    assert "attempt-no-attempts-left" not in testids


@pytest.mark.django_db
def test_the_start_page_of_a_quiz_without_a_cap_shows_neither_line(
    mock_site_context: object, client: Client
) -> None:
    form = _quiz()
    course, user = _learner_course(client, form)
    _use_up_sittings(course, user, form, 1)

    testids = _testids(client.get(_start_page_url(course)))

    assert testids.isdisjoint({"attempt-count", "attempt-no-attempts-left"})


@pytest.mark.django_db
def test_a_signed_declaration_post_at_the_cap_redirects_to_the_start_page_and_writes_nothing(
    mock_site_context: object, client: Client
) -> None:
    form = _quiz(max_attempts=MAX_ATTEMPTS, requires_declaration=True)
    course, user = _learner_course(client, form)
    _use_up_sittings(course, user, form, MAX_ATTEMPTS)
    written = _written()

    response = client.post(
        reverse("learner_interface:form_declaration", kwargs=_kwargs(course)),
        {
            "agreed": "on",
            "typed_name": "Thandi Nkosi",
            "text_hash": declaration_text_hash(form.effective_declaration_text()),
        },
    )

    assert _location(response) == _start_page_url(course)
    assert _written() == written


def _declaration_quiz_at_the_cap(client: Client) -> Course:
    form = _quiz(max_attempts=MAX_ATTEMPTS, requires_declaration=True)
    course, user = _learner_course(client, form)
    _use_up_sittings(course, user, form, MAX_ATTEMPTS)
    return course


@pytest.mark.django_db
def test_form_declaration_at_the_cap_redirects_to_the_start_page(
    mock_site_context: object, client: Client
) -> None:
    course = _declaration_quiz_at_the_cap(client)

    response = client.get(
        reverse("learner_interface:form_declaration", kwargs=_kwargs(course))
    )

    assert _location(response) == _start_page_url(course)


@pytest.mark.django_db
def test_form_start_of_a_declaration_quiz_at_the_cap_redirects_to_the_start_page(
    mock_site_context: object, client: Client
) -> None:
    course = _declaration_quiz_at_the_cap(client)

    response = client.get(
        reverse("learner_interface:form_start", kwargs=_kwargs(course))
    )

    assert _location(response) == _start_page_url(course)


def _passed_course(client: Client) -> Course:
    form = _quiz(max_attempts=MAX_ATTEMPTS)
    course, user = _learner_course(client, form)
    form_attempt(course, user, form, scores={"score": 1, "max_score": 1})
    FormProgress.objects.filter(completed_time__isnull=True).update(
        completed_time="2030-01-01T00:00:00Z"
    )
    return course


@pytest.mark.django_db
def test_form_start_after_a_pass_redirects_to_the_start_page_and_writes_nothing(
    mock_site_context: object, client: Client
) -> None:
    course = _passed_course(client)
    written = _written()

    response = client.get(
        reverse("learner_interface:form_start", kwargs=_kwargs(course))
    )

    assert _location(response) == _start_page_url(course)
    assert _written() == written


@pytest.mark.django_db
def test_the_start_page_after_a_pass_shows_the_passed_note_and_no_count_on_every_visit(
    mock_site_context: object, client: Client
) -> None:
    course = _passed_course(client)

    first = _testids(client.get(_start_page_url(course)))
    second = _testids(client.get(_start_page_url(course)))

    assert "attempt-passed-note" in first & second
    assert "attempt-count" not in first | second

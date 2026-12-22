"""A quiz that caps sittings refuses a start once they are used, on every route
that starts one, and its start page says how many are left."""

from __future__ import annotations

import datetime
from typing import cast

import lxml.html
import pytest
import time_machine

from django.http import HttpResponse
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.base.templatetags.time_tags import clock
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.factories import CoursePauseFactory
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
from freedom_ls.learner_interface.tests.helpers import (
    collection_item_for,
    course_with_form,
    form_attempt,
)
from freedom_ls.learner_management.tests.helpers import register_user_for_course
from freedom_ls.learner_progress.attempts import start_attempt
from freedom_ls.learner_progress.factories import ExtraAttemptEntryFactory
from freedom_ls.learner_progress.models import CourseFormAttempt
from freedom_ls.learner_progress.tests.helpers import course_progress_record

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
def test_the_start_page_at_the_cap_puts_the_badge_on_the_attempts_row(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS)

    tree = lxml.html.fromstring(client.get(_start_page_url(course)).content)

    (row,) = tree.xpath("//*[@data-testid='quiz-setting-attempts']")
    assert (
        " ".join(row.text_content().split()) == "Attempts 2 of 2 used No attempts left"
    )
    assert not tree.xpath("//*[@x-data='coursePlayer']//*[contains(@class, 'callout')]")


@pytest.mark.django_db
def test_the_start_page_with_an_open_sitting_at_the_cap_offers_continue_and_no_refusal(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    """The cap was lowered under an open sitting: the learner resumes it."""
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS)
    form_attempt(course, user, form)

    testids = _testids(client.get(_start_page_url(course)))

    assert "continue-form-button" in testids
    assert "attempt-no-attempts-left" not in testids


@pytest.mark.django_db
def test_the_start_page_past_the_cap_counts_the_sittings_used(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    """The cap was lowered below the sittings already completed."""
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS + 1)

    response = client.get(_start_page_url(course))

    tree = lxml.html.fromstring(response.content)
    row = tree.xpath("//*[@data-testid='quiz-setting-attempts']")[0]
    assert f"{MAX_ATTEMPTS + 1} of {MAX_ATTEMPTS} used" in " ".join(
        row.text_content().split()
    )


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
def test_the_start_page_after_a_pass_shows_the_passed_badge_and_the_count_on_every_visit(
    mock_site_context: object, client: Client
) -> None:
    course = _passed_course(client)

    first = _testids(client.get(_start_page_url(course)))
    second = _testids(client.get(_start_page_url(course)))

    assert {"attempt-passed-note", "attempt-count"} <= first & second


WAIT_MINUTES = 30
DURING_THE_WAIT = datetime.timedelta(minutes=10)
AFTER_THE_WAIT = datetime.timedelta(minutes=WAIT_MINUTES + 1)


def _waiting_course(client: Client) -> tuple[Course, User]:
    """A quiz with a wait and a learner whose one failed sitting just completed."""
    form = _quiz(retry_wait_minutes=[WAIT_MINUTES])
    course, user = _learner_course(client, form)
    form_attempt(
        course,
        user,
        form,
        scores={"score": 0, "max_score": 1},
        completed_time=timezone.now(),
    )
    return course, user


def _after(delay: datetime.timedelta) -> time_machine.travel:
    """The clock moved on by `delay`, so a login session stays valid."""
    return time_machine.travel(timezone.now() + delay)


def _try_again_button(response: HttpResponse) -> lxml.html.HtmlElement:
    tree = lxml.html.fromstring(response.content)
    return tree.xpath("//*[@data-testid='try-again-button']")[0]


@pytest.mark.django_db
def test_form_start_during_a_wait_redirects_to_the_start_page_and_writes_nothing(
    mock_site_context: object, client: Client
) -> None:
    course, _user = _waiting_course(client)
    written = _written()

    with _after(DURING_THE_WAIT):
        response = client.get(
            reverse("learner_interface:form_start", kwargs=_kwargs(course))
        )

    assert _location(response) == _start_page_url(course)
    assert _written() == written


@pytest.mark.django_db
def test_the_start_page_during_a_wait_shows_the_reason_and_a_disabled_try_again_button(
    mock_site_context: object, client: Client
) -> None:
    course, _user = _waiting_course(client)

    with _after(DURING_THE_WAIT):
        response = client.get(_start_page_url(course))

    button = _try_again_button(response)
    form_element = button.getparent()
    while form_element.tag != "form":
        form_element = form_element.getparent()
    assert "attempt-wait-reason" in _testids(response)
    assert (
        button.tag,
        button.get("id"),
        button.get("disabled"),
        button.get("aria-describedby"),
        form_element.get("method"),
        form_element.get("action"),
    ) == (
        "button",
        "attempt-retry-button",
        "disabled",
        "attempt-wait-reason",
        "get",
        reverse("learner_interface:form_start", kwargs=_kwargs(course)),
    )


@pytest.mark.django_db
def test_the_wait_status_sits_inside_the_retry_form_with_the_countdown_data(
    mock_site_context: object, client: Client
) -> None:
    course, _user = _waiting_course(client)

    with _after(DURING_THE_WAIT):
        response = client.get(_start_page_url(course))

    tree = lxml.html.fromstring(response.content)
    form_element = tree.xpath("//form[@x-data='attemptCountdown']")[0]
    decision = response.context["attempt_decision"]
    status = form_element.xpath(".//*[@data-testid='attempt-wait-status']")[0]
    reason = form_element.xpath(".//*[@data-testid='attempt-wait-reason']")[0]
    assert (
        form_element.get("data-remaining-seconds"),
        form_element.get("data-button-id"),
        form_element.xpath(".//*[@data-testid='try-again-button']") != [],
        status.get("aria-hidden"),
        status.text_content().strip(),
        reason.get("id"),
        "sr-only" in reason.get("class"),
    ) == (
        str(decision.remaining_seconds),
        "attempt-retry-button",
        True,
        "true",
        f"Opens in {clock(decision.remaining_seconds)}",
        "attempt-wait-reason",
        True,
    )


@pytest.mark.django_db
def test_no_wait_sentence_sits_outside_the_retry_form(
    mock_site_context: object, client: Client
) -> None:
    course, _user = _waiting_course(client)

    with _after(DURING_THE_WAIT):
        response = client.get(_start_page_url(course))

    tree = lxml.html.fromstring(response.content)
    assert not tree.xpath(
        "//*[@data-testid='attempt-wait-reason'][not(ancestor::form)]"
    )
    assert (
        "You can try again at"
        in tree.xpath("//form//*[@data-testid='attempt-wait-reason']")[0].text_content()
    )


@pytest.mark.django_db
def test_the_start_page_after_the_wait_shows_the_try_again_link_and_no_wait_line(
    mock_site_context: object, client: Client
) -> None:
    course, _user = _waiting_course(client)

    with _after(AFTER_THE_WAIT):
        response = client.get(_start_page_url(course))

    link = _try_again_button(response)
    assert (link.tag, link.get("href")) == (
        "a",
        reverse("learner_interface:form_start", kwargs=_kwargs(course)),
    )
    assert "attempt-wait-reason" not in _testids(response)


@pytest.mark.django_db
def test_a_paused_learner_mid_wait_sees_the_paused_panel_with_no_wait_line_or_button(
    mock_site_context: object, client: Client
) -> None:
    course, user = _waiting_course(client)
    CoursePauseFactory(course_progress=course_progress_record(course, user))

    with _after(DURING_THE_WAIT):
        response = client.get(_start_page_url(course))

    assert response.status_code == 200
    assert "course-paused-panel" in _testids(response)
    assert _testids(response).isdisjoint(
        {"attempt-wait-reason", "retry-quiz-button", "attempt-count"}
    )


def _results_url(course: Course) -> str:
    return reverse("learner_interface:course_form_complete", kwargs=_kwargs(course))


@pytest.mark.django_db
def test_the_results_page_after_a_fail_with_sittings_left_shows_the_count_and_the_retry_link(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = capped_course
    _use_up_sittings(course, user, form, 1)

    response = client.get(_results_url(course))

    start_url = reverse("learner_interface:form_start", kwargs=_kwargs(course))
    tree = lxml.html.fromstring(response.content)
    assert "attempt-count" in _testids(response)
    assert tree.xpath(f"//a[@href='{start_url}']")


@pytest.mark.django_db
def test_the_results_page_with_no_attempts_left_says_so_and_offers_no_retry(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS)

    response = client.get(_results_url(course))

    start_url = reverse("learner_interface:form_start", kwargs=_kwargs(course))
    tree = lxml.html.fromstring(response.content)
    assert "attempt-no-attempts-left" in _testids(response)
    assert "retry-quiz-button" not in _testids(response)
    (badge,) = tree.xpath("//*[@data-testid='attempt-no-attempts-left']")
    assert " ".join(badge.text_content().split()) == "No attempts left"
    assert "callout" not in badge.get("class", "")
    assert not tree.xpath("//*[@x-data='coursePlayer']//*[contains(@class, 'callout')]")
    assert not tree.xpath(f"//a[@href='{start_url}']")
    assert not tree.xpath("//*[@id='attempt-retry-button']")


@pytest.mark.django_db
def test_the_results_page_during_a_wait_shows_the_reason_and_a_disabled_retry_button(
    mock_site_context: object, client: Client
) -> None:
    course, _user = _waiting_course(client)

    with _after(DURING_THE_WAIT):
        response = client.get(_results_url(course))

    tree = lxml.html.fromstring(response.content)
    button = tree.xpath("//*[@data-testid='retry-quiz-button']")[0]
    form_element = button.getparent()
    while form_element.tag != "form":
        form_element = form_element.getparent()
    assert form_element.xpath(".//*[@data-testid='attempt-wait-status']")
    assert not tree.xpath(
        "//*[@data-testid='attempt-wait-reason'][not(ancestor::form)]"
    )
    assert (button.tag, button.get("id"), button.get("disabled")) == (
        "button",
        "attempt-retry-button",
        "disabled",
    )
    assert button.get("aria-describedby") == "attempt-wait-reason"


@pytest.mark.django_db
def test_a_paused_learner_mid_wait_sees_no_wait_line_or_button_on_the_results_page(
    mock_site_context: object, client: Client
) -> None:
    course, user = _waiting_course(client)
    CoursePauseFactory(course_progress=course_progress_record(course, user))

    with _after(DURING_THE_WAIT):
        response = client.get(_results_url(course))

    assert response.status_code == 200
    assert _testids(response).isdisjoint(
        {"attempt-wait-reason", "retry-quiz-button", "attempt-count"}
    )
    assert b"attempt-retry-button" not in response.content


@pytest.mark.django_db
def test_the_results_page_of_a_passed_sitting_renders_nothing_from_the_attempt_partial(
    mock_site_context: object, client: Client
) -> None:
    course = _passed_course(client)

    testids = _testids(client.get(_results_url(course)))

    assert testids.isdisjoint(
        {
            "attempt-count",
            "attempt-passed-note",
            "attempt-no-attempts-left",
            "attempt-wait-reason",
        }
    )


@pytest.mark.django_db
def test_the_results_page_of_a_quiz_without_the_keys_renders_nothing_from_the_attempt_partial(
    mock_site_context: object, client: Client
) -> None:
    form = _quiz()
    course, user = _learner_course(client, form)
    form_attempt(
        course,
        user,
        form,
        scores={"score": 0, "max_score": 1},
        completed_time=timezone.now(),
    )

    testids = _testids(client.get(_results_url(course)))

    assert testids.isdisjoint(
        {"attempt-count", "attempt-no-attempts-left", "attempt-wait-reason"}
    )


@pytest.mark.django_db
def test_the_results_page_centres_the_attempt_count_under_the_outcome_header(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    """The count used to hug the left edge between a centred header and score ring."""
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS - 1)

    response = client.get(_results_url(course))

    tree = lxml.html.fromstring(response.content)
    (count,) = tree.xpath("//*[@data-testid='attempt-count']")
    classes = count.get("class", "").split()
    assert "text-center" in classes
    assert "text-left" not in classes


def _give_one(course: Course, form: Form, user: User) -> None:
    ExtraAttemptEntryFactory(
        course_progress=course_progress_record(course, user),
        collection_item=collection_item_for(course, form),
        count=1,
    )


def _attempt_count_text(response: HttpResponse) -> str:
    tree = lxml.html.fromstring(response.content)
    (count,) = tree.xpath("//*[@data-testid='attempt-count']")
    return " ".join(count.text_content().split())


@pytest.mark.django_db
def test_a_learner_given_an_extra_attempt_at_the_cap_passes_the_start_gate_and_starts(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS)
    _give_one(course, form, user)

    response = client.get(
        reverse("learner_interface:form_start", kwargs=_kwargs(course))
    )

    assert _location(response) != _start_page_url(course)
    assert FormProgress.objects.filter(completed_time__isnull=True).count() == 1


@pytest.mark.django_db
def test_start_attempt_creates_a_sitting_for_a_learner_given_an_extra_attempt(
    capped_course: tuple[Course, Form, User],
) -> None:
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS)
    _give_one(course, form, user)
    record = course_progress_record(course, user)

    sitting = start_attempt(record, collection_item_for(course, form), disturbance=None)

    assert sitting.completed_time is None


@pytest.mark.django_db
def test_the_start_page_reads_the_raised_allowance_after_an_extra_attempt(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS)
    _give_one(course, form, user)

    response = client.get(_start_page_url(course))

    assert _attempt_count_text(response) == "2 of 3 used"
    assert "try-again-button" in _testids(response)


@pytest.mark.django_db
def test_the_results_page_reads_the_raised_allowance_after_an_extra_attempt(
    capped_course: tuple[Course, Form, User], client: Client
) -> None:
    course, form, user = capped_course
    _use_up_sittings(course, user, form, MAX_ATTEMPTS)
    _give_one(course, form, user)

    response = client.get(_results_url(course))

    assert _attempt_count_text(response) == "Attempts: 2 of 3 used"

"""The results page of a sitting that a disturbance ended."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import cast

import pytest
import time_machine

from django.http import HttpResponse
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.factories import (
    CourseDeadlineConfigFactory,
    CoursePauseFactory,
)
from freedom_ls.form_engine.declarations import declaration_text_hash
from freedom_ls.form_engine.enums import (
    CompletionReason,
    Disturbance,
    DisturbanceKind,
)
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import Form, FormProgress, FormStrategy
from freedom_ls.learner_interface.tests.helpers import (
    course_with_form,
    form_attempt,
    set_due_date,
)
from freedom_ls.learner_management.tests.helpers import register_user_for_course
from freedom_ls.learner_progress.models import CourseFormAttempt, CourseProgress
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
@time_machine.travel(DISTURBED_AT, tick=False)
def test_the_note_time_is_a_local_time_element_the_browser_shows_in_the_learners_zone(
    mock_site_context: object, client: Client
) -> None:
    """The note used to print the time in the server zone, so a learner in another zone
    read a different time here than in the retry wait on the same page."""
    content = _disturbed_results(client, Disturbance.AUTO_FAIL)

    assert '<time datetime="2026-03-02T10:17:00+00:00" x-data="localTime"' in content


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


def _ruled_quiz(**fields: object):
    form = FormFactory(
        **{
            "strategy": FormStrategy.QUIZ,
            "quiz_pass_percentage": 70,
            "presence_timeout_seconds": 150,
            "disturbance": Disturbance.AUTO_FAIL,
            **fields,
        }
    )
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(form_page=page, type="multiple_choice", order=0)
    QuestionOptionFactory(question=question, correct=True)
    return form


@pytest.mark.django_db
@time_machine.travel(DISTURBED_AT, tick=False)
def test_form_start_stamps_a_new_sitting_under_a_rule(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    course = course_with_form(_ruled_quiz())
    register_user_for_course(course, user)
    client.force_login(user)

    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    attempt = CourseFormAttempt.objects.get()
    assert (attempt.last_interaction_at, attempt.presence_timeout_seconds) == (
        DISTURBED_AT,
        150,
    )


@pytest.mark.django_db
@time_machine.travel(DISTURBED_AT, tick=False)
def test_a_signed_declaration_stamps_the_new_sitting_under_a_rule(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = _ruled_quiz(requires_declaration=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    client.post(
        reverse(
            "learner_interface:form_declaration",
            kwargs={"course_slug": course.slug, "index": 1},
        ),
        {
            "agreed": "on",
            "typed_name": "Thandi Nkosi",
            "text_hash": declaration_text_hash(form.effective_declaration_text()),
        },
    )

    attempt = CourseFormAttempt.objects.get()
    assert (attempt.last_interaction_at, attempt.presence_timeout_seconds) == (
        DISTURBED_AT,
        150,
    )


@pytest.mark.django_db
def test_form_start_leaves_a_new_sitting_without_a_rule_unstamped(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    course = course_with_form(_ruled_quiz(presence_timeout_seconds=None))
    register_user_for_course(course, user)
    client.force_login(user)

    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert CourseFormAttempt.objects.get().last_interaction_at is None


STARTED_AT = datetime(2026, 3, 2, 10, 0, tzinfo=UTC)
AWAY_AT = STARTED_AT + timedelta(seconds=150)
LATE = STARTED_AT + timedelta(minutes=20)
WITHIN_TIMEOUT = STARTED_AT + timedelta(seconds=160)

ROUTES = [
    "view_course_item",
    "form_start",
    "form_declaration",
    "form_fill_page",
    "form_submit_and_exit",
    "form_save_and_exit",
    "course_form_complete",
]

EXIT_ROUTES = {"form_submit_and_exit", "form_save_and_exit"}

RuledCourse = tuple[Course, Form, User, CourseProgress]


def _route_response(client: Client, course: Course, route: str) -> HttpResponse:
    kwargs: dict[str, object] = {"course_slug": course.slug, "index": 1}
    if route == "form_fill_page":
        kwargs["page_number"] = 1
    url = reverse(f"learner_interface:{route}", kwargs=kwargs)
    response = client.post(url) if route in EXIT_ROUTES else client.get(url)
    return cast("HttpResponse", response)


def _results_url(course: Course) -> str:
    return reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )


def _last_touched_at_start(course: Course, user: User, form: Form) -> FormProgress:
    """An open sitting under a 150 second presence timeout, last touched when it began."""
    sitting = form_attempt(course, user, form)
    FormProgress.objects.filter(pk=sitting.pk).update(start_time=STARTED_AT)
    sitting.refresh_from_db()
    CourseFormAttempt.objects.filter(form_progress=sitting).update(
        last_interaction_at=STARTED_AT, presence_timeout_seconds=150
    )
    return sitting


def _closed(course: Course, form: Form) -> None:
    set_due_date(course, form, due_date=date(2026, 3, 10))
    CourseDeadlineConfigFactory(course=course, close_items="on")


def _access_ended(course: Course, form: Form) -> None:
    Course.objects.filter(pk=course.pk).update(time_limit_days=30)
    CourseDeadlineConfigFactory(course=course, end_course_access="on")


@pytest.fixture
def ruled_course(mock_site_context: object, client: Client) -> RuledCourse:
    """A registered, logged-in learner on a course whose only item is a ruled quiz."""
    user: User = UserFactory()
    form = _ruled_quiz()
    course = course_with_form(form)
    record = course_progress_record(
        course, user, created_at=STARTED_AT - timedelta(days=1)
    )
    client.force_login(user)
    return course, form, user, record


@pytest.mark.django_db
@pytest.mark.parametrize("route", ROUTES)
@time_machine.travel(LATE, tick=False)
def test_a_route_completes_an_away_sitting_as_away_at_the_away_instant(
    ruled_course: RuledCourse, client: Client, route: str
) -> None:
    course, form, user, _record = ruled_course
    sitting = _last_touched_at_start(course, user, form)

    _route_response(client, course, route)

    sitting.refresh_from_db()
    assert (
        sitting.disturbance_kind,
        sitting.completion_reason,
        sitting.disturbed_at,
    ) == (DisturbanceKind.AWAY, CompletionReason.DISTURBED_FAIL, AWAY_AT)


@pytest.mark.django_db
@pytest.mark.parametrize("route", ROUTES[:-1])
@time_machine.travel(LATE, tick=False)
def test_a_route_redirects_an_away_sitting_to_the_results(
    ruled_course: RuledCourse, client: Client, route: str
) -> None:
    course, form, user, _record = ruled_course
    _last_touched_at_start(course, user, form)

    response = _route_response(client, course, route)

    assert response["Location"] == _results_url(course)


@pytest.mark.django_db
@time_machine.travel(LATE, tick=False)
def test_the_results_route_renders_an_away_sitting(
    ruled_course: RuledCourse, client: Client
) -> None:
    course, form, user, _record = ruled_course
    _last_touched_at_start(course, user, form)

    response = _route_response(client, course, "course_form_complete")

    assert response.status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize("scenario", [_closed, _access_ended])
@time_machine.travel(LATE, tick=False)
def test_an_away_sitting_completes_on_a_closed_item_and_after_access_ended(
    ruled_course: RuledCourse, client: Client, scenario: Callable[[Course, Form], None]
) -> None:
    course, form, user, _record = ruled_course
    scenario(course, form)
    sitting = _last_touched_at_start(course, user, form)

    _route_response(client, course, "view_course_item")

    sitting.refresh_from_db()
    assert sitting.disturbance_kind == DisturbanceKind.AWAY


@pytest.mark.django_db
@pytest.mark.parametrize("route", ROUTES)
@time_machine.travel(WITHIN_TIMEOUT, tick=False)
def test_a_return_within_the_timeout_leaves_the_sitting_open(
    ruled_course: RuledCourse, client: Client, route: str
) -> None:
    course, form, user, _record = ruled_course
    sitting = _last_touched_at_start(course, user, form)

    _route_response(client, course, route)

    sitting.refresh_from_db()
    assert sitting.disturbance_kind is None


@pytest.mark.django_db
@time_machine.travel(LATE, tick=False)
def test_a_sitting_last_touched_before_a_pause_began_stays_open(
    ruled_course: RuledCourse, client: Client
) -> None:
    course, form, user, record = ruled_course
    sitting = _last_touched_at_start(course, user, form)
    CoursePauseFactory(
        course_progress=record, started_at=STARTED_AT + timedelta(seconds=60)
    )

    _route_response(client, course, "view_course_item")

    sitting.refresh_from_db()
    assert sitting.completed_time is None


@pytest.mark.django_db
@time_machine.travel(LATE, tick=False)
def test_the_away_check_runs_before_the_route_stamps_the_return(
    ruled_course: RuledCourse, client: Client
) -> None:
    course, form, user, _record = ruled_course
    sitting = _last_touched_at_start(course, user, form)

    _route_response(client, course, "form_start")

    sitting.refresh_from_db()
    assert sitting.disturbed_at == AWAY_AT


@pytest.mark.django_db
def test_a_page_post_inside_a_time_limits_grace_window_is_saved_before_the_away_check(
    mock_site_context: object, client: Client
) -> None:
    user: User = UserFactory()
    form: Form = FormFactory(
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=70,
        presence_timeout_seconds=150,
        disturbance=Disturbance.AUTO_FAIL,
        time_limit_minutes=30,
    )
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(
        form_page=page, type="short_text", order=0, required=False
    )
    course = course_with_form(form)
    course_progress_record(course, user, created_at=STARTED_AT - timedelta(days=1))
    sitting = _last_touched_at_start(course, user, form)
    client.force_login(user)

    with time_machine.travel(STARTED_AT + timedelta(minutes=30, seconds=5), tick=False):
        client.post(
            reverse(
                "learner_interface:form_fill_page",
                kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
            ),
            {f"question_{question.pk}": "kept"},
        )

    sitting.refresh_from_db()
    assert (
        sitting.completion_reason,
        [a.text_answer for a in sitting.answers.all()],
    ) == (CompletionReason.TIME_EXPIRED, ["kept"])


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("kind", "wording"),
    [
        (DisturbanceKind.AWAY, "You were away from the quiz for more than"),
        (DisturbanceKind.AUTO_EXIT, "There was no activity on the quiz for"),
    ],
)
@time_machine.travel(LATE, tick=False)
def test_the_note_for_an_away_or_auto_exit_sitting_shows_the_duration_and_time(
    ruled_course: RuledCourse, client: Client, kind: DisturbanceKind, wording: str
) -> None:
    course, form, user, _record = ruled_course
    sitting = _last_touched_at_start(course, user, form)
    sitting.complete_disturbed(kind, AWAY_AT, Disturbance.AUTO_FAIL)

    content = _route_response(client, course, "course_form_complete").content.decode()

    assert (
        wording in content,
        "2 minutes 30 seconds" in content,
        'datetime="2026-03-02T10:02:30' in content,
    ) == (True, True, True)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "kind",
    [DisturbanceKind.LOGOUT, DisturbanceKind.AWAY, DisturbanceKind.AUTO_EXIT],
)
@time_machine.travel(LATE, tick=False)
def test_the_note_puts_its_full_stop_straight_after_the_time(
    ruled_course: RuledCourse, client: Client, kind: DisturbanceKind
) -> None:
    """A space used to follow the time, so the full stop read "13:10 ."."""
    course, form, user, _record = ruled_course
    sitting = _last_touched_at_start(course, user, form)
    sitting.complete_disturbed(kind, AWAY_AT, Disturbance.AUTO_FAIL)

    content = _route_response(client, course, "course_form_complete").content.decode()

    assert "</time>." in content


@pytest.mark.django_db
@time_machine.travel(LATE, tick=False)
def test_leaving_without_a_post_and_returning_after_the_timeout_lands_on_the_away_results(
    ruled_course: RuledCourse, client: Client
) -> None:
    course, form, user, _record = ruled_course
    _last_touched_at_start(course, user, form)

    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        ),
        follow=True,
    )

    assert FormProgress.objects.get().disturbance_kind == DisturbanceKind.AWAY
    assert response.redirect_chain[-1][0] == _results_url(course)


@pytest.mark.django_db
def test_returning_within_the_timeout_after_a_leave_and_save_leaves_the_sitting_open(
    ruled_course: RuledCourse, client: Client
) -> None:
    course, form, user, _record = ruled_course
    _last_touched_at_start(course, user, form)

    left_at = STARTED_AT + timedelta(seconds=100)
    with time_machine.travel(left_at, tick=False):
        client.post(
            _route_url(course, "form_save_and_exit"),
            {"page_number": "1"},
            follow=True,
        )
    with time_machine.travel(left_at + timedelta(seconds=140), tick=False):
        returned = client.get(_route_url(course, "view_course_item"))

    assert (returned.status_code, FormProgress.objects.get().disturbance_kind) == (
        200,
        None,
    )


@pytest.mark.django_db
def test_returning_after_the_timeout_following_a_leave_and_save_ends_the_sitting_disturbed(
    ruled_course: RuledCourse, client: Client
) -> None:
    """The start page a leave lands on keeps a clock, so the late return is
    caught by the presence check, which ends the sitting and exits the learner."""
    course, form, user, _record = ruled_course
    _last_touched_at_start(course, user, form)

    left_at = STARTED_AT + timedelta(seconds=100)
    with time_machine.travel(left_at, tick=False):
        client.post(
            _route_url(course, "form_save_and_exit"),
            {"page_number": "1"},
            follow=True,
        )
    with time_machine.travel(left_at + timedelta(seconds=170), tick=False):
        late = client.get(_route_url(course, "view_course_item"))

    assert (
        FormProgress.objects.get().disturbance_kind,
        late["Location"],
    ) == (DisturbanceKind.AUTO_EXIT, reverse("learner_interface:dashboard"))


def _route_url(course: Course, route: str) -> str:
    return reverse(
        f"learner_interface:{route}",
        kwargs={"course_slug": course.slug, "index": 1},
    )


def _start_page(client: Client, course: Course) -> str:
    return _route_response(client, course, "view_course_item").content.decode()


def _fill_page(client: Client, course: Course, user: User, form: Form) -> str:
    form_attempt(course, user, form)
    return _route_response(client, course, "form_fill_page").content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "fields",
    [
        {"disturbance": Disturbance.AUTO_FAIL},
        {"disturbance": Disturbance.AUTO_MARK},
        {"disturbance": Disturbance.NONE, "submit_on_exit": True},
    ],
)
def test_the_start_page_lists_the_timeout_under_a_rule(
    mock_site_context: object, client: Client, fields: dict[str, object]
) -> None:
    user = UserFactory()
    course = course_with_form(_ruled_quiz(**fields))
    register_user_for_course(course, user)
    client.force_login(user)

    content = _start_page(client, course)

    assert (
        'data-testid="quiz-setting-auto-exit"' in content,
        "After 2 minutes 30 seconds away" in content,
    ) == (
        True,
        True,
    )


@pytest.mark.django_db
def test_the_start_page_lists_no_auto_exit_without_a_rule(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    course = course_with_form(_ruled_quiz(presence_timeout_seconds=None))
    register_user_for_course(course, user)
    client.force_login(user)

    assert 'data-testid="quiz-setting-auto-exit"' not in _start_page(client, course)


@pytest.mark.django_db
def test_the_exit_dialog_says_how_long_the_learner_has_to_come_back(
    ruled_course: RuledCourse, client: Client
) -> None:
    course, form, user, _record = ruled_course

    content = _fill_page(client, course, user, form)

    assert (
        'data-testid="exit-disturbance-text"' in content,
        "2 minutes 30 seconds" in content,
    ) == (
        True,
        True,
    )


@pytest.mark.django_db
def test_the_exit_dialog_is_unchanged_without_a_rule(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = _ruled_quiz(presence_timeout_seconds=None)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    assert 'data-testid="exit-disturbance-text"' not in _fill_page(
        client, course, user, form
    )


@pytest.mark.django_db
def test_a_submit_on_exit_quiz_under_a_timeout_still_offers_leave_and_submit(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form = _ruled_quiz(disturbance=Disturbance.NONE, submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    content = _fill_page(client, course, user, form)

    assert (
        'data-testid="leave-and-submit-button"' in content,
        'data-testid="exit-disturbance-text"' in content,
    ) == (
        True,
        False,
    )


@pytest.mark.django_db
def test_opening_the_quiz_after_a_sign_out_lands_on_the_results_every_time(
    ruled_course: RuledCourse, client: Client
) -> None:
    """Opening the item showed the start page, with nothing to say why the
    attempt had ended, once the sign-out had already completed the sitting."""
    course, form, user, _record = ruled_course
    form_attempt(course, user, form).complete_disturbed(
        DisturbanceKind.LOGOUT, DISTURBED_AT, Disturbance.AUTO_FAIL
    )

    responses = [_route_response(client, course, "view_course_item") for _ in range(2)]

    assert [(r.status_code, r.headers.get("Location")) for r in responses] == [
        (302, _results_url(course))
    ] * 2


@pytest.mark.django_db
def test_opening_the_quiz_after_signing_out_mid_sitting_lands_on_its_failed_results(
    ruled_course: RuledCourse, client: Client
) -> None:
    course, form, user, _record = ruled_course
    sitting = form_attempt(course, user, form)
    client.post(reverse("account_logout"))
    client.force_login(user)

    response = _route_response(client, course, "view_course_item")

    sitting.refresh_from_db()
    assert (response.status_code, response.headers.get("Location")) == (
        302,
        _results_url(course),
    )
    assert sitting.completion_reason == CompletionReason.DISTURBED_FAIL


@pytest.mark.django_db
def test_opening_the_quiz_with_an_ordinary_finished_sitting_shows_the_start_page(
    ruled_course: RuledCourse, client: Client
) -> None:
    course, form, user, _record = ruled_course
    form_attempt(course, user, form, completed_time=DISTURBED_AT)

    response = _route_response(client, course, "view_course_item")

    assert response.status_code == 200


@pytest.mark.django_db
def test_opening_the_quiz_with_a_sitting_open_after_a_disturbed_one_shows_the_start_page(
    ruled_course: RuledCourse, client: Client
) -> None:
    course, form, user, _record = ruled_course
    form_attempt(course, user, form).complete_disturbed(
        DisturbanceKind.LOGOUT, DISTURBED_AT, Disturbance.AUTO_FAIL
    )
    form_attempt(course, user, form)

    response = _route_response(client, course, "view_course_item")

    assert response.status_code == 200

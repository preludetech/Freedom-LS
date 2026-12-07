"""The ping a page sends while the learner interacts."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from unittest.mock import patch

import pytest
import time_machine

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.content_engine.models.courses import CourseVisibility
from freedom_ls.deadlines.factories import (
    CourseDeadlineConfigFactory,
    CoursePauseFactory,
)
from freedom_ls.form_engine.enums import FormStrategy
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    LastInteractionFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import (
    AutoExit,
    AutoExitTrigger,
    CourseFormAttempt,
    LastInteraction,
    TopicProgress,
)
from freedom_ls.learner_progress.tests.helpers import course_progress_record

NOW = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)


def _setup(**topic_fields: object):
    course = CourseFactory()
    placement = course.items.create(child=TopicFactory(**topic_fields), order=0)
    user = UserFactory()
    record = course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    return course, placement, user, record, client


def _url(course: Course, index: int = 1) -> str:
    return reverse(
        "learner_interface:record_presence_interaction",
        kwargs={"course_slug": course.slug, "index": index},
    )


def _stamp(user: object) -> LastInteraction | None:
    return LastInteraction._base_manager.filter(user=user).first()


@pytest.mark.django_db
def test_a_ping_stamps_the_time_and_the_snapshot(mock_site_context) -> None:
    course, placement, user, record, client = _setup(presence_timeout_seconds=150)

    with time_machine.travel(NOW, tick=False):
        response = client.post(_url(course))

    stamp = _stamp(user)
    assert response.json() == {"seconds_left": 150, "learning_seconds_left": None}
    assert stamp is not None
    assert (stamp.last_interaction_at, stamp.collection_item_id) == (NOW, placement.pk)
    assert (stamp.course_progress_id, stamp.timeout_seconds) == (record.pk, 150)


@pytest.mark.django_db
def test_a_ping_inside_the_write_gap_writes_nothing(mock_site_context) -> None:
    course, _, user, _, client = _setup(presence_timeout_seconds=150)
    with time_machine.travel(NOW, tick=False):
        client.post(_url(course))

    with time_machine.travel(NOW + timedelta(seconds=4), tick=False):
        client.post(_url(course))

    stamp = _stamp(user)
    assert stamp is not None
    assert stamp.last_interaction_at == NOW


@pytest.mark.django_db
def test_a_ping_after_the_write_gap_moves_the_stamp(mock_site_context) -> None:
    course, _, user, _, client = _setup(presence_timeout_seconds=150)
    with time_machine.travel(NOW, tick=False):
        client.post(_url(course))

    with time_machine.travel(NOW + timedelta(seconds=6), tick=False):
        client.post(_url(course))

    stamp = _stamp(user)
    assert stamp is not None
    assert stamp.last_interaction_at == NOW + timedelta(seconds=6)


@pytest.mark.django_db
def test_a_ping_for_a_placement_without_a_rule_answers_null(mock_site_context) -> None:
    course, _, user, _, client = _setup()

    response = client.post(_url(course))

    assert response.json() == {"seconds_left": None, "learning_seconds_left": None}
    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_ping_while_paused_answers_null(mock_site_context) -> None:
    course, _, user, record, client = _setup(presence_timeout_seconds=150)
    CoursePauseFactory(course_progress=record)

    response = client.post(_url(course))

    assert response.json() == {"seconds_left": None, "learning_seconds_left": None}
    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_ping_for_an_index_out_of_range_is_not_found(mock_site_context) -> None:
    course, *_, client = _setup(presence_timeout_seconds=150)

    assert client.post(_url(course, 9)).status_code == 404


@pytest.mark.django_db
def test_a_ping_for_a_course_hidden_from_the_learner_is_not_found(
    mock_site_context,
) -> None:
    course = CourseFactory(visibility=CourseVisibility.HIDDEN)
    course.items.create(child=TopicFactory(presence_timeout_seconds=150), order=0)
    client = Client()
    client.force_login(UserFactory())

    assert client.post(_url(course)).status_code == 404


@pytest.mark.django_db
def test_a_get_ping_is_not_allowed(mock_site_context) -> None:
    course, *_, client = _setup(presence_timeout_seconds=150)

    assert client.get(_url(course)).status_code == 405


@pytest.mark.django_db
def test_an_anonymous_ping_redirects_to_login(mock_site_context) -> None:
    course = CourseFactory()
    course.items.create(child=TopicFactory(presence_timeout_seconds=150), order=0)

    response = Client().post(_url(course))

    assert response.status_code == 302
    assert "login" in response["Location"]


@pytest.mark.django_db
def test_a_ping_moves_no_progress_timestamp(mock_site_context) -> None:
    course, _, _, record, client = _setup(presence_timeout_seconds=150)
    updated_at = record.updated_at

    client.post(_url(course))

    record.refresh_from_db()
    assert record.updated_at == updated_at


@pytest.mark.django_db
def test_a_ping_after_the_record_lapsed_exits_instead_of_stamping(
    mock_site_context,
) -> None:
    course, placement, user, record, client = _setup(presence_timeout_seconds=150)
    LastInteractionFactory(
        user=user,
        last_interaction_at=NOW,
        course_progress=record,
        collection_item=placement,
        timeout_seconds=150,
        warning_seconds=60,
        exit=PresenceExit.DASHBOARD,
    )

    with time_machine.travel(NOW + timedelta(seconds=180), tick=False):
        response = client.post(_url(course))

    stamp = _stamp(user)
    assert response.json() == {"redirect": reverse("learner_interface:dashboard")}
    assert AutoExit.objects.get().trigger == AutoExitTrigger.SERVER_CHECK
    assert stamp is not None
    assert stamp.timeout_seconds is None


def _open_attempt(placement, record) -> CourseFormAttempt:
    attempt: CourseFormAttempt = CourseFormAttemptFactory(
        course_progress=record, collection_item=placement, form=placement.child
    )
    return attempt


@pytest.mark.django_db
def test_a_ping_stamps_the_open_course_form_attempt_without_moving_its_saved_times(
    mock_site_context,
) -> None:
    course = CourseFactory()
    placement = course.items.create(
        child=FormFactory(strategy=FormStrategy.QUIZ, presence_timeout_seconds=150),
        order=0,
    )
    user = UserFactory()
    record = course_progress_record(course, user)
    attempt = _open_attempt(placement, record)
    client = Client()
    client.force_login(user)
    updated_at = attempt.updated_at
    last_updated_time = attempt.form_progress.last_updated_time

    with time_machine.travel(NOW, tick=False):
        client.post(_url(course))

    attempt.refresh_from_db()
    assert (attempt.last_interaction_at, attempt.presence_timeout_seconds) == (
        NOW,
        150,
    )
    assert attempt.updated_at == updated_at
    assert attempt.form_progress.last_updated_time == last_updated_time


@pytest.mark.django_db
def test_a_ping_inside_the_write_gap_leaves_the_course_form_attempt_stamp_alone(
    mock_site_context,
) -> None:
    course = CourseFactory()
    placement = course.items.create(
        child=FormFactory(strategy=FormStrategy.QUIZ, presence_timeout_seconds=150),
        order=0,
    )
    user = UserFactory()
    attempt = _open_attempt(placement, course_progress_record(course, user))
    client = Client()
    client.force_login(user)
    with time_machine.travel(NOW, tick=False):
        client.post(_url(course))

    with time_machine.travel(NOW + timedelta(seconds=4), tick=False):
        client.post(_url(course))

    attempt.refresh_from_db()
    assert attempt.last_interaction_at == NOW


def _recording_setup(
    minutes: int | None = 10,
    *,
    registered_at: datetime | None = None,
    **course_fields: object,
):
    """A topic with a minimum (or none) in a course holding a recording topic, and
    its progress row."""
    course = CourseFactory(**course_fields)
    placement = course.items.create(
        child=TopicFactory(minimum_learning_minutes=minutes), order=0
    )
    if minutes is None:
        course.items.create(child=TopicFactory(minimum_learning_minutes=1), order=1)
    user = UserFactory()
    record = (
        course_progress_record(course, user)
        if registered_at is None
        else course_progress_record(course, user, created_at=registered_at)
    )
    row = TopicProgressFactory(
        course_progress=record,
        collection_item=placement,
        topic=placement.child,
        learning_seconds=None,
    )
    client = Client()
    client.force_login(user)
    return course, placement, user, record, row, client


@pytest.mark.django_db
def test_a_ping_on_a_recording_topic_reports_the_learning_time_left(
    mock_site_context,
) -> None:
    course, _, _, _, _, client = _recording_setup()
    with time_machine.travel(NOW, tick=False):
        client.post(_url(course))

    with time_machine.travel(NOW + timedelta(seconds=30), tick=False):
        response = client.post(_url(course))

    assert response.json() == {"seconds_left": None, "learning_seconds_left": 570}


@pytest.mark.django_db
def test_a_ping_reports_zero_when_the_minimum_is_met(mock_site_context) -> None:
    course, _, _, _, row, client = _recording_setup(minutes=1)
    TopicProgress.objects.filter(pk=row.pk).update(learning_seconds=60)

    with time_machine.travel(NOW, tick=False):
        response = client.post(_url(course))

    assert response.json()["learning_seconds_left"] == 0


@pytest.mark.django_db
def test_a_ping_on_a_recording_topic_without_a_minimum_credits_and_reports_null(
    mock_site_context,
) -> None:
    course, _, _, _, row, client = _recording_setup(minutes=None)
    with time_machine.travel(NOW, tick=False):
        client.post(_url(course))

    with time_machine.travel(NOW + timedelta(seconds=30), tick=False):
        response = client.post(_url(course))

    row.refresh_from_db()
    assert (response.json()["learning_seconds_left"], row.learning_seconds) == (
        None,
        30,
    )


@pytest.mark.django_db
def test_a_skipped_ping_reports_the_time_left_less_the_uncredited_gap(
    mock_site_context,
) -> None:
    course, _, _, _, row, client = _recording_setup()
    with time_machine.travel(NOW, tick=False):
        client.post(_url(course))

    with time_machine.travel(NOW + timedelta(seconds=4), tick=False):
        response = client.post(_url(course))

    row.refresh_from_db()
    assert (response.json()["learning_seconds_left"], row.learning_seconds) == (
        596,
        None,
    )


@pytest.mark.django_db
def test_a_check_when_the_count_reaches_zero_is_not_an_interaction(
    mock_site_context,
) -> None:
    course, _, _, _, row, client = _recording_setup()
    with time_machine.travel(NOW, tick=False):
        client.post(_url(course))

    with time_machine.travel(NOW + timedelta(seconds=120), tick=False):
        check = client.post(f"{_url(course)}?check=1")

    with time_machine.travel(NOW + timedelta(seconds=400), tick=False):
        client.post(_url(course))

    row.refresh_from_db()
    assert check.json()["learning_seconds_left"] == 480
    # An idle learner earns one capped gap, not a second window opened by the check.
    assert row.learning_seconds == 150


@pytest.mark.django_db
def test_a_ping_on_a_non_recording_page_reports_both_null(mock_site_context) -> None:
    course, *_, client = _setup()

    response = client.post(_url(course))

    assert response.json() == {"seconds_left": None, "learning_seconds_left": None}


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 9, 1, 10, 0, tzinfo=UTC), tick=False)
def test_a_ping_after_course_access_ended_credits_nothing(mock_site_context) -> None:
    registered = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    course, placement, user, record, row, client = _recording_setup(
        registered_at=registered, time_limit_days=30
    )
    CourseDeadlineConfigFactory(course=course, end_course_access="on")
    LastInteractionFactory(
        user=user,
        last_interaction_at=datetime(2026, 9, 1, 9, 59, 30, tzinfo=UTC),
        course_progress=record,
        collection_item=placement,
        timeout_seconds=None,
        warning_seconds=None,
        exit=None,
    )

    response = client.post(_url(course))

    row.refresh_from_db()
    assert (response.json()["learning_seconds_left"], row.learning_seconds) == (
        None,
        None,
    )


@pytest.mark.django_db
def test_a_ping_on_a_closed_placement_credits_nothing(mock_site_context) -> None:
    course, placement, _, _, row, client = _recording_setup()
    CourseDeadlineConfigFactory(course=course, close_items="on")
    placement.due_date = date(2020, 1, 10)
    placement.save()
    with time_machine.travel(NOW, tick=False):
        client.post(_url(course))

    with time_machine.travel(NOW + timedelta(seconds=30), tick=False):
        response = client.post(_url(course))

    row.refresh_from_db()
    assert (response.json()["learning_seconds_left"], row.learning_seconds) == (
        None,
        None,
    )


@pytest.mark.django_db
def test_a_ping_costs_a_bounded_number_of_queries(
    mock_site_context, django_assert_max_num_queries
) -> None:
    course, _, _, _, _, client = _recording_setup()
    client.post(_url(course))

    with django_assert_max_num_queries(45):
        client.post(_url(course))


@pytest.mark.django_db
def test_a_ping_on_a_page_that_records_nothing_resolves_no_deadlines(
    mock_site_context: object,
) -> None:
    course, *_, client = _setup(presence_timeout_seconds=150)

    with patch(
        "freedom_ls.learner_interface.views.course_deadlines"
    ) as course_deadlines:
        client.post(_url(course))

    course_deadlines.assert_not_called()

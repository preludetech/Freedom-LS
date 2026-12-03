"""The ping a page sends while the learner interacts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
import time_machine

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.content_engine.models.courses import CourseVisibility
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.learner_progress.factories import LastInteractionFactory
from freedom_ls.learner_progress.models import (
    AutoExit,
    AutoExitTrigger,
    LastInteraction,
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
    course, placement, user, record, client = _setup(presence_interval_seconds=150)

    with time_machine.travel(NOW, tick=False):
        response = client.post(_url(course))

    stamp = _stamp(user)
    assert response.json() == {"seconds_left": 150}
    assert stamp is not None
    assert (stamp.last_interaction_at, stamp.collection_item_id) == (NOW, placement.pk)
    assert (stamp.course_progress_id, stamp.interval_seconds) == (record.pk, 150)


@pytest.mark.django_db
def test_a_ping_inside_the_write_gap_writes_nothing(mock_site_context) -> None:
    course, _, user, _, client = _setup(presence_interval_seconds=150)
    with time_machine.travel(NOW, tick=False):
        client.post(_url(course))

    with time_machine.travel(NOW + timedelta(seconds=4), tick=False):
        client.post(_url(course))

    stamp = _stamp(user)
    assert stamp is not None
    assert stamp.last_interaction_at == NOW


@pytest.mark.django_db
def test_a_ping_after_the_write_gap_moves_the_stamp(mock_site_context) -> None:
    course, _, user, _, client = _setup(presence_interval_seconds=150)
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

    assert response.json() == {"seconds_left": None}
    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_ping_while_paused_answers_null(mock_site_context) -> None:
    course, _, user, record, client = _setup(presence_interval_seconds=150)
    CoursePauseFactory(course_progress=record)

    response = client.post(_url(course))

    assert response.json() == {"seconds_left": None}
    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_ping_for_an_index_out_of_range_is_not_found(mock_site_context) -> None:
    course, *_, client = _setup(presence_interval_seconds=150)

    assert client.post(_url(course, 9)).status_code == 404


@pytest.mark.django_db
def test_a_ping_for_a_course_hidden_from_the_learner_is_not_found(
    mock_site_context,
) -> None:
    course = CourseFactory(visibility=CourseVisibility.HIDDEN)
    course.items.create(child=TopicFactory(presence_interval_seconds=150), order=0)
    client = Client()
    client.force_login(UserFactory())

    assert client.post(_url(course)).status_code == 404


@pytest.mark.django_db
def test_a_get_ping_is_not_allowed(mock_site_context) -> None:
    course, *_, client = _setup(presence_interval_seconds=150)

    assert client.get(_url(course)).status_code == 405


@pytest.mark.django_db
def test_an_anonymous_ping_redirects_to_login(mock_site_context) -> None:
    course = CourseFactory()
    course.items.create(child=TopicFactory(presence_interval_seconds=150), order=0)

    response = Client().post(_url(course))

    assert response.status_code == 302
    assert "login" in response["Location"]


@pytest.mark.django_db
def test_a_ping_moves_no_progress_timestamp(mock_site_context) -> None:
    course, _, _, record, client = _setup(presence_interval_seconds=150)
    updated_at = record.updated_at

    client.post(_url(course))

    record.refresh_from_db()
    assert record.updated_at == updated_at


@pytest.mark.django_db
def test_a_ping_after_the_record_lapsed_exits_instead_of_stamping(
    mock_site_context,
) -> None:
    course, placement, user, record, client = _setup(presence_interval_seconds=150)
    LastInteractionFactory(
        user=user,
        last_interaction_at=NOW,
        course_progress=record,
        collection_item=placement,
        interval_seconds=150,
        warning_seconds=60,
        exit=PresenceExit.DASHBOARD,
    )

    with time_machine.travel(NOW + timedelta(seconds=180), tick=False):
        response = client.post(_url(course))

    stamp = _stamp(user)
    assert response.json() == {"redirect": reverse("learner_interface:dashboard")}
    assert AutoExit.objects.get().trigger == AutoExitTrigger.SERVER_CHECK
    assert stamp is not None
    assert stamp.interval_seconds is None

"""Tests for freedom_ls.learner_interface.player_state."""

from __future__ import annotations

import json

import pytest

from django.http import HttpRequest
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone

from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_interface.player_state import (
    PLAYER_STATE_HEADER,
    player_state,
    player_state_headers,
    step_from_index,
)
from freedom_ls.learner_interface.utils import OutlineMode
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress


def _item_url(course: Course, index: int) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": index},
    )


def _boosted_request(
    course: Course,
    record: CourseProgress,
    left: int,
    method: str = "GET",
    **overrides: str,
) -> HttpRequest:
    headers = {
        "HX-Request": "true",
        "HX-Current-URL": f"http://testserver{_item_url(course, left)}",
        PLAYER_STATE_HEADER: player_state(course, record, OutlineMode.FULL),
    }
    headers.update(overrides)
    return RequestFactory().generic(method, _item_url(course, 2), headers=headers)


@pytest.fixture
def course_and_record(mock_site_context) -> tuple[Course, CourseProgress]:
    course: Course = CourseFactory()
    record: CourseProgress = CourseProgressFactory(course=course)
    return course, record


@pytest.mark.django_db
def test_player_state_names_the_record_and_the_outline_mode(course_and_record):
    course, record = course_and_record

    full = player_state(course, record, OutlineMode.FULL)
    paused = player_state(course, record, OutlineMode.PAUSED)

    assert full.startswith(f"{record.pk}:full:")
    assert paused.startswith(f"{record.pk}:paused:")


def _full_state(record: CourseProgress) -> str:
    """The state a new request computes, from a course loaded afresh."""
    course = Course.objects.get(pk=record.course_id)
    return player_state(course, record, OutlineMode.FULL)


@pytest.mark.django_db
def test_player_state_changes_when_an_item_is_added(course_and_record):
    course, record = course_and_record
    before = _full_state(record)

    course.items.create(child=TopicFactory(), order=0)

    assert _full_state(record) != before


@pytest.mark.django_db
def test_player_state_changes_when_an_item_is_retired(course_and_record):
    course, record = course_and_record
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    before = _full_state(record)

    topic.retired_at = timezone.now()
    topic.save()

    assert _full_state(record) != before


@pytest.mark.django_db
def test_player_state_changes_when_an_item_moves_into_a_part(course_and_record):
    course, record = course_and_record
    part = CoursePartFactory()
    topic = TopicFactory()
    course.items.create(child=part, order=0)
    placement = course.items.create(child=topic, order=1)
    before = _full_state(record)

    placement.delete()
    part.items.create(child=topic, order=0)

    assert _full_state(record) != before


@pytest.mark.django_db
def test_player_state_headers_is_json_carrying_the_player_state(course_and_record):
    course, record = course_and_record

    assert json.loads(player_state_headers(course, record, OutlineMode.ENDED)) == {
        PLAYER_STATE_HEADER: player_state(course, record, OutlineMode.ENDED)
    }


@pytest.mark.django_db
def test_step_from_index_returns_the_left_index_for_a_matching_boosted_step(
    course_and_record,
):
    course, record = course_and_record
    request = _boosted_request(course, record, left=1)

    assert step_from_index(request, course, 2, record, OutlineMode.FULL) == 1


@pytest.mark.django_db
def test_step_from_index_is_none_for_a_non_get_request(course_and_record):
    course, record = course_and_record
    request = _boosted_request(course, record, left=1, method="POST")

    assert step_from_index(request, course, 2, record, OutlineMode.FULL) is None


@pytest.mark.django_db
def test_step_from_index_is_none_without_the_htmx_header(course_and_record):
    course, record = course_and_record
    request = _boosted_request(course, record, left=1, **{"HX-Request": "false"})

    assert step_from_index(request, course, 2, record, OutlineMode.FULL) is None


@pytest.mark.django_db
def test_step_from_index_is_none_for_a_history_restore(course_and_record):
    course, record = course_and_record
    request = _boosted_request(
        course, record, left=1, **{"HX-History-Restore-Request": "true"}
    )

    assert step_from_index(request, course, 2, record, OutlineMode.FULL) is None


@pytest.mark.django_db
def test_step_from_index_is_none_without_a_course_progress_record(course_and_record):
    course, record = course_and_record
    request = _boosted_request(course, record, left=1)

    assert step_from_index(request, course, 2, None, OutlineMode.FULL) is None


@pytest.mark.django_db
def test_step_from_index_is_none_when_the_state_header_is_stale(course_and_record):
    course, record = course_and_record
    request = _boosted_request(course, record, left=1)

    assert step_from_index(request, course, 2, record, OutlineMode.PAUSED) is None


@pytest.mark.django_db
def test_step_from_index_is_none_when_the_current_url_does_not_resolve(
    course_and_record,
):
    course, record = course_and_record
    request = _boosted_request(
        course, record, left=1, **{"HX-Current-URL": "http://testserver/no/such/page/"}
    )

    assert step_from_index(request, course, 2, record, OutlineMode.FULL) is None


@pytest.mark.django_db
def test_step_from_index_is_none_when_the_current_url_is_another_view(
    course_and_record,
):
    course, record = course_and_record
    request = _boosted_request(
        course,
        record,
        left=1,
        **{
            "HX-Current-URL": "http://testserver"
            + reverse("learner_interface:dashboard")
        },
    )

    assert step_from_index(request, course, 2, record, OutlineMode.FULL) is None


@pytest.mark.django_db
def test_step_from_index_is_none_when_the_current_url_is_another_course(
    course_and_record,
):
    course, record = course_and_record
    other = CourseFactory()
    request = _boosted_request(
        course,
        record,
        left=1,
        **{"HX-Current-URL": "http://testserver" + _item_url(other, 1)},
    )

    assert step_from_index(request, course, 2, record, OutlineMode.FULL) is None


@pytest.mark.django_db
def test_step_from_index_is_none_when_the_step_does_not_move(course_and_record):
    course, record = course_and_record
    request = _boosted_request(course, record, left=2)

    assert step_from_index(request, course, 2, record, OutlineMode.FULL) is None

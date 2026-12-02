"""The presence rule a placement resolves to and the words that describe it."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from django.test import RequestFactory

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.learner_interface.presence import (
    PresenceRule,
    enforced_presence_rule,
    is_navigation,
    presence_duration_text,
    record_interaction,
    resolve_presence_rule,
)
from freedom_ls.learner_progress.factories import (
    LastInteractionFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import LastInteraction
from freedom_ls.learner_progress.tests.helpers import course_progress_record


def _placement(**topic_fields: object):
    course = CourseFactory()
    placement = course.items.create(child=TopicFactory(**topic_fields), order=0)
    return course, placement


def _part_with_topic(part_fields: dict[str, object], **topic_fields: object):
    """A course holding one part that holds one topic; returns the course, the part and
    the topic's placement."""
    course = CourseFactory()
    part = CoursePartFactory(**part_fields)
    course.items.create(child=part, order=0)
    placement = part.items.create(child=TopicFactory(**topic_fields), order=0)
    return course, part, placement


@pytest.mark.django_db
def test_a_topic_with_its_own_rule_resolves_to_it(mock_site_context) -> None:
    course, placement = _placement(
        presence_interval_seconds=150,
        presence_warning_seconds=30,
        presence_exit=PresenceExit.LOGOUT,
    )

    assert resolve_presence_rule(course, placement) == PresenceRule(
        interval_seconds=150, warning_seconds=30, exit=PresenceExit.LOGOUT
    )


@pytest.mark.django_db
def test_the_warning_and_exit_default_when_the_topic_gives_none(
    mock_site_context,
) -> None:
    course, placement = _placement(presence_interval_seconds=150)

    assert resolve_presence_rule(course, placement) == PresenceRule(
        interval_seconds=150, warning_seconds=60, exit=PresenceExit.DASHBOARD
    )


@pytest.mark.django_db
@pytest.mark.parametrize("interval", [None, 0])
def test_a_topic_with_no_interval_has_no_rule(mock_site_context, interval) -> None:
    course, placement = _placement(presence_interval_seconds=interval)

    assert resolve_presence_rule(course, placement) is None


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("paused", "closed"), [(True, False), (False, True), (True, True)]
)
def test_a_paused_or_closed_page_enforces_no_rule(
    mock_site_context, paused, closed
) -> None:
    course, placement = _placement(presence_interval_seconds=150)

    assert (
        enforced_presence_rule(course, placement, paused=paused, closed=closed) is None
    )


@pytest.mark.django_db
def test_an_open_page_enforces_its_rule(mock_site_context) -> None:
    course, placement = _placement(presence_interval_seconds=150)

    rule = enforced_presence_rule(course, placement, paused=False, closed=False)

    assert rule is not None
    assert rule.interval_seconds == 150


@pytest.mark.django_db
def test_a_part_rule_reaches_a_child_with_none(mock_site_context) -> None:
    course, _, placement = _part_with_topic(
        {
            "presence_interval_seconds": 300,
            "presence_warning_seconds": 40,
            "presence_exit": PresenceExit.LOGOUT,
        }
    )

    assert resolve_presence_rule(course, placement) == PresenceRule(
        interval_seconds=300, warning_seconds=40, exit=PresenceExit.LOGOUT
    )


@pytest.mark.django_db
def test_a_part_rule_reaches_a_form(mock_site_context) -> None:
    course = CourseFactory()
    part = CoursePartFactory(presence_interval_seconds=300)
    course.items.create(child=part, order=0)
    placement = part.items.create(child=FormFactory(), order=0)

    rule = resolve_presence_rule(course, placement)

    assert rule is not None
    assert rule.interval_seconds == 300


@pytest.mark.django_db
def test_a_child_with_zero_turns_off_an_enforced_part(mock_site_context) -> None:
    course, _, placement = _part_with_topic(
        {"presence_interval_seconds": 300}, presence_interval_seconds=0
    )

    assert resolve_presence_rule(course, placement) is None


@pytest.mark.django_db
def test_a_child_rule_replaces_the_part_rule_whole(mock_site_context) -> None:
    course, _, placement = _part_with_topic(
        {
            "presence_interval_seconds": 300,
            "presence_warning_seconds": 40,
            "presence_exit": PresenceExit.LOGOUT,
        },
        presence_interval_seconds=120,
    )

    assert resolve_presence_rule(course, placement) == PresenceRule(
        interval_seconds=120, warning_seconds=60, exit=PresenceExit.DASHBOARD
    )


@pytest.mark.django_db
def test_a_topic_placed_in_two_parts_resolves_per_placement(mock_site_context) -> None:
    course = CourseFactory()
    topic = TopicFactory()
    enforced_part = CoursePartFactory(presence_interval_seconds=300)
    plain_part = CoursePartFactory()
    course.items.create(child=enforced_part, order=0)
    course.items.create(child=plain_part, order=1)
    enforced_placement = enforced_part.items.create(child=topic, order=0)
    plain_placement = plain_part.items.create(child=topic, order=0)

    assert resolve_presence_rule(course, enforced_placement) is not None
    assert resolve_presence_rule(course, plain_placement) is None


@pytest.mark.django_db
def test_a_top_level_child_has_no_part_to_inherit_from(mock_site_context) -> None:
    course, placement = _placement()
    course.items.create(child=CoursePartFactory(presence_interval_seconds=300), order=1)

    assert resolve_presence_rule(course, placement) is None


@pytest.mark.django_db
def test_a_second_resolution_reads_the_memoized_collection_walk(
    mock_site_context, django_assert_max_num_queries
) -> None:
    course, _, placement = _part_with_topic({"presence_interval_seconds": 300})
    course = Course.objects.get(pk=course.pk)
    resolve_presence_rule(course, placement)

    with django_assert_max_num_queries(0):
        resolve_presence_rule(course, placement)


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (1, "1 second"),
        (45, "45 seconds"),
        (60, "1 minute"),
        (120, "2 minutes"),
        (61, "1 minute 1 second"),
        (150, "2 minutes 30 seconds"),
    ],
)
def test_presence_duration_text(seconds: int, text: str) -> None:
    assert presence_duration_text(seconds) == text


NOW = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)


def _snapshot(**topic_fields: object):
    course, placement = _placement(**topic_fields)
    user = UserFactory()
    record = course_progress_record(course, user)
    rule = PresenceRule(300, 60, PresenceExit.DASHBOARD)
    return user, placement, (record, placement, rule)


@pytest.mark.django_db
def test_record_interaction_creates_a_row_on_the_context_site(
    mock_site_context,
) -> None:
    user, placement, snapshot = _snapshot()

    previous = record_interaction(user, NOW, snapshot)

    row = LastInteraction._base_manager.get(user=user)
    assert previous is None
    assert row.site_id == mock_site_context.pk
    assert (row.last_interaction_at, row.collection_item, row.interval_seconds) == (
        NOW,
        placement,
        300,
    )
    assert (row.warning_seconds, row.exit) == (60, PresenceExit.DASHBOARD)


@pytest.mark.django_db
def test_record_interaction_updates_in_place_and_returns_the_previous_stamp(
    mock_site_context,
) -> None:
    user, _, snapshot = _snapshot()
    earlier = NOW - timedelta(minutes=2)
    before = LastInteractionFactory(user=user, last_interaction_at=earlier)

    previous = record_interaction(user, NOW, snapshot)

    assert previous == (None, earlier)
    assert LastInteraction._base_manager.filter(user=user).count() == 1
    before.refresh_from_db()
    assert before.last_interaction_at == NOW


@pytest.mark.django_db
def test_record_interaction_without_a_snapshot_clears_the_rule(
    mock_site_context,
) -> None:
    user, _, snapshot = _snapshot()
    record_interaction(user, NOW, snapshot)

    record_interaction(user, NOW + timedelta(minutes=1), None)

    row = LastInteraction._base_manager.get(user=user)
    assert (row.interval_seconds, row.collection_item, row.exit) == (None, None, None)


@pytest.mark.django_db
def test_record_interaction_inside_the_skip_window_writes_nothing(
    mock_site_context,
) -> None:
    user, _, snapshot = _snapshot()
    record_interaction(user, NOW, snapshot)

    record_interaction(
        user, NOW + timedelta(seconds=4), snapshot, skip_within=timedelta(seconds=5)
    )

    assert LastInteraction._base_manager.get(user=user).last_interaction_at == NOW


@pytest.mark.django_db
def test_record_interaction_moves_no_progress_timestamp(mock_site_context) -> None:
    user, placement, (record, _, rule) = _snapshot()
    topic_progress = TopicProgressFactory(
        course_progress=record, collection_item=placement, topic=placement.child
    )
    record.refresh_from_db()
    updated_at, accessed = record.updated_at, topic_progress.last_accessed_time

    record_interaction(user, NOW, (record, placement, rule))

    record.refresh_from_db()
    topic_progress.refresh_from_db()
    assert record.updated_at == updated_at
    assert topic_progress.last_accessed_time == accessed


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"HTTP_HX_BOOSTED": "true", "HTTP_HX_REQUEST": "true"}, True),
        ({"HTTP_SEC_FETCH_MODE": "navigate", "HTTP_SEC_FETCH_DEST": "document"}, True),
        ({"HTTP_SEC_FETCH_MODE": "navigate"}, True),
        ({}, True),
        ({"HTTP_SEC_FETCH_MODE": "navigate", "HTTP_SEC_FETCH_DEST": "iframe"}, False),
        ({"HTTP_SEC_FETCH_MODE": "cors"}, False),
        ({"HTTP_HX_REQUEST": "true"}, False),
    ],
)
def test_is_navigation(headers: dict[str, str], expected: bool) -> None:
    request = RequestFactory().get("/", **headers)

    assert is_navigation(request) is expected

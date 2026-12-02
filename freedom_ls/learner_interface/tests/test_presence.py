"""The presence rule a placement resolves to and the words that describe it."""

from __future__ import annotations

import pytest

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
    presence_duration_text,
    resolve_presence_rule,
)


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

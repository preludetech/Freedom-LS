"""The presence rule a placement resolves to and the words that describe it."""

from __future__ import annotations

import pytest

from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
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

"""A topic's minimum learning time: the page says what is left and Next refuses until it is met."""

from __future__ import annotations

import re
from datetime import UTC, datetime

import lxml.html
import pytest
import time_machine

from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.learner_progress.factories import TopicProgressFactory
from freedom_ls.learner_progress.models import TopicProgress
from freedom_ls.learner_progress.tests.helpers import course_progress_record


def _item_url(course, index: int) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": index},
    )


def _learner_on_timed_topic(*, spent: int | None, **topic_fields: object):
    """A course of a topic with a one-minute minimum then a plain topic, and a learner
    whose row on the first holds `spent` seconds (no row when `spent` is -1)."""
    course = CourseFactory()
    first = TopicFactory(minimum_learning_minutes=1, **topic_fields)
    course.items.create(child=first, order=0)
    course.items.create(child=TopicFactory(), order=1)
    user = UserFactory()
    record = course_progress_record(course, user)
    row = TopicProgressFactory(
        course_progress=record,
        collection_item=collection_item_for(course, first),
        topic=first,
        learning_seconds=spent,
    )
    client = Client()
    client.force_login(user)
    return course, record, row, client


@pytest.mark.django_db
def test_next_with_a_shortfall_leaves_the_topic_incomplete(mock_site_context) -> None:
    course, _, row, client = _learner_on_timed_topic(spent=20)

    client.post(_item_url(course, 1), {"mark_complete": ""})

    row.refresh_from_db()
    assert row.complete_time is None


@pytest.mark.django_db
def test_next_with_a_shortfall_redirects_to_the_same_placement(
    mock_site_context,
) -> None:
    course, _, _, client = _learner_on_timed_topic(spent=20)

    response = client.post(_item_url(course, 1), {"mark_complete": ""})

    assert response.status_code == 302
    assert response.url == _item_url(course, 1)


@pytest.mark.django_db
def test_next_with_a_shortfall_leaves_the_next_placement_blocked(
    mock_site_context,
) -> None:
    course, _, _, client = _learner_on_timed_topic(spent=20)
    client.post(_item_url(course, 1), {"mark_complete": ""})

    response = client.get(_item_url(course, 2))

    assert response.status_code == 302
    assert response.url != _item_url(course, 2)


@pytest.mark.django_db
def test_a_forged_completion_post_with_the_button_disabled_is_refused(
    mock_site_context,
) -> None:
    course, _, row, client = _learner_on_timed_topic(spent=None)
    page = client.get(_item_url(course, 1))
    assert b'id="learning-time-next"' in page.content

    response = client.post(_item_url(course, 1), {"mark_complete": "forged"})

    row.refresh_from_db()
    assert (response.status_code, row.complete_time) == (302, None)


@pytest.mark.django_db
def test_next_with_the_minimum_met_completes_the_topic(mock_site_context) -> None:
    course, _, row, client = _learner_on_timed_topic(spent=60)

    response = client.post(_item_url(course, 1), {"mark_complete": ""})

    row.refresh_from_db()
    assert row.complete_time is not None
    assert response.url == _item_url(course, 2)


@pytest.mark.django_db
def test_a_completed_topic_with_a_null_counter_shows_no_reason_and_next_works(
    mock_site_context,
) -> None:
    course, _, row, client = _learner_on_timed_topic(spent=None)
    TopicProgress.objects.filter(pk=row.pk).update(complete_time=timezone.now())

    response = client.get(_item_url(course, 1))

    assert b'data-testid="learning-time-reason"' not in response.content
    assert f'href="{_item_url(course, 2)}"'.encode() in response.content


@pytest.mark.django_db
def test_a_page_with_a_shortfall_has_the_disabled_button_and_its_reason(
    mock_site_context,
) -> None:
    course, _, _, client = _learner_on_timed_topic(spent=20)

    content = client.get(_item_url(course, 1)).content.decode()
    tree = lxml.html.fromstring(content)
    reason = tree.xpath("//*[@id='learning-time-reason']")[0]

    assert 'aria-describedby="learning-time-reason"' in content
    assert reason.get("data-testid") == "learning-time-reason"
    assert "sr-only" in reason.get("class").split()
    assert ">40 seconds</span> more learning time" in content
    assert ">20 seconds</span> of 1 minute" in content


@pytest.mark.django_db
def test_the_footer_shows_the_time_left_beside_the_disabled_next(
    mock_site_context,
) -> None:
    course, _, _, client = _learner_on_timed_topic(spent=20)

    tree = lxml.html.fromstring(client.get(_item_url(course, 1)).content)

    status = tree.xpath("//*[@data-testid='learning-time-left']")[0]
    assert " ".join(status.text_content().split()) == "Time left 0:40"
    assert status.get("aria-hidden") == "true"
    button = tree.xpath("//button[@id='learning-time-next']")[0]
    assert status.getparent() is button.getparent().getparent()


@pytest.mark.django_db
def test_nothing_visible_sits_above_the_footer_for_the_shortfall(
    mock_site_context,
) -> None:
    course, _, _, client = _learner_on_timed_topic(spent=20)

    tree = lxml.html.fromstring(client.get(_item_url(course, 1)).content)

    assert "Learning time only counts while you" not in tree.text_content()
    visible = tree.xpath(
        "//*[@data-testid='presence-clock']//*[normalize-space(text())"
        " and not(ancestor-or-self::*[contains(@class, 'sr-only')])]"
    )
    assert visible == []


@pytest.mark.django_db
def test_a_completed_topic_has_no_time_left_status(mock_site_context) -> None:
    course, _, row, client = _learner_on_timed_topic(spent=20)
    TopicProgress.objects.filter(pk=row.pk).update(complete_time=timezone.now())

    response = client.get(_item_url(course, 1))

    assert b'data-testid="learning-time-left"' not in response.content


@pytest.mark.django_db
def test_the_disabled_button_is_the_submit_button_of_the_form(
    mock_site_context,
) -> None:
    course, _, _, client = _learner_on_timed_topic(spent=20)

    content = client.get(_item_url(course, 1)).content.decode()
    button = content[content.index(' id="learning-time-next"') :].split(">", 1)[0]

    assert "disabled" in button


@pytest.mark.django_db
def test_a_paused_learner_sees_no_reason(mock_site_context) -> None:
    course, record, row, client = _learner_on_timed_topic(spent=20)
    TopicProgress.objects.filter(pk=row.pk).update(complete_time=timezone.now())
    CoursePauseFactory(course_progress=record)

    response = client.get(_item_url(course, 1))

    assert b'data-testid="learning-time-reason"' not in response.content


@pytest.mark.django_db
def test_a_re_view_keeps_learning_seconds_updated_behind_the_view(
    mock_site_context,
) -> None:
    course, _, row, client = _learner_on_timed_topic(spent=20)
    TopicProgress.objects.filter(pk=row.pk).update(learning_seconds=50)

    client.get(_item_url(course, 1))

    row.refresh_from_db()
    assert row.learning_seconds == 50


@pytest.mark.django_db
def test_a_recording_topic_without_a_presence_rule_renders_the_clock_for_recording_only(
    mock_site_context,
) -> None:
    course, _, _, client = _learner_on_timed_topic(spent=20)

    content = client.get(_item_url(course, 1)).content.decode()

    assert 'data-testid="presence-clock"' in content
    assert " data-recording" in content
    assert "data-timeout-seconds" not in content
    assert 'data-testid="presence-dialog"' not in content


@pytest.mark.django_db
def test_a_ruled_topic_with_a_shortfall_renders_both_sets_of_clock_attributes(
    mock_site_context,
) -> None:
    course, _, _, client = _learner_on_timed_topic(
        spent=20, presence_timeout_seconds=300
    )

    content = client.get(_item_url(course, 1)).content.decode()

    assert 'data-timeout-seconds="300"' in content
    assert 'data-testid="presence-dialog"' in content
    assert 'data-learning-seconds-left="40"' in content
    assert 'data-learning-required-seconds="60"' in content
    assert 'data-learning-cap-seconds="300"' in content
    assert 'data-button-id="learning-time-next"' in content


@pytest.mark.django_db
def test_a_shortfall_without_a_rule_caps_the_gap_at_the_credit_cap(
    mock_site_context,
) -> None:
    course, _, _, client = _learner_on_timed_topic(spent=20)

    content = client.get(_item_url(course, 1)).content.decode()

    assert 'data-learning-cap-seconds="150"' in content


@pytest.mark.django_db
def test_a_non_recording_topic_without_a_rule_renders_no_clock(
    mock_site_context,
) -> None:
    course = CourseFactory()
    course.items.create(child=TopicFactory(), order=0)
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)

    content = client.get(_item_url(course, 1)).content.decode()

    assert 'data-testid="presence-clock"' not in content


@pytest.mark.django_db
def test_the_status_region_is_present_and_empty_at_load(mock_site_context) -> None:
    course, _, _, client = _learner_on_timed_topic(spent=20)

    content = client.get(_item_url(course, 1)).content.decode()

    assert re.search(
        r'<p[^>]*role="status"[^>]*data-testid="learning-time-status"[^>]*></p>',
        content,
    )
    assert 'data-button-label="Next"' in content


def _learner_on_timed_part(*, spent_on_first: int):
    """A course of one part with a ten-minute minimum and two plain topics. The learner
    has `spent_on_first` seconds on the first and has completed it."""
    course = CourseFactory()
    part = CoursePartFactory(title="Safety basics", minimum_learning_minutes=10)
    course.items.create(child=part, order=0)
    first = part.items.create(child=TopicFactory(), order=0)
    last = part.items.create(child=TopicFactory(), order=1)
    user = UserFactory()
    record = course_progress_record(course, user)
    TopicProgressFactory(
        course_progress=record,
        collection_item=first,
        topic=first.child,
        learning_seconds=spent_on_first,
        complete_time=timezone.now(),
    )
    last_row = TopicProgressFactory(
        course_progress=record,
        collection_item=last,
        topic=last.child,
        learning_seconds=0,
    )
    client = Client()
    client.force_login(user)
    return course, last_row, client


@pytest.mark.django_db
def test_next_on_the_parts_last_topic_with_a_part_shortfall_is_refused(
    mock_site_context,
) -> None:
    course, last_row, client = _learner_on_timed_part(spent_on_first=100)

    client.post(_item_url(course, 2), {"mark_complete": ""})

    last_row.refresh_from_db()
    assert last_row.complete_time is None


@pytest.mark.django_db
def test_the_page_names_the_part_and_counts_time_on_its_earlier_topics(
    mock_site_context,
) -> None:
    course, _, client = _learner_on_timed_part(spent_on_first=100)

    content = client.get(_item_url(course, 2)).content.decode()

    assert "more learning time in Safety basics" in content
    assert ">1 minute 40 seconds</span> of 10 minutes" in content


@pytest.mark.django_db
def test_next_whose_gap_covers_the_last_of_the_minimum_completes_the_topic(
    mock_site_context: object,
) -> None:
    course, _, row, client = _learner_on_timed_topic(spent=20)
    with time_machine.travel(datetime(2026, 5, 4, 10, 0, tzinfo=UTC), tick=False):
        client.get(_item_url(course, 1))

    with time_machine.travel(datetime(2026, 5, 4, 10, 0, 45, tzinfo=UTC), tick=False):
        response = client.post(_item_url(course, 1), {"mark_complete": ""})

    row.refresh_from_db()
    assert (response.url, row.learning_seconds, row.complete_time is not None) == (
        _item_url(course, 2),
        65,
        True,
    )

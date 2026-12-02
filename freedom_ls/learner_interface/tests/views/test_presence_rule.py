"""The notice a page shows when a presence rule applies to it."""

from __future__ import annotations

import pytest

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.learner_interface.tests.helpers import topic_completion
from freedom_ls.learner_progress.tests.helpers import course_progress_record


def _learner_on_topic(**topic_fields: object):
    course = CourseFactory()
    course.items.create(child=TopicFactory(**topic_fields), order=0)
    user = UserFactory()
    record = course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    return course, user, record, client, url


@pytest.mark.django_db
def test_a_topic_with_a_rule_shows_the_notice(mock_site_context) -> None:
    *_, client, url = _learner_on_topic(presence_interval_seconds=150)

    response = client.get(url)

    assert response.status_code == 200
    assert b'data-testid="presence-notice"' in response.content
    assert b"every 2 minutes 30 seconds" in response.content


@pytest.mark.django_db
def test_a_topic_without_a_rule_shows_no_notice(mock_site_context) -> None:
    *_, client, url = _learner_on_topic()

    response = client.get(url)

    assert response.status_code == 200
    assert b'data-testid="presence-notice"' not in response.content


@pytest.mark.django_db
def test_a_paused_learner_reading_a_finished_topic_sees_no_notice(
    mock_site_context,
) -> None:
    course, user, record, client, url = _learner_on_topic(presence_interval_seconds=150)
    topic_completion(
        course, user, course.viewable_items()[0], complete_time=record.created_at
    )
    CoursePauseFactory(course_progress=record)

    response = client.get(url)

    assert response.status_code == 200
    assert b'data-testid="presence-notice"' not in response.content


def _learner_on_form_in_part(**part_fields: object):
    course = CourseFactory()
    part = CoursePartFactory(**part_fields)
    course.items.create(child=part, order=0)
    part.items.create(child=FormFactory(), order=0)
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    return client, url


@pytest.mark.django_db
def test_a_form_start_page_under_an_enforced_part_shows_the_notice(
    mock_site_context,
) -> None:
    client, url = _learner_on_form_in_part(presence_interval_seconds=150)

    response = client.get(url)

    assert response.status_code == 200
    assert b'data-testid="presence-notice"' in response.content
    assert b"every 2 minutes 30 seconds" in response.content


@pytest.mark.django_db
def test_a_form_start_page_under_a_plain_part_shows_no_notice(
    mock_site_context,
) -> None:
    client, url = _learner_on_form_in_part()

    response = client.get(url)

    assert response.status_code == 200
    assert b'data-testid="presence-notice"' not in response.content

"""Signing out by hand stops the presence clock."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
import time_machine

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.learner_interface.presence import last_interaction_for
from freedom_ls.learner_progress.factories import LastInteractionFactory
from freedom_ls.learner_progress.models import AutoExit
from freedom_ls.learner_progress.tests.helpers import course_progress_record

NOW = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)


@pytest.mark.django_db
def test_signing_back_in_after_signing_out_on_an_enforced_page_is_no_exit(
    mock_site_context,
) -> None:
    course = CourseFactory()
    placement = course.items.create(
        child=TopicFactory(presence_timeout_seconds=150), order=0
    )
    user = UserFactory()
    LastInteractionFactory(
        user=user,
        last_interaction_at=NOW,
        course_progress=course_progress_record(course, user),
        collection_item=placement,
        timeout_seconds=150,
        warning_seconds=60,
        exit=PresenceExit.LOGOUT,
    )
    client = Client()
    client.force_login(user)
    with time_machine.travel(NOW + timedelta(seconds=10), tick=False):
        client.post(reverse("account_logout"))

    with time_machine.travel(NOW + timedelta(days=1), tick=False):
        client.force_login(user)
        response = client.get(reverse("learner_interface:dashboard"))

    record = last_interaction_for(user)
    assert response.status_code == 200
    assert not AutoExit.objects.exists()
    assert record is not None
    assert record.timeout_seconds is None


@pytest.mark.django_db
def test_signing_out_clears_a_record_that_holds_a_placement_and_no_timeout(
    mock_site_context,
) -> None:
    course = CourseFactory()
    placement = course.items.create(
        child=TopicFactory(minimum_learning_minutes=10), order=0
    )
    user = UserFactory()
    LastInteractionFactory(
        user=user,
        last_interaction_at=NOW,
        course_progress=course_progress_record(course, user),
        collection_item=placement,
        timeout_seconds=None,
        warning_seconds=None,
        exit=None,
    )
    client = Client()
    client.force_login(user)

    with time_machine.travel(NOW + timedelta(seconds=10), tick=False):
        client.post(reverse("account_logout"))

    record = last_interaction_for(user)
    assert record is not None
    assert record.collection_item_id is None

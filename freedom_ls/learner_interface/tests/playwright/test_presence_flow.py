"""Browser flow for the presence clock on an enforced page."""

from __future__ import annotations

from datetime import timedelta

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.learner_progress.models import LastInteraction

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def test_interactions_on_an_enforced_topic_ping_the_server(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner reads an enforced topic.

    - The first key press pings at once.
    - Key presses inside the throttle window send exactly one more ping, when it ends.
    - The learner's last interaction moves with the ping.
    """
    page = logged_in_page
    course = CourseFactory(access_config={"access_type": "free"})
    LearnerCourseRegistrationFactory(
        learner__user=logged_in_user, course=course, is_active=True
    )
    topic = TopicFactory(presence_interval_seconds=300)
    ContentCollectionItemFactory(collection_object=course, child_object=topic, order=0)
    pings: list[str] = []
    page.on(
        "request",
        lambda request: (
            pings.append(request.url) if request.url.endswith("/interaction") else None
        ),
    )
    # Time flows as normal; the test fast-forwards it to end the throttle window.
    page.clock.install()
    page.goto(
        str(
            reverse_url(
                live_server,
                "learner_interface:view_course_item",
                kwargs={"course_slug": course.slug, "index": 1},
            )
        )
    )
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    # Backdated so the ping is not skipped as part of the arrival's own burst.
    earlier = timezone.now() - timedelta(minutes=1)
    LastInteraction._base_manager.filter(user=logged_in_user).update(
        last_interaction_at=earlier
    )

    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.keyboard.press("a")
    page.keyboard.press("b")
    page.keyboard.press("c")
    assert len(pings) == 1

    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.clock.fast_forward(5000)
    assert len(pings) == 2
    assert (
        LastInteraction._base_manager.get(user=logged_in_user).last_interaction_at
        > earlier
    )

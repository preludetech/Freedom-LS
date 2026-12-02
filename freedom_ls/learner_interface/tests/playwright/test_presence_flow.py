"""Browser flow for the presence clock on an enforced page."""

from __future__ import annotations

import re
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
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.learner_progress.models import AutoExit, LastInteraction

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


def _enforced_topic(logged_in_user: User, **topic_fields: object):
    """A free course the learner is registered on, with one enforced topic."""
    course = CourseFactory(access_config={"access_type": "free"})
    LearnerCourseRegistrationFactory(
        learner__user=logged_in_user, course=course, is_active=True
    )
    topic = TopicFactory(**topic_fields)
    placement = ContentCollectionItemFactory(
        collection_object=course, child_object=topic, order=0
    )
    return course, placement


def _topic_url(live_server: LiveServer, course: Course) -> str:
    return str(
        reverse_url(
            live_server,
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )


def test_the_warning_dialog_opens_and_an_interaction_or_escape_resets_the_clock(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner idles on an enforced topic until the warning time remains.

    - The dialog opens with focus on its button.
    - A key press closes it and the clock starts over.
    - Escape closes it the same way.
    """
    page = logged_in_page
    course, _ = _enforced_topic(
        logged_in_user, presence_interval_seconds=120, presence_warning_seconds=60
    )
    page.clock.install()
    page.goto(_topic_url(live_server, course))
    dialog = page.get_by_test_id("presence-dialog")
    expect(page.get_by_test_id("presence-clock")).to_be_attached()

    page.clock.fast_forward(65_000)
    expect(dialog).to_be_visible()
    expect(page.get_by_test_id("presence-still-here")).to_be_focused()

    page.keyboard.press("a")
    expect(dialog).to_be_hidden()
    # Thirty seconds on, a clock that had not started over would be inside its
    # warning again.
    page.clock.fast_forward(30_000)
    expect(dialog).to_be_hidden()

    page.clock.fast_forward(40_000)
    expect(dialog).to_be_visible()
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    page.clock.fast_forward(30_000)
    expect(dialog).to_be_hidden()


def test_an_idle_learner_lands_on_the_dashboard_and_back_reloads_the_topic(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner idles past the rule on an enforced topic.

    - They land on the dashboard with the callout naming the page.
    - Back from the dashboard loads the topic afresh, so the clock runs again.
    """
    page = logged_in_page
    course, placement = _enforced_topic(
        logged_in_user,
        title="Safety rules",
        presence_interval_seconds=120,
        presence_warning_seconds=60,
    )
    page.clock.install()
    page.goto(_topic_url(live_server, course))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    # The server judges by its own clock, so the stored interaction is aged.
    LastInteraction._base_manager.filter(user=logged_in_user).update(
        last_interaction_at=timezone.now() - timedelta(minutes=5)
    )

    page.clock.fast_forward(65_000)
    expect(page.get_by_test_id("presence-dialog")).to_be_visible()
    page.clock.fast_forward(60_000)

    expect(page).to_have_url(
        str(reverse_url(live_server, "learner_interface:dashboard"))
    )
    callout = page.get_by_test_id("auto-exit-callout")
    expect(callout).to_be_visible()
    expect(callout).to_contain_text("Safety rules")
    assert AutoExit.objects.count() == 1

    page.go_back()

    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    expect(page).to_have_url(_topic_url(live_server, course))
    assert (
        LastInteraction._base_manager.get(user=logged_in_user).collection_item_id
        == placement.pk
    )


def test_an_idle_learner_on_a_logout_topic_is_signed_out_and_signing_in_returns_them(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner idles past a logout rule on an enforced topic.

    - The dialog says they will be signed out.
    - They land on the login page with the callout.
    - Signing in returns them to the course.
    """
    page = logged_in_page
    course, _ = _enforced_topic(
        logged_in_user,
        title="Safety rules",
        presence_interval_seconds=120,
        presence_warning_seconds=60,
        presence_exit="logout",
    )
    page.clock.install()
    page.goto(_topic_url(live_server, course))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    LastInteraction._base_manager.filter(user=logged_in_user).update(
        last_interaction_at=timezone.now() - timedelta(minutes=5)
    )

    page.clock.fast_forward(65_000)
    expect(page.get_by_test_id("presence-dialog")).to_contain_text("sign you out")
    page.clock.fast_forward(60_000)

    expect(page).to_have_url(re.compile(r"/accounts/login/"))
    expect(page.get_by_test_id("auto-exit-callout")).to_contain_text("Safety rules")

    page.locator("input[name=login]").fill(logged_in_user.email)
    page.locator("input[name=password]").fill("testpass")
    page.locator("form:has(input[name=password]) button[type=submit]").click()

    # The course home forwards a one-item course to its first page.
    expect(page).to_have_url(re.compile(rf"/courses/{course.slug}/"))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()

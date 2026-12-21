"""Browser flows for minimum learning time: a topic's Next button and a quiz's Start button."""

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
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormStrategy
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.learner_progress.models import LastInteraction, TopicProgress
from freedom_ls.tests.playwright_helpers import QA_VIEWPORTS

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

MINIMUM_MINUTES = 10


def _item_url(live_server: LiveServer, course, index: int) -> str:
    return str(
        reverse_url(
            live_server,
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": index},
        )
    )


def test_the_page_counts_down_idles_and_opens_next_when_the_server_confirms(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner reads a topic that asks for ten minutes and has no presence rule.

    - Next is disabled and described by the reason.
    - After an interaction the time left counts down.
    - With no interaction past the cap the count stops and the idle line shows.
    - When the server has the minimum, the count reaching zero enables Next and
      fills the status region.
    - The reason and the idle line start at the same left edge as the topic title
      at every viewport. They used to sit in the wide column, left of the title.
    - Clear space separates the idle line from the footer's rule.
    - Next reaches a topic with no minimum, where the clock keeps pinging.
    """
    page = logged_in_page
    course = CourseFactory(access_config={"access_type": "free"})
    LearnerCourseRegistrationFactory(
        learner__user=logged_in_user, course=course, is_active=True
    )
    timed = TopicFactory(minimum_learning_minutes=MINIMUM_MINUTES)
    timed_placement = ContentCollectionItemFactory(
        collection_object=course, child_object=timed, order=0
    )
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=1
    )
    pings: list[str] = []
    page.on(
        "request",
        lambda request: (
            pings.append(request.url) if request.url.endswith("/interaction") else None
        ),
    )
    page.clock.install()
    page.goto(_item_url(live_server, course, 1))
    next_button = page.get_by_role("button", name="Next")
    left = page.get_by_test_id("learning-time-reason").locator("span").first
    idle_line = page.get_by_text("Learning time only counts while you're active")
    status = page.get_by_test_id("learning-time-status")

    expect(next_button).to_be_disabled()
    expect(next_button).to_have_attribute("aria-describedby", "learning-time-reason")
    expect(left).to_have_text("10 minutes")
    expect(status).to_be_empty()
    expect(idle_line).to_be_hidden()

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        # The outline re-docks or collapses after a resize, so the two edges
        # are compared until the layout has settled.
        page.wait_for_function(
            """() => {
                const title = document.querySelector("main h1");
                const reason = document.getElementById("learning-time-reason");
                return Math.abs(
                    reason.getBoundingClientRect().left - title.getBoundingClientRect().left
                ) <= 1;
            }""",
            timeout=5_000,
        )
    page.set_viewport_size(QA_VIEWPORTS[-1])

    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.keyboard.press("a")
    page.clock.run_for(120_000)
    expect(left).not_to_have_text("10 minutes")
    expect(idle_line).to_be_hidden()

    page.clock.run_for(100_000)
    expect(idle_line).to_be_visible()
    # The player footer's rule used to sit flush under the reason and the idle line.
    gap = page.evaluate(
        """() => {
            const idle = [...document.querySelectorAll("main p")].find(
                (p) => p.textContent.includes("only counts while you're active")
            );
            const rule = document.querySelector('[data-testid="previous-button"]')
                ?.closest("div.border-t")
                ?? document.querySelector("main div.border-t");
            return rule.getBoundingClientRect().top - idle.getBoundingClientRect().bottom;
        }"""
    )
    assert gap >= 16
    stopped_at = left.inner_text()
    page.clock.run_for(120_000)
    expect(left).to_have_text(stopped_at)
    expect(next_button).to_be_disabled()

    # The server holds all but thirty seconds. The stamp is backdated so the
    # confirming ping credits the gap, and the learner's own count reaches zero.
    TopicProgress.objects.filter(collection_item=timed_placement).update(
        learning_seconds=MINIMUM_MINUTES * 60 - 30
    )
    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.keyboard.press("b")
    LastInteraction._base_manager.filter(user=logged_in_user).update(
        last_interaction_at=timezone.now() - timedelta(seconds=120)
    )
    expect(idle_line).to_be_hidden()
    page.clock.run_for(35_000)

    expect(next_button).to_be_enabled()
    expect(status).to_have_text("Next is now available.")
    # The hidden shortfall sentence no longer describes the enabled button: its
    # stale text used to stay as the button's accessible description.
    expect(next_button).not_to_have_attribute("aria-describedby", re.compile(r".*"))

    next_button.click()
    expect(page).to_have_url(_item_url(live_server, course, 2))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    pings.clear()
    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.keyboard.press("c")
    page.clock.run_for(6_000)
    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.keyboard.press("d")
    assert len(pings) == 2


def test_the_quiz_start_page_shows_the_course_shortfall_with_start_disabled_and_no_countdown(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner opens a quiz that asks for ten minutes on the course.

    - Start is disabled and described by the reason.
    - The reason is a static sentence: no idle line, no status region.
    - Time passing on the page changes nothing.
    """
    page = logged_in_page
    course = CourseFactory(access_config={"access_type": "free"})
    LearnerCourseRegistrationFactory(
        learner__user=logged_in_user, course=course, is_active=True
    )
    quiz = FormFactory(
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=70,
        minimum_course_learning_minutes=MINIMUM_MINUTES,
    )
    ContentCollectionItemFactory(collection_object=course, child_object=quiz, order=0)
    page.clock.install()
    page.goto(_item_url(live_server, course, 1))
    start = page.get_by_role("button", name="Start")
    reason = page.get_by_test_id("learning-time-reason")

    expect(start).to_be_disabled()
    expect(start).to_have_attribute("aria-describedby", "learning-time-reason")
    expect(reason).to_contain_text(
        "This quiz opens after 10 minutes more learning time"
    )

    page.clock.run_for(300_000)
    expect(reason).to_contain_text("10 minutes more learning time")
    expect(start).to_be_disabled()
    expect(page.get_by_test_id("learning-time-status")).to_have_count(0)
    expect(
        page.get_by_text("Learning time only counts while you're active")
    ).to_have_count(0)


def test_next_held_by_learning_time_never_shows_busy(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """Pressing the disabled Next sends no request, so it keeps its reason and never turns busy."""
    page = logged_in_page
    course = CourseFactory(access_config={"access_type": "free"})
    LearnerCourseRegistrationFactory(
        learner__user=logged_in_user, course=course, is_active=True
    )
    ContentCollectionItemFactory(
        collection_object=course,
        child_object=TopicFactory(minimum_learning_minutes=MINIMUM_MINUTES),
        order=0,
    )
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=1
    )
    page.goto(_item_url(live_server, course, 1))
    page.wait_for_load_state()
    next_button = page.locator("#learning-time-next")

    next_button.click(force=True)

    expect(next_button).to_be_disabled()
    expect(next_button).to_have_attribute("aria-describedby", "learning-time-reason")
    expect(next_button).not_to_have_attribute("data-busy", "")
    expect(page.locator("#player-status")).to_have_text("")

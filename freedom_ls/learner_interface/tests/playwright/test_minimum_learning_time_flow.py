"""Browser flow for minimum learning time: a topic's Next button and a quiz's Start button."""

from __future__ import annotations

import re
from datetime import timedelta

import pytest
from playwright.sync_api import Page, Request, expect
from pytest_django.live_server_helper import LiveServer

from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormStrategy
from freedom_ls.learner_interface.tests.playwright.helpers import (
    boxes_in_one_layout,
)
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.learner_progress.models import LastInteraction, TopicProgress
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

MINIMUM_MINUTES = 10


def _item_url(live_server: LiveServer, course: Course, index: int) -> str:
    return str(
        reverse_url(
            live_server,
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": index},
        )
    )


def _next_is_held_with_the_reason(page: Page) -> None:
    next_button = page.get_by_role("button", name="Next")
    expect(next_button, "held topic: Next").to_be_disabled()
    expect(next_button, "held topic: Next").to_have_attribute(
        "aria-describedby", "learning-time-reason"
    )
    expect(page.get_by_test_id("learning-time-left")).to_have_text("Time left 10:00")


def _pressing_held_next_never_shows_busy(page: Page) -> None:
    """A press on the disabled Next sends nothing, so it keeps its reason."""
    next_button = page.locator("#learning-time-next")

    next_button.click(force=True)

    expect(next_button, "pressed while held").to_be_disabled()
    expect(next_button, "pressed while held").to_have_attribute(
        "aria-describedby", "learning-time-reason"
    )
    expect(next_button, "pressed while held").not_to_have_attribute("data-busy", "")
    expect(page.locator("#player-status"), "pressed while held").to_have_text("")
    # The press counts as an interaction and sends a ping. Run out the gap
    # before the next one may go, so the next key press sends its own.
    page.clock.run_for(6_000)


def _time_left_sits_beside_next(page: Page) -> None:
    next_button = page.get_by_role("button", name="Next")
    left = page.get_by_test_id("learning-time-left")
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        left_box, button_box = boxes_in_one_layout(left, next_button)
        assert left_box["x"] + left_box["width"] <= button_box["x"], viewport
        assert abs(left_box["y"] - button_box["y"]) < button_box["height"], viewport
    page.set_viewport_size(QA_VIEWPORTS[-1])


def _time_left_ticks_then_stops_when_idle(page: Page) -> None:
    left = page.get_by_test_id("learning-time-left")
    before = left.inner_text()
    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.keyboard.press("a")
    page.clock.run_for(120_000)
    expect(left, "ticking after a key press").not_to_have_text(before)
    expect(left, "ticking after a key press").to_have_text(
        re.compile(r"Time left \d+:\d\d")
    )

    page.clock.run_for(100_000)
    stopped_at = left.inner_text()
    page.clock.run_for(120_000)
    expect(left, "the count stops when idle").to_have_text(stopped_at)
    expect(
        page.get_by_role("button", name="Next"), "the count stops when idle"
    ).to_be_disabled()


def _next_opens_when_the_server_confirms(
    page: Page, user: User, timed_placement: ContentCollectionItem
) -> None:
    next_button = page.get_by_role("button", name="Next")
    # The server holds all but thirty seconds. The stamp is backdated so the
    # confirming ping credits the gap, and the learner's own count reaches zero.
    TopicProgress.objects.filter(collection_item=timed_placement).update(
        learning_seconds=MINIMUM_MINUTES * 60 - 30
    )
    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.keyboard.press("b")
    LastInteraction._base_manager.filter(user=user).update(
        last_interaction_at=timezone.now() - timedelta(seconds=120)
    )
    page.clock.run_for(35_000)

    expect(next_button, "minimum met").to_be_enabled()
    expect(page.get_by_test_id("learning-time-left"), "minimum met").to_be_hidden()
    expect(page.get_by_test_id("learning-time-status")).to_have_text(
        "Next is now available."
    )
    # The hidden shortfall sentence no longer describes the enabled button: its
    # stale text used to stay as the button's accessible description.
    expect(next_button, "minimum met").not_to_have_attribute(
        "aria-describedby", re.compile(r".*")
    )
    # sr-only alone left the sentence readable after the wait it describes.
    expect(page.get_by_test_id("learning-time-reason"), "minimum met").to_be_hidden()


def _a_topic_with_no_minimum_keeps_pinging(page: Page, url: str) -> None:
    pings: list[str] = []

    def record_ping(request: Request) -> None:
        if request.url.endswith("/interaction"):
            pings.append(request.url)

    page.get_by_role("button", name="Next").click()
    expect(page).to_have_url(url)
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    page.on("request", record_ping)
    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.keyboard.press("c")
    page.clock.run_for(6_000)
    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.keyboard.press("d")
    page.remove_listener("request", record_ping)
    assert len(pings) == 2, f"pings on a topic with no minimum: {pings}"


def _quiz_start_is_held_by_the_course_shortfall(page: Page) -> None:
    start = page.get_by_role("button", name="Start")
    reason = page.get_by_test_id("learning-time-reason")
    left = page.get_by_test_id("learning-time-left")

    page.set_viewport_size(QA_VIEWPORTS[0])
    expect(start, "the label stays on one line on a phone").to_have_css(
        "white-space", "nowrap"
    )
    assert_no_horizontal_overflow(page)

    # Time passing on the start page changes nothing.
    page.clock.run_for(300_000)
    expect(reason, "quiz start page").to_contain_text("10 minutes more learning time")
    expect(left, "quiz start page").to_have_text("10 min of learning time left")
    expect(start, "quiz start page").to_be_disabled()
    expect(page.get_by_test_id("learning-time-status")).to_have_count(0)
    expect(
        page.get_by_text("Learning time only counts while you're active")
    ).to_have_count(0)


def test_a_learner_held_by_minimum_learning_time_is_let_through_when_it_is_met(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A topic asking for ten minutes holds Next until the server has them, and
    a quiz asking for ten minutes on its course holds Start."""
    page = logged_in_page
    # The quiz sits in a course of its own, so the minutes read on the topic do
    # not count towards the ten it asks for.
    topic_course = CourseFactory(access_config={"access_type": "free"})
    quiz_course = CourseFactory(access_config={"access_type": "free"})
    for course in (topic_course, quiz_course):
        LearnerCourseRegistrationFactory(
            learner__user=logged_in_user, course=course, is_active=True
        )
    timed_placement = ContentCollectionItemFactory(
        collection_object=topic_course,
        child_object=TopicFactory(minimum_learning_minutes=MINIMUM_MINUTES),
        order=0,
    )
    ContentCollectionItemFactory(
        collection_object=topic_course, child_object=TopicFactory(), order=1
    )
    quiz = FormFactory(
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=70,
        minimum_course_learning_minutes=MINIMUM_MINUTES,
    )
    ContentCollectionItemFactory(
        collection_object=quiz_course, child_object=quiz, order=0
    )

    page.clock.install()
    page.goto(_item_url(live_server, topic_course, 1))
    _next_is_held_with_the_reason(page)
    _pressing_held_next_never_shows_busy(page)
    _time_left_sits_beside_next(page)
    _time_left_ticks_then_stops_when_idle(page)
    _next_opens_when_the_server_confirms(page, logged_in_user, timed_placement)
    _a_topic_with_no_minimum_keeps_pinging(
        page, _item_url(live_server, topic_course, 2)
    )

    page.goto(_item_url(live_server, quiz_course, 1))
    _quiz_start_is_held_by_the_course_shortfall(page)

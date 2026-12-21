"""Browser flow for the presence clock on an enforced page."""

from __future__ import annotations

import re
from datetime import timedelta

import pytest
from playwright.sync_api import Dialog, FloatRect, Locator, Page, expect
from pytest_django.live_server_helper import LiveServer

from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import FormProgress, FormStrategy
from freedom_ls.learner_interface.tests.helpers import course_with_form
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.learner_management.tests.helpers import register_user_for_course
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
    topic = TopicFactory(presence_timeout_seconds=300)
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
        logged_in_user, presence_timeout_seconds=120, presence_warning_seconds=60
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

    - They land on the dashboard with a persistent toast naming the page.
    - Back from the dashboard loads the topic afresh, so the clock runs again.
    """
    page = logged_in_page
    course, placement = _enforced_topic(
        logged_in_user,
        title="Safety rules",
        presence_timeout_seconds=120,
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
    toast = page.locator("#toast-region-polite [data-severity=warning]")
    expect(toast).to_be_visible()
    expect(toast).to_contain_text("Safety rules")
    page.clock.fast_forward(8_000)
    expect(toast).to_be_visible()
    expect(toast.get_by_role("link", name=re.compile("Go back to"))).to_have_attribute(
        "href", re.compile(rf"/courses/{course.slug}/")
    )
    toast.get_by_role("button", name="Dismiss notification").click()
    expect(toast).to_have_count(0)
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
    - They land on the login page with a persistent toast.
    - Signing in returns them to the course.
    """
    page = logged_in_page
    course, _ = _enforced_topic(
        logged_in_user,
        title="Safety rules",
        presence_timeout_seconds=120,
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
    toast = page.locator("#toast-region-polite [data-severity=warning]")
    expect(toast).to_contain_text("Safety rules")
    expect(page.get_by_text("Forgot your password?")).to_be_visible()

    page.locator("input[name=login]").fill(logged_in_user.email)
    page.locator("input[name=password]").fill("testpass")
    page.locator("form:has(input[name=password]) button[type=submit]").click()

    # The course home forwards a one-item course to its first page.
    expect(page).to_have_url(re.compile(rf"/courses/{course.slug}/"))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()


def _enforced_quiz_course(logged_in_user: User, **form_fields: object) -> Course:
    """A one-question quiz under a two-minute presence rule, with the learner registered."""
    form = FormFactory(
        title="Enforced Quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        presence_timeout_seconds=120,
        presence_warning_seconds=60,
        **form_fields,
    )
    page = FormPageFactory(form=form, title="Page 1", order=0)
    question = FormQuestionFactory(
        form_page=page,
        question="What is 2+2?",
        type="multiple_choice",
        order=0,
        required=True,
    )
    QuestionOptionFactory(question=question, text="4", correct=True, order=0)
    QuestionOptionFactory(question=question, text="5", correct=False, order=1)
    course = course_with_form(form, title="Enforced Course", slug="enforced-course")
    register_user_for_course(course, logged_in_user)
    return course


def _start_quiz(page: Page, live_server: LiveServer, course: Course) -> None:
    page.goto(
        str(
            reverse_url(
                live_server,
                "learner_interface:view_course_item",
                kwargs={"course_slug": course.slug, "index": 1},
            )
        )
    )
    # Follow the link without clicking it: a click is an interaction on the item
    # page, whose ping can reach the server after the test has aged the stored
    # interaction and so undo it.
    href = page.get_by_role(
        "link", name=re.compile(r"^(Start|Continue) Form$")
    ).get_attribute("href")
    assert href is not None
    page.goto(str(live_server.url) + href if href.startswith("/") else href)
    expect(page).to_have_url(re.compile(r"/fill_form/1$"))


def test_an_idle_learner_with_an_unsaved_answer_is_warned_and_leaves_without_a_prompt(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner idles on a quiz page after changing an answer.

    - The dialog says unsaved answers on the page will be lost.
    - The exit lands on the dashboard with no "Leave site?" prompt.
    - The sitting stays open.
    - The toast's link opens the course again.
    """
    page = logged_in_page
    course = _enforced_quiz_course(logged_in_user)
    prompts: list[Dialog] = []
    page.on("dialog", lambda dialog: prompts.append(dialog))
    page.clock.install()
    _start_quiz(page, live_server, course)
    expect(page.get_by_test_id("presence-clock")).to_have_attribute(
        "data-form-page", ""
    )
    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.get_by_text("4", exact=True).click()
    # The click's trailing ping goes when the throttle window ends; the stored
    # interaction is aged only after it, so the server sees an idle learner.
    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.clock.fast_forward(5000)
    LastInteraction._base_manager.filter(user=logged_in_user).update(
        last_interaction_at=timezone.now() - timedelta(minutes=5)
    )

    page.clock.fast_forward(60_000)
    dialog = page.get_by_test_id("presence-dialog")
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text("haven't saved")
    page.clock.fast_forward(60_000)

    expect(page).to_have_url(
        str(reverse_url(live_server, "learner_interface:dashboard"))
    )
    assert prompts == []
    assert AutoExit.objects.count() == 1
    assert FormProgress.objects.get(user=logged_in_user).completed_time is None

    page.locator("#toast-region-polite").get_by_role(
        "link", name=re.compile("Go back to")
    ).click()

    expect(page).to_have_url(re.compile(rf"/courses/{course.slug}/"))


def test_a_timed_quiz_exits_when_the_presence_clock_is_due_first(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner idles on a timed quiz whose presence rule lapses before the time limit."""
    page = logged_in_page
    course = _enforced_quiz_course(logged_in_user, time_limit_minutes=30)
    page.clock.install()
    _start_quiz(page, live_server, course)
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    LastInteraction._base_manager.filter(user=logged_in_user).update(
        last_interaction_at=timezone.now() - timedelta(minutes=5)
    )

    page.clock.fast_forward(125_000)

    expect(page).to_have_url(
        str(reverse_url(live_server, "learner_interface:dashboard"))
    )
    assert FormProgress.objects.get(user=logged_in_user).completed_time is None


def test_a_timed_quiz_submits_itself_when_the_time_limit_is_due_first(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner on a timed quiz reaches the time limit with a presence rule still running."""
    page = logged_in_page
    course = _enforced_quiz_course(logged_in_user, time_limit_minutes=1)
    _start_quiz(page, live_server, course)
    FormProgress.objects.filter(user=logged_in_user).update(
        start_time=timezone.now() - timedelta(seconds=57)
    )
    page.reload()
    expect(page.get_by_test_id("presence-clock")).to_be_attached()

    expect(page).to_have_url(re.compile(r"/1/complete$"), timeout=15000)
    assert FormProgress.objects.get(user=logged_in_user).completed_time is not None


def _two_topic_course(
    logged_in_user: User, first: dict[str, object], second: dict[str, object]
) -> Course:
    """A free course the learner is registered on, with two topics in order."""
    course: Course = CourseFactory(access_config={"access_type": "free"})
    LearnerCourseRegistrationFactory(
        learner__user=logged_in_user, course=course, is_active=True
    )
    for order, fields in enumerate((first, second)):
        ContentCollectionItemFactory(
            collection_object=course, child_object=TopicFactory(**fields), order=order
        )
    return course


def test_the_clock_follows_boosted_next_to_another_rule_and_stops_on_an_unenforced_page(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner moves through three topics with the boosted Next button.

    - The second topic's rule replaces the first's, and its dialog opens on its schedule.
    - The third topic has no rule, so no clock remains and no exit is requested.
    """
    page = logged_in_page
    course = _two_topic_course(
        logged_in_user,
        {"presence_timeout_seconds": 300, "presence_warning_seconds": 60},
        {"presence_timeout_seconds": 120, "presence_warning_seconds": 60},
    )
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=2
    )
    exit_requests: list[str] = []
    page.on(
        "request",
        lambda request: (
            exit_requests.append(request.url)
            if request.url.endswith("/auto-exit")
            else None
        ),
    )
    page.clock.install()
    page.goto(_topic_url(live_server, course))
    clock = page.get_by_test_id("presence-clock")
    expect(clock).to_have_attribute("data-timeout-seconds", "300")

    page.get_by_role("button", name="Next").click()
    expect(page).to_have_url(re.compile(r"/2/?$"))
    expect(clock).to_have_attribute("data-timeout-seconds", "120")
    dialog = page.get_by_test_id("presence-dialog")
    expect(dialog).to_be_hidden()
    page.clock.fast_forward(65_000)
    expect(dialog).to_be_visible()
    page.keyboard.press("a")
    expect(dialog).to_be_hidden()

    page.get_by_role("button", name="Next").click()
    expect(page).to_have_url(re.compile(r"/3/?$"))
    expect(page.get_by_test_id("presence-clock")).to_have_count(0)
    page.clock.fast_forward(400_000)
    expect(dialog).to_have_count(0)
    assert exit_requests == []


def test_the_warning_opens_over_an_open_sidebar_and_closes_it(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner idles on a topic with the course outline open on a narrow screen."""
    page = logged_in_page
    course, _ = _enforced_topic(
        logged_in_user, presence_timeout_seconds=120, presence_warning_seconds=60
    )
    page.set_viewport_size({"width": 375, "height": 812})
    page.clock.install()
    page.goto(_topic_url(live_server, course))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    page.get_by_role("button", name="Open course outline").click()
    outline = page.locator("dialog.side-panel-dialog[open]")
    expect(outline).to_have_count(1)

    page.clock.fast_forward(65_000)

    expect(page.get_by_test_id("presence-dialog")).to_be_visible()
    expect(outline).to_have_count(0)


def test_the_warning_leaves_the_desktop_outline_column_open(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """At desktop width the outline column stays open around the warning.

    The warning used to close every open outline dialog, including the
    non-modal column beside the content, and the column stayed gone.
    """
    page = logged_in_page
    course, _ = _enforced_topic(
        logged_in_user, presence_timeout_seconds=120, presence_warning_seconds=60
    )
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.clock.install()
    page.goto(_topic_url(live_server, course))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    column = page.locator("dialog.side-panel-dialog[open]")
    expect(column).to_have_count(1)

    page.clock.fast_forward(65_000)
    expect(page.get_by_test_id("presence-dialog")).to_be_visible()
    expect(column).to_have_count(1)

    page.keyboard.press("Escape")
    expect(page.get_by_test_id("presence-dialog")).to_be_hidden()
    expect(column).to_have_count(1)


def _box(locator: Locator) -> FloatRect:
    box = locator.bounding_box()
    assert box is not None
    return box


def _assert_outline_and_content_columns(column: Locator, content: Locator) -> None:
    """The outline keeps its 20rem column and the content sits to its right."""
    expect(column).to_have_attribute("open", "")
    outline_box = _box(column)
    assert outline_box["width"] == 320
    assert _box(content)["x"] >= outline_box["x"] + outline_box["width"]


def _course_with_enforced_topic_in_part(logged_in_user: User) -> Course:
    """A free course the learner is registered on, with an enforced topic inside a part."""
    course: Course = CourseFactory(access_config={"access_type": "free"})
    LearnerCourseRegistrationFactory(
        learner__user=logged_in_user, course=course, is_active=True
    )
    part = CoursePartFactory()
    ContentCollectionItemFactory(collection_object=course, child_object=part, order=0)
    topic = TopicFactory(presence_timeout_seconds=120, presence_warning_seconds=60)
    ContentCollectionItemFactory(collection_object=part, child_object=topic, order=0)
    return course


def _assert_columns_hold_around_the_warning(page: Page) -> None:
    """Expand the outline's first group, then check both columns around the warning."""
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    column = page.locator("dialog.side-panel-dialog[data-shell-navigation]")
    content = page.locator("#interface-main")
    group_toggle = column.locator("button[aria-expanded]").first
    if group_toggle.get_attribute("aria-expanded") != "true":
        group_toggle.click()
    expect(group_toggle).to_have_attribute("aria-expanded", "true")
    _assert_outline_and_content_columns(column, content)

    page.clock.fast_forward(65_000)
    expect(page.get_by_test_id("presence-dialog")).to_be_visible()
    _assert_outline_and_content_columns(column, content)

    page.keyboard.press("Escape")
    expect(page.get_by_test_id("presence-dialog")).to_be_hidden()
    _assert_outline_and_content_columns(column, content)


def test_the_warning_keeps_the_outline_column_and_content_column_at_1280(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """At 1280px the outline column and the content column survive the warning.

    The topic sits in a course part so the outline has a group to expand.
    Both columns keep their place while the warning is open and after it closes.
    """
    page = logged_in_page
    course = _course_with_enforced_topic_in_part(logged_in_user)
    page.set_viewport_size({"width": 1280, "height": 800})
    page.clock.install()
    page.goto(_topic_url(live_server, course))

    _assert_columns_hold_around_the_warning(page)


def test_the_columns_hold_for_a_topic_reached_from_the_course_home_at_1280(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner opens the course home, starts the course and expands an outline group."""
    page = logged_in_page
    course = _course_with_enforced_topic_in_part(logged_in_user)
    page.set_viewport_size({"width": 1280, "height": 800})
    page.clock.install()
    page.goto(
        str(
            reverse_url(
                live_server,
                "learner_interface:course_detail",
                kwargs={"course_slug": course.slug},
            )
        )
    )
    page.get_by_role("link", name=re.compile(r"^(Start|Continue)")).first.click()
    expect(page).to_have_url(re.compile(r"/courses/.+/\d+"))

    _assert_columns_hold_around_the_warning(page)


def test_the_columns_hold_after_signing_in_at_1280(
    live_server: LiveServer, page: Page, logged_in_user: User
) -> None:
    """A learner sizes the window, signs in at the login page and reaches the enforced topic."""
    course = _course_with_enforced_topic_in_part(logged_in_user)
    page.set_viewport_size({"width": 1280, "height": 800})
    page.clock.install()
    page.goto(str(reverse_url(live_server, "account_login")))
    page.locator("input[name=login]").fill(logged_in_user.email)
    page.locator("input[name=password]").fill("testpass")
    page.locator("form:has(input[name=password]) button[type=submit]").click()
    page.goto(_topic_url(live_server, course))

    _assert_columns_hold_around_the_warning(page)


def test_the_warning_is_announced_once_at_twenty_seconds(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner idles with the warning open until twenty seconds remain.

    - The live region is empty before then.
    - It holds one announcement at twenty seconds, unchanged on the next tick.
    - Starting over empties it again.
    """
    page = logged_in_page
    course, _ = _enforced_topic(
        logged_in_user, presence_timeout_seconds=120, presence_warning_seconds=60
    )
    page.clock.install()
    page.goto(_topic_url(live_server, course))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    region = page.get_by_test_id("presence-announcement")

    page.clock.fast_forward(65_000)
    expect(page.get_by_test_id("presence-dialog")).to_be_visible()
    expect(region).to_have_text("")

    page.clock.fast_forward(37_000)
    announced = region.text_content()
    assert announced
    page.clock.fast_forward(2_000)
    expect(region).to_have_text(announced)

    page.keyboard.press("a")
    expect(region).to_have_text("")


def test_a_click_into_an_iframe_counts_as_one_interaction(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner clicks inside an embedded frame, which document listeners never see."""
    page = logged_in_page
    course, _ = _enforced_topic(
        logged_in_user, presence_timeout_seconds=300, presence_warning_seconds=60
    )
    pings: list[str] = []
    page.on(
        "request",
        lambda request: (
            pings.append(request.url) if request.url.endswith("/interaction") else None
        ),
    )
    page.goto(_topic_url(live_server, course))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    page.evaluate(
        """() => {
            const frame = document.createElement("iframe");
            frame.id = "embedded";
            frame.srcdoc = "<p>embedded</p>";
            frame.style.cssText = "width:200px;height:100px;position:fixed;top:0;left:0;z-index:9999";
            document.body.appendChild(frame);
        }"""
    )
    expect(page.frame_locator("#embedded").locator("p")).to_be_visible()
    LastInteraction._base_manager.filter(user=logged_in_user).update(
        last_interaction_at=timezone.now() - timedelta(minutes=1)
    )
    before = len(pings)

    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.frame_locator("#embedded").locator("p").click()

    assert len(pings) == before + 1


def test_enter_on_the_warning_button_does_not_activate_the_element_focused_before_it(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """A learner presses Enter on "I'm still here" after the warning closed the outline.

    Focus returned to the outline toggle during that key press, so the same
    Enter used to activate it and reopen the outline.
    """
    page = logged_in_page
    course, _ = _enforced_topic(
        logged_in_user, presence_timeout_seconds=120, presence_warning_seconds=60
    )
    page.set_viewport_size({"width": 375, "height": 812})
    page.clock.install()
    page.goto(_topic_url(live_server, course))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    toggle = page.get_by_role("button", name="Open course outline")
    toggle.click()
    expect(page.locator("dialog.side-panel-dialog[open]")).to_have_count(1)

    page.clock.fast_forward(65_000)
    expect(page.get_by_test_id("presence-still-here")).to_be_focused()
    page.keyboard.press("Enter")

    expect(page.get_by_test_id("presence-dialog")).to_be_hidden()
    expect(toggle).to_be_focused()
    page.wait_for_timeout(300)
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(page.locator("dialog.side-panel-dialog[open]")).to_have_count(0)

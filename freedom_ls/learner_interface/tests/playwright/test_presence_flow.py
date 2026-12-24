"""Browser flows for the presence clock on an enforced page."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

import pytest
from playwright.sync_api import Dialog, FloatRect, Locator, Page, Request, expect
from pytest_django.live_server_helper import LiveServer

from django.utils import timezone
from django.utils.text import slugify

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
from freedom_ls.form_engine.models import Form, FormProgress, FormStrategy
from freedom_ls.learner_interface.tests.helpers import course_with_form
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.learner_management.tests.helpers import register_user_for_course
from freedom_ls.learner_progress.models import AutoExit, LastInteraction

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def _item_url(live_server: LiveServer, course: Course, index: int = 1) -> str:
    return str(
        reverse_url(
            live_server,
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": index},
        )
    )


def _registered_course(user: User) -> Course:
    """A free course the learner is registered on."""
    course: Course = CourseFactory(access_config={"access_type": "free"})
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    return course


def _age_last_interaction(user: User, age: timedelta) -> datetime:
    """Backdate the stored interaction, since the server judges by its own clock."""
    earlier = timezone.now() - age
    LastInteraction._base_manager.filter(user=user).update(last_interaction_at=earlier)
    return earlier


def _box(locator: Locator) -> FloatRect:
    box = locator.bounding_box()
    assert box is not None
    return box


def _assert_outline_and_content_columns(page: Page, moment: str) -> None:
    """The outline keeps its 20rem column and the content sits to its right."""
    column = page.locator("dialog.side-panel-dialog[data-shell-navigation]")
    width = page.viewport_size["width"] if page.viewport_size else None
    step = f"columns {moment} at {width}px"
    expect(column, step).to_have_attribute("open", "")
    outline_box = _box(column)
    assert outline_box["width"] == 320, step
    content_box = _box(page.locator("#interface-main"))
    assert content_box["x"] >= outline_box["x"] + outline_box["width"], step


def _assert_columns_hold_around_the_warning(
    page: Page, seconds_until_warning: int
) -> None:
    """Expand the outline's first group, then check both columns around the warning."""
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    column = page.locator("dialog.side-panel-dialog[data-shell-navigation]")
    group_toggle = column.locator("button[aria-expanded]").first
    if group_toggle.get_attribute("aria-expanded") != "true":
        group_toggle.click()
    expect(group_toggle, "outline group expands").to_have_attribute(
        "aria-expanded", "true"
    )
    _assert_outline_and_content_columns(page, "before the warning")

    page.clock.fast_forward((seconds_until_warning + 5) * 1000)
    dialog = page.get_by_test_id("presence-dialog")
    expect(dialog, "warning beside the columns").to_be_visible()
    _assert_outline_and_content_columns(page, "during the warning")

    page.keyboard.press("Escape")
    expect(dialog, "Escape closes the warning").to_be_hidden()
    _assert_outline_and_content_columns(page, "after the warning")


def _start_the_course_from_its_home_page(
    page: Page, live_server: LiveServer, course: Course
) -> None:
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
    expect(page, "course home leads to the first topic").to_have_url(
        re.compile(r"/courses/.+/1/?$")
    )


def _assert_interactions_ping_on_a_throttle(page: Page, user: User) -> None:
    """One ping at once, then one more when the throttle window ends."""
    pings: list[str] = []

    def record(request: Request) -> None:
        if request.url.endswith("/interaction"):
            pings.append(request.url)

    # Ends any window the earlier key presses opened, and the one a pending ping
    # opens after it.
    page.clock.run_for(11_000)
    page.on("request", record)
    earlier = _age_last_interaction(user, timedelta(minutes=1))

    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.keyboard.press("a")
    page.keyboard.press("b")
    page.keyboard.press("c")
    assert len(pings) == 1, "the first key press pings at once"

    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        page.clock.fast_forward(5000)
    assert len(pings) == 2, "the throttled key presses send one more ping"
    assert LastInteraction._base_manager.get(user=user).last_interaction_at > earlier, (
        "the ping moves the last interaction"
    )
    page.remove_listener("request", record)


def _assert_a_click_into_an_iframe_pings_once(page: Page, user: User) -> None:
    """Document listeners never see a click inside an embedded frame."""
    pings: list[str] = []

    def record(request: Request) -> None:
        if request.url.endswith("/interaction"):
            pings.append(request.url)

    page.clock.run_for(6_000)
    page.evaluate(
        """() => {
            const frame = document.createElement("iframe");
            frame.id = "embedded";
            frame.srcdoc = "<p>embedded</p>";
            frame.style.cssText = "width:200px;height:100px;position:fixed;top:0;left:0;z-index:9999";
            document.body.appendChild(frame);
        }"""
    )
    paragraph = page.frame_locator("#embedded").locator("p")
    expect(paragraph).to_be_visible()
    _age_last_interaction(user, timedelta(minutes=1))
    page.on("request", record)

    with page.expect_response(lambda response: response.url.endswith("/interaction")):
        paragraph.click()

    assert len(pings) == 1, "a click into an iframe is one ping"
    page.remove_listener("request", record)
    # The frame holds keyboard focus, so later key presses would miss the page.
    page.evaluate("() => document.getElementById('embedded').remove()")


def _assert_boosted_next_takes_up_the_next_rule(page: Page) -> None:
    clock = page.get_by_test_id("presence-clock")
    expect(clock, "first topic's rule").to_have_attribute("data-timeout-seconds", "300")

    page.get_by_role("button", name="Next").click()

    expect(page).to_have_url(re.compile(r"/2/?$"))
    expect(clock, "second topic's rule").to_have_attribute(
        "data-timeout-seconds", "120"
    )


def _assert_the_warning_resets_on_a_key_or_escape(page: Page) -> None:
    dialog = page.get_by_test_id("presence-dialog")
    expect(dialog, "no warning on arrival").to_be_hidden()

    page.clock.fast_forward(65_000)
    expect(dialog, "warning opens on the new schedule").to_be_visible()
    expect(page.get_by_test_id("presence-still-here")).to_be_focused()

    page.keyboard.press("a")
    expect(dialog, "a key press closes the warning").to_be_hidden()
    # Thirty seconds on, a clock that had not started over would be inside its
    # warning again.
    page.clock.fast_forward(30_000)
    expect(dialog, "a key press restarts the clock").to_be_hidden()

    page.clock.fast_forward(40_000)
    expect(dialog, "warning opens again").to_be_visible()
    page.keyboard.press("Escape")
    expect(dialog, "Escape closes the warning").to_be_hidden()
    page.clock.fast_forward(30_000)
    expect(dialog, "Escape restarts the clock").to_be_hidden()


def _assert_the_warning_is_announced_once(page: Page) -> None:
    """One announcement at twenty seconds remaining, cleared on starting over."""
    region = page.get_by_test_id("presence-announcement")
    page.keyboard.press("a")

    page.clock.fast_forward(65_000)
    expect(page.get_by_test_id("presence-dialog")).to_be_visible()
    expect(region, "nothing announced before twenty seconds").to_have_text("")

    page.clock.fast_forward(37_000)
    expect(region, "announced at twenty seconds").not_to_have_text("")
    announced = region.text_content()
    assert announced
    page.clock.fast_forward(2_000)
    expect(region, "announced only once").to_have_text(announced)

    page.keyboard.press("a")
    expect(region, "starting over empties the announcement").to_have_text("")


def _assert_an_unenforced_page_has_no_clock(page: Page) -> None:
    exit_requests: list[str] = []

    def record(request: Request) -> None:
        if request.url.endswith("/auto-exit"):
            exit_requests.append(request.url)

    page.on("request", record)

    page.get_by_role("button", name="Next").click()

    expect(page).to_have_url(re.compile(r"/3/?$"))
    expect(page.get_by_test_id("presence-clock"), "no rule, no clock").to_have_count(0)
    page.clock.fast_forward(400_000)
    expect(page.get_by_test_id("presence-dialog")).to_have_count(0)
    assert exit_requests == [], "an unenforced page requests no exit"
    page.remove_listener("request", record)


def _assert_the_warning_closes_the_open_outline_for_good(
    page: Page, live_server: LiveServer, course: Course
) -> None:
    """On a phone the warning closes the outline sheet, and Enter on its button keeps it shut.

    Focus returns to the outline toggle during that key press, so the same Enter
    must not activate it and reopen the outline.
    """
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(_item_url(live_server, course, 2))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    toggle = page.get_by_role("button", name="Open course outline")
    toggle.click()
    outline = page.locator("dialog.side-panel-dialog[open]")
    expect(outline).to_have_count(1)

    page.clock.fast_forward(65_000)

    expect(page.get_by_test_id("presence-still-here")).to_be_focused()
    expect(outline, "the warning closes the outline").to_have_count(0)

    page.keyboard.press("Enter")

    expect(page.get_by_test_id("presence-dialog")).to_be_hidden()
    expect(toggle).to_be_focused()
    # Fires any timer a late reopen would use.
    page.clock.run_for(300)
    expect(toggle, "Enter does not reopen the outline").to_have_attribute(
        "aria-expanded", "false"
    )
    expect(outline).to_have_count(0)


def test_a_learner_reading_an_enforced_course_is_warned_and_carries_on(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    page = logged_in_page
    course = _registered_course(logged_in_user)
    ContentCollectionItemFactory(
        collection_object=course,
        child_object=TopicFactory(
            presence_timeout_seconds=300, presence_warning_seconds=60
        ),
        order=0,
    )
    part = CoursePartFactory()
    ContentCollectionItemFactory(collection_object=course, child_object=part, order=1)
    ContentCollectionItemFactory(
        collection_object=part,
        child_object=TopicFactory(
            presence_timeout_seconds=120, presence_warning_seconds=60
        ),
        order=0,
    )
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=2
    )
    page.set_viewport_size({"width": 1280, "height": 800})
    # Time flows as normal; the steps fast-forward it through each rule.
    page.clock.install()

    _start_the_course_from_its_home_page(page, live_server, course)
    _assert_columns_hold_around_the_warning(page, seconds_until_warning=240)
    _assert_interactions_ping_on_a_throttle(page, logged_in_user)
    _assert_a_click_into_an_iframe_pings_once(page, logged_in_user)
    _assert_boosted_next_takes_up_the_next_rule(page)
    _assert_the_warning_resets_on_a_key_or_escape(page)
    _assert_the_warning_is_announced_once(page)
    _assert_columns_hold_around_the_warning(page, seconds_until_warning=60)
    page.set_viewport_size({"width": 1920, "height": 1080})
    _assert_columns_hold_around_the_warning(page, seconds_until_warning=60)
    _assert_an_unenforced_page_has_no_clock(page)
    _assert_the_warning_closes_the_open_outline_for_good(page, live_server, course)


def _enforced_quiz_course(
    user: User, title: str, time_limit_minutes: int
) -> tuple[Course, Form]:
    """A one-question quiz under a two-minute presence rule, with the learner registered."""
    form: Form = FormFactory(
        title=f"{title} Quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        presence_timeout_seconds=120,
        presence_warning_seconds=60,
        time_limit_minutes=time_limit_minutes,
    )
    form_page = FormPageFactory(form=form, title="Page 1", order=0)
    question = FormQuestionFactory(
        form_page=form_page,
        question="What is 2+2?",
        type="multiple_choice",
        order=0,
        required=True,
    )
    QuestionOptionFactory(question=question, text="4", correct=True, order=0)
    QuestionOptionFactory(question=question, text="5", correct=False, order=1)
    course = course_with_form(form, title=title, slug=slugify(title))
    register_user_for_course(course, user)
    return course, form


def _start_quiz(page: Page, live_server: LiveServer, course: Course) -> None:
    page.goto(_item_url(live_server, course))
    # Follow the link without clicking it: a click is an interaction on the item
    # page, whose ping can reach the server after the test has aged the stored
    # interaction and so undo it.
    href = page.get_by_role(
        "link", name=re.compile(r"^(Start|Continue) Form$")
    ).get_attribute("href")
    assert href is not None
    page.goto(str(live_server.url) + href if href.startswith("/") else href)
    expect(page).to_have_url(re.compile(r"/fill_form/1$"))


def _assert_an_idle_topic_exits_to_the_dashboard_and_back_reloads_it(
    page: Page, live_server: LiveServer, course: Course, user: User
) -> None:
    page.goto(_item_url(live_server, course))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    _age_last_interaction(user, timedelta(minutes=5))

    page.clock.fast_forward(65_000)
    expect(page.get_by_test_id("presence-dialog")).to_be_visible()
    page.clock.fast_forward(60_000)

    expect(page, "idle topic exits to the dashboard").to_have_url(
        str(reverse_url(live_server, "learner_interface:dashboard"))
    )
    toast = page.locator("#toast-region-polite [data-severity=warning]")
    expect(toast).to_be_visible()
    expect(toast, "toast names the page").to_contain_text("Safety rules")
    page.clock.fast_forward(8_000)
    expect(toast, "the exit toast persists").to_be_visible()
    expect(toast.get_by_role("link", name=re.compile("Go back to"))).to_have_attribute(
        "href", re.compile(rf"/courses/{course.slug}/")
    )
    toast.get_by_role("button", name="Dismiss notification").click()
    expect(toast, "the exit toast dismisses").to_have_count(0)
    assert AutoExit.objects.count() == 1, "one exit recorded for the topic"

    page.go_back()

    expect(page.get_by_test_id("presence-clock"), "Back reloads").to_be_attached()
    expect(page).to_have_url(_item_url(live_server, course))
    placement = course.items.get()
    assert (
        LastInteraction._base_manager.get(user=user).collection_item_id == placement.pk
    ), "the reloaded topic records an interaction"


def _assert_an_idle_quiz_warns_about_the_unsaved_answer_and_stays_open(
    page: Page, live_server: LiveServer, course: Course, form: Form, user: User
) -> None:
    """The presence rule lapses long before the quiz's time limit."""
    prompts: list[Dialog] = []

    def record(prompt: Dialog) -> None:
        prompts.append(prompt)
        prompt.accept()

    page.on("dialog", record)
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
    _age_last_interaction(user, timedelta(minutes=5))

    page.clock.fast_forward(60_000)
    dialog = page.get_by_test_id("presence-dialog")
    expect(dialog).to_be_visible()
    expect(dialog, "warns of the unsaved answer").to_contain_text("haven't saved")
    page.clock.fast_forward(60_000)

    expect(page, "idle quiz exits to the dashboard").to_have_url(
        str(reverse_url(live_server, "learner_interface:dashboard"))
    )
    assert prompts == [], "the exit raises no Leave site prompt"
    assert AutoExit.objects.count() == 2, "one exit recorded for the quiz"
    sitting = FormProgress.objects.get(user=user, form=form)
    assert sitting.completed_time is None, "the sitting stays open"
    page.remove_listener("dialog", record)

    page.locator("#toast-region-polite").get_by_role(
        "link", name=re.compile("Go back to")
    ).click()

    expect(page, "toast link returns to the course").to_have_url(
        re.compile(rf"/courses/{course.slug}/")
    )


def _assert_a_quiz_out_of_time_submits_itself(
    page: Page, live_server: LiveServer, course: Course, form: Form, user: User
) -> None:
    """The time limit is due before the presence rule.

    This runs in real time, because the server decides when the time is up.
    """
    _start_quiz(page, live_server, course)
    FormProgress.objects.filter(user=user, form=form).update(
        start_time=timezone.now() - timedelta(seconds=57)
    )
    page.reload()
    expect(page.get_by_test_id("presence-clock")).to_be_attached()

    expect(page, "the quiz submits itself").to_have_url(
        re.compile(r"/1/complete$"), timeout=15000
    )
    sitting = FormProgress.objects.get(user=user, form=form)
    assert sitting.completed_time is not None, "the sitting is completed"


def test_an_idle_learner_is_exited_to_the_dashboard_and_can_come_back(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    page = logged_in_page
    topic_course = _registered_course(logged_in_user)
    ContentCollectionItemFactory(
        collection_object=topic_course,
        child_object=TopicFactory(
            title="Safety rules",
            presence_timeout_seconds=120,
            presence_warning_seconds=60,
        ),
        order=0,
    )
    long_course, long_form = _enforced_quiz_course(
        logged_in_user, "Long Exam", time_limit_minutes=30
    )
    short_course, short_form = _enforced_quiz_course(
        logged_in_user, "Short Exam", time_limit_minutes=1
    )
    page.clock.install()

    _assert_an_idle_topic_exits_to_the_dashboard_and_back_reloads_it(
        page, live_server, topic_course, logged_in_user
    )
    _assert_an_idle_quiz_warns_about_the_unsaved_answer_and_stays_open(
        page, live_server, long_course, long_form, logged_in_user
    )
    _assert_a_quiz_out_of_time_submits_itself(
        page, live_server, short_course, short_form, logged_in_user
    )


def test_an_idle_learner_on_a_logout_topic_is_signed_out_and_signing_in_returns_them(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    page = logged_in_page
    course = _registered_course(logged_in_user)
    # Inside a course part, so the outline has a group to expand.
    part = CoursePartFactory()
    ContentCollectionItemFactory(collection_object=course, child_object=part, order=0)
    ContentCollectionItemFactory(
        collection_object=part,
        child_object=TopicFactory(
            title="Safety rules",
            presence_timeout_seconds=120,
            presence_warning_seconds=60,
            presence_exit="logout",
        ),
        order=0,
    )
    page.set_viewport_size({"width": 1280, "height": 800})
    page.clock.install()
    page.goto(_item_url(live_server, course))
    expect(page.get_by_test_id("presence-clock")).to_be_attached()
    _age_last_interaction(logged_in_user, timedelta(minutes=5))

    page.clock.fast_forward(65_000)
    expect(
        page.get_by_test_id("presence-dialog"), "warns of the sign out"
    ).to_contain_text("sign you out")
    page.clock.fast_forward(60_000)

    expect(page, "idle learner is signed out").to_have_url(
        re.compile(r"/accounts/login/")
    )
    toast = page.locator("#toast-region-polite [data-severity=warning]")
    expect(toast, "toast names the page").to_contain_text("Safety rules")
    expect(page.get_by_text("Forgot your password?")).to_be_visible()

    page.locator("input[name=login]").fill(logged_in_user.email)
    page.locator("input[name=password]").fill("testpass")
    page.locator("form:has(input[name=password]) button[type=submit]").click()

    expect(page, "signing in returns to the course").to_have_url(
        re.compile(rf"/courses/{course.slug}/")
    )
    _assert_columns_hold_around_the_warning(page, seconds_until_warning=60)

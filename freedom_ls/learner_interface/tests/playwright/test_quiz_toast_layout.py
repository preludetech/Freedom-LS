"""Browser flow for where a toast sits on the quiz runner and elsewhere."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.form_engine.factories import (
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormStrategy,
    QuestionOption,
)
from freedom_ls.learner_interface.tests.helpers import (
    course_with_single_question_form,
)
from freedom_ls.learner_management.tests.helpers import register_user_for_course

from .helpers import answer_multiple_choice_question, navigate_to_form, start_form

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

RUNNER_BODY_SCROLL_HEIGHT = """() =>
    document.querySelector('#runner-page-form').closest('.overflow-y-auto').scrollHeight
"""

# Whether, with the body scrolled to its end, a click in the middle of the option
# with this text would land on the option and not on whatever covers it.
OPTION_IS_HITTABLE_AT_END_OF_SCROLL = """(text) => {
    const body = document.querySelector('#runner-page-form').closest('.overflow-y-auto');
    body.scrollTop = body.scrollHeight;
    const option = [...body.querySelectorAll('label')].find(
        (label) => label.textContent.trim() === text,
    );
    const box = option.getBoundingClientRect();
    const hit = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
    return option.contains(hit);
}"""


def test_a_toast_sits_above_the_runner_footer_and_at_the_bottom_elsewhere(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """On the quiz runner a toast clears the sticky footer, so the footer's
    buttons stay visible and clickable at phone width. Off the runner it sits at
    the bottom of the viewport.
    """
    page = logged_in_page
    page.set_viewport_size({"width": 375, "height": 667})
    course = course_with_single_question_form(
        "Toast Layout Course", "toast-layout", required=True
    )
    Form.objects.filter(title="Toast Layout Course Form").update(
        strategy=FormStrategy.QUIZ, quiz_pass_percentage=50
    )
    QuestionOption.objects.filter(
        question__form_page__form__title="Toast Layout Course Form", text="Alpha"
    ).update(correct=True)
    register_user_for_course(course, logged_in_user)

    navigate_to_form(page, live_server, course)
    start_form(page)
    answer_multiple_choice_question(page, "Alpha")

    page.evaluate(
        "(detail) => window.dispatchEvent(new CustomEvent('show-toast', {detail}))",
        {"message": "Heads up", "severity": "warning", "persistent": True},
    )
    toast = page.locator("#toast-region-polite").get_by_text("Heads up")
    expect(toast).to_be_visible()

    footer = page.locator("[x-data='stickyFooterOffset']").locator("..")
    submit = page.get_by_role("button", name="Next")
    footer_box = footer.bounding_box()
    toast_box = toast.bounding_box()
    assert footer_box is not None
    assert toast_box is not None
    assert toast_box["y"] + toast_box["height"] <= footer_box["y"] + 1, (
        f"toast {toast_box} overlaps the footer {footer_box}"
    )
    assert footer_box["y"] - (toast_box["y"] + toast_box["height"]) < 40, (
        f"toast {toast_box} is not beside the footer {footer_box}"
    )
    expect(submit).to_be_visible()
    submit.click()
    expect(page.get_by_role("dialog", name="Ready to submit?")).to_be_visible()
    page.keyboard.press("Escape")

    page.goto(
        str(
            reverse_url(
                live_server,
                "learner_interface:course_home",
                kwargs={"course_slug": course.slug},
            )
        )
    )
    page.evaluate(
        "(detail) => window.dispatchEvent(new CustomEvent('show-toast', {detail}))",
        {"message": "Heads up again", "severity": "warning", "persistent": True},
    )
    toast = page.locator("#toast-region-polite").get_by_text("Heads up again")
    expect(toast).to_be_visible()
    toast_box = toast.bounding_box()
    assert toast_box is not None
    viewport_height = page.evaluate("() => window.innerHeight")
    assert viewport_height - (toast_box["y"] + toast_box["height"]) < 40


def test_answers_under_timer_toasts_can_be_scrolled_clear_on_a_phone(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """Persistent toasts used to cover the last answer options at full scroll,
    leaving them unclickable. The runner body now makes room for the toasts
    while they show, and gives it back when they are closed.
    """
    page = logged_in_page
    page.set_viewport_size({"width": 375, "height": 667})
    # No slide-in, so a toast is where it will stay as soon as it shows.
    page.emulate_media(reduced_motion="reduce")
    course = course_with_single_question_form("Toast Room Course", "toast-room")
    form_page = FormPage.objects.get(form__title="Toast Room Course Form")
    for order in range(1, 6):
        question = FormQuestionFactory(
            form_page=form_page, question=f"Question {order}", order=order
        )
        QuestionOptionFactory(question=question, text=f"Yes {order}", order=0)
        QuestionOptionFactory(question=question, text=f"No {order}", order=1)
    register_user_for_course(course, logged_in_user)

    navigate_to_form(page, live_server, course)
    start_form(page)
    height_without_toasts = page.evaluate(RUNNER_BODY_SCROLL_HEIGHT)

    messages = (
        "5 minutes left. When time runs out, your saved answers are submitted.",
        "1 minute left. This page is saved and submitted when time runs out.",
    )
    for count, message in enumerate(messages, start=1):
        page.evaluate(
            "(detail) => window.dispatchEvent(new CustomEvent('show-toast', {detail}))",
            {"message": message, "severity": "warning", "persistent": True},
        )
        expect(page.get_by_text(message)).to_be_visible()
        for option in ("Yes 5", "No 5"):
            page.wait_for_function(
                OPTION_IS_HITTABLE_AT_END_OF_SCROLL, arg=option, timeout=5000
            )
            answer_multiple_choice_question(page, option)
            expect(page.get_by_label(option)).to_be_checked()
        assert page.get_by_role("button", name="Dismiss notification").count() == count

    for button in page.get_by_role("button", name="Dismiss notification").all()[::-1]:
        button.click()
    page.wait_for_function(
        f"(height) => ({RUNNER_BODY_SCROLL_HEIGHT})() === height",
        arg=height_without_toasts,
        timeout=5000,
    )

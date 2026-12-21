"""Browser flow for where a toast sits on the quiz runner and elsewhere."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.form_engine.models import Form, FormStrategy, QuestionOption
from freedom_ls.learner_interface.tests.helpers import (
    course_with_single_question_form,
)
from freedom_ls.learner_management.tests.helpers import register_user_for_course

from .helpers import answer_multiple_choice_question, navigate_to_form, start_form

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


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

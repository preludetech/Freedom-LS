"""Applying again after a decline and after withdrawing, in a real browser.

Focus handling, the Tab trap and Escape in the withdraw dialog are browser
behaviour that no pytest client test can prove.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect
from pytest_django.fixtures import SettingsWrapper
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site

from freedom_ls.accounts.models import User
from freedom_ls.base.page_links import page_link
from freedom_ls.conftest import reverse_url
from freedom_ls.tests.app_guards import app_not_installed
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

if app_not_installed("freedom_ls.course_applications"):
    pytest.skip("course_applications not installed", allow_module_level=True)
if app_not_installed("freedom_ls.learner_interface"):
    pytest.skip("learner_interface not installed", allow_module_level=True)

from freedom_ls.course_applications.factories import CourseApplicationFactory
from freedom_ls.course_applications.models import CourseApplication
from freedom_ls.course_applications.tests.helpers import gated_course_with_form

_PAGE_ONE_URL = re.compile(r"/application/.+/page/1/")


@pytest.fixture(autouse=True)
def _terms_not_required(settings: SettingsWrapper) -> None:
    """Consent would add checkboxes to the details step that the flow does not tick."""
    settings.REQUIRE_TERMS_ACCEPTANCE = False


def _apply_again_from_a_declined_row(
    live_server: LiveServer, page: Page, user: User, rejected: CourseApplication
) -> None:
    """A declined row leads to Apply again only through its Details page, and
    applying again leaves the declined application as it was."""
    dashboard_url = f"{live_server.url}{page_link('dashboard')}"
    panel = page.locator("#applications-page")

    page.goto(dashboard_url)
    expect(
        panel.get_by_text("Declined", exact=True), "declined row on the dashboard"
    ).to_be_visible()
    expect(
        panel.get_by_role("link", name="Apply again"), "Apply again on the declined row"
    ).to_have_count(0)
    panel.get_by_role("link", name="Details").click()
    page.get_by_role("link", name="Apply again").click()

    expect(page, "Apply again after a decline lands on page 1").to_have_url(
        _PAGE_ONE_URL
    )
    page.goto(dashboard_url)
    expect(
        panel.get_by_text("Declined", exact=True), "declined row after applying again"
    ).to_have_count(0)
    expect(
        panel.get_by_text("Not submitted"), "new draft on the dashboard"
    ).to_be_visible()
    assert CourseApplication.objects.filter(user=user).count() == 2, (
        "applying again after a decline did not add one application"
    )
    assert CourseApplication.objects.get(pk=rejected.pk).state == "rejected", (
        "applying again changed the declined application"
    )


def _withdraw_through_the_dialog_and_apply_again(
    live_server: LiveServer, page: Page, application: CourseApplication
) -> None:
    """The dialog keeps focus to itself, Escape gives it back, and a withdrawn
    application offers a new one."""
    page.goto(
        reverse_url(
            live_server, "course_applications:status", kwargs={"pk": application.pk}
        )
    )
    dialog = page.get_by_role("dialog")
    trigger = page.get_by_role("button", name="Withdraw application")

    trigger.click()

    expect(dialog, "confirm dialog opens").to_be_visible()
    expect(
        dialog.get_by_role("button", name="Keep application"),
        "Keep application focused on open",
    ).to_be_focused()

    # Tab from the last control wraps to the first instead of leaving the dialog.
    page.keyboard.press("Tab")
    expect(
        dialog.get_by_role("button", name="Withdraw application"),
        "Tab moves to Withdraw",
    ).to_be_focused()
    page.keyboard.press("Tab")
    expect(
        dialog.get_by_role("button", name="Keep application"),
        "Tab wraps to Keep application",
    ).to_be_focused()

    page.keyboard.press("Escape")

    expect(dialog, "Escape closes the dialog").to_be_hidden()
    expect(trigger, "focus returns to the trigger").to_be_focused()

    trigger.click()
    dialog.get_by_role("button", name="Withdraw application").click()

    expect(
        page.get_by_role("heading", name="You withdrew your application"),
        "withdrawn heading",
    ).to_be_visible()

    page.get_by_role("link", name="Apply again").click()

    expect(page, "Apply again after withdrawing lands on page 1").to_have_url(
        _PAGE_ONE_URL
    )
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)


@pytest.mark.playwright
# transaction=True so the Playwright browser (separate connection) sees committed data
@pytest.mark.django_db(transaction=True)
def test_a_learner_applies_again_after_a_decline_and_after_withdrawing(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
    mock_site_context: Site,
) -> None:
    declined_course, _form = gated_course_with_form()
    rejected = CourseApplicationFactory(
        user=logged_in_user, course=declined_course, rejected=True
    )

    _apply_again_from_a_declined_row(
        live_server, logged_in_page, logged_in_user, rejected
    )

    # Created only now, so the dashboard and count checks above see one course.
    open_course, _open_form = gated_course_with_form()
    open_application = CourseApplicationFactory(user=logged_in_user, course=open_course)

    _withdraw_through_the_dialog_and_apply_again(
        live_server, logged_in_page, open_application
    )

"""A phone question on the application form, in a real browser: the country
picker, the refusal that hands back the typed number and the chosen country,
and the page layout."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.form_engine.factories import FormQuestionFactory
from freedom_ls.tests.app_guards import app_not_installed
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

if app_not_installed("freedom_ls.course_applications"):
    pytest.skip("course_applications not installed", allow_module_level=True)

from ..helpers import gated_course_with_form


def _check_the_hint_starts_on_the_country_the_picker_shows(
    page: Page, form_page_url: str
) -> None:
    # A page of its own, because the script stays on the page it is added to.
    restoring_page = page.context.new_page()
    # A browser restoring the form after a reload moves the picker before the
    # hint starts and fires no change event. Doing the same here, as the picker
    # is parsed, does not depend on which browsers restore a select.
    restoring_page.add_init_script(
        """
        new MutationObserver(() => {
            const picker = document.querySelector('select[name^="phone_country_"]');
            if (picker && picker.querySelector('option[value="GB"]')) {
                picker.value = "GB";
            }
        }).observe(document, { childList: true, subtree: true });
        """
    )

    restoring_page.goto(form_page_url)

    expect(
        restoring_page.get_by_label("Country").locator("option:checked"),
        "picker moved before the hint started",
    ).to_have_text("United Kingdom (+44)")
    expect(
        restoring_page.get_by_text("For example:"),
        "example hint for the picker's starting country",
    ).to_have_text("For example: 7400 123456")
    restoring_page.close()


def _check_the_locale_preselects_and_the_hint_follows_the_picker(page: Page) -> None:
    country = page.get_by_label("Country")
    hint = page.get_by_text("For example:")
    expect(
        country.locator("option:checked"), "country chosen from the locale"
    ).to_have_text("South Africa (+27)")
    expect(hint, "example hint for the locale's country").to_have_text(
        "For example: 71 123 4567"
    )
    country.select_option("GB")
    expect(hint, "example hint after choosing GB").to_have_text(
        "For example: 7400 123456"
    )
    country.select_option("")
    expect(hint, "example hint with no country chosen").to_be_hidden()


def _check_a_national_number_without_a_country_is_refused(page: Page) -> None:
    page.get_by_label("Your name").fill("Ada Lovelace")
    page.get_by_label("Phone number").fill("82 123 4567")
    page.get_by_role("button", name="Next").click()

    expect(
        page.get_by_text("Choose a country, or start the number"),
        "refusal of a number with no country",
    ).to_be_visible()
    expect(
        page.get_by_label("Phone number"), "number handed back after the refusal"
    ).to_have_value("82 123 4567")
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)


def _check_a_leading_zero_is_refused(page: Page) -> None:
    page.get_by_label("Country").select_option("ZA")
    page.get_by_label("Phone number").fill("082 123 4567")
    page.get_by_role("button", name="Next").click()

    expect(
        page.get_by_text("Leave out the 0 at the start"), "leading-0 refusal"
    ).to_be_visible()


def _check_the_number_is_reviewed_and_kept_for_editing(page: Page) -> None:
    page.get_by_label("Phone number").fill("82 123 4567")
    page.get_by_role("button", name="Next").click()
    expect(
        page.get_by_label("Upload your ID"), "accepted number moves to the next page"
    ).to_be_visible()
    page.get_by_role("button", name="Next").click()

    expect(
        page.get_by_text("+27 82 123 4567"), "number on the review page"
    ).to_be_visible()

    page.get_by_role("link", name="Edit About you").click()

    expect(
        page.get_by_label("Country").locator("option:checked"),
        "country kept after editing",
    ).to_have_text("South Africa (+27)")
    expect(
        page.get_by_label("Phone number"), "number kept after editing"
    ).to_have_value("82 123 4567")
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)


@pytest.mark.playwright
@pytest.mark.browser_context_args(locale="en-ZA")
# transaction=True so the Playwright browser (separate connection) sees committed data
@pytest.mark.django_db(transaction=True)
def test_an_applicant_gives_a_phone_number_with_a_country(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    course, form = gated_course_with_form()
    FormQuestionFactory(
        form_page=form.pages.get(order=0),
        type="phone",
        order=10,
        question="Your phone number",
        required=False,
    )

    logged_in_page.goto(
        reverse_url(
            live_server,
            "course_applications:apply",
            kwargs={"course_slug": course.slug},
        )
    )
    expect(
        logged_in_page.get_by_label("Country"), "applying lands on the phone question"
    ).to_be_visible()

    _check_the_hint_starts_on_the_country_the_picker_shows(
        logged_in_page, logged_in_page.url
    )
    _check_the_locale_preselects_and_the_hint_follows_the_picker(logged_in_page)
    _check_a_national_number_without_a_country_is_refused(logged_in_page)
    _check_a_leading_zero_is_refused(logged_in_page)
    _check_the_number_is_reviewed_and_kept_for_editing(logged_in_page)

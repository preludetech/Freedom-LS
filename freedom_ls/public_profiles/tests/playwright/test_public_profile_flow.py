"""Browser flow for the public profile: a learner fills in their page, switches
it on, a visitor opens the link, and the learner switches it off."""

from __future__ import annotations

import re
from typing import cast

import pytest
from playwright.sync_api import Browser, Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.public_profiles.factories import (
    CityFactory,
    SitePublicProfileConfigFactory,
)
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_no_horizontal_overflow,
    no_console_errors,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


@pytest.fixture
def learner(live_server_site: Site, mock_site_context: Site) -> User:
    SitePublicProfileConfigFactory(enabled=True)
    CityFactory(name="Stellenbosch", region="Western Cape")
    CityFactory(name="Stellenrus", region="Free State")
    user = cast(User, UserFactory(first_name="Ada", last_name="Lovelace"))
    LearnerFactory(user=user)
    return user


def _fill_about(page: Page) -> None:
    form = page.locator("#public-profile-about-form")
    form.get_by_label("Blurb").fill("I map water points.")
    form.get_by_label("Open to work").check()
    page.locator("#public-profile-about-form-submit").click()
    expect(page.get_by_text("About saved.")).to_be_visible()


def _fill_place(page: Page) -> None:
    page.get_by_role("link", name="Edit", exact=True).click()
    dialog = page.locator("#app-modal")
    old_search = dialog.get_by_role("combobox", name="City").element_handle()
    dialog.get_by_label("Country").select_option(label="South Africa")
    # Changing the country redraws the fields, and typing into the old search
    # box would be lost.
    old_search.wait_for_element_state("hidden")
    dialog.get_by_role("combobox", name="City").press_sequentially("Stellen")
    dialog.get_by_role("listbox").get_by_role(
        "option", name="Stellenbosch, Western Cape"
    ).click()
    dialog.get_by_label("Willing to move").check()
    dialog.get_by_role("button", name="Save").click()
    expect(dialog, "the place dialog stayed open").to_be_hidden()
    # The province was never chosen: saving filled it in from the city.
    for value in ("Western Cape", "Stellenbosch"):
        expect(page.get_by_role("definition").filter(has_text=value)).to_be_visible()


def _add_current_job(page: Page) -> None:
    page.get_by_role("link", name="Add work experience").click()
    dialog = page.locator("#app-modal")
    dialog.get_by_label("Job title").fill("Survey assistant")
    organisation = dialog.get_by_label("Organisation name")
    organisation.fill("Karoo Mapping")
    self_employed = dialog.get_by_label("Self-employed")

    self_employed.check()

    expect(organisation, "ticked box left the name usable").to_be_disabled()
    expect(organisation, "ticked box left the name filled").to_have_value("")
    self_employed.uncheck()
    organisation.fill("Karoo Mapping")
    dialog.get_by_label("Start date month").select_option(label="March")
    dialog.get_by_label("Start date year").select_option("2024")
    end_month = dialog.get_by_label("End date month")
    end_year = dialog.get_by_label("End date year")
    end_month.select_option(label="February")
    end_year.select_option("2025")

    dialog.get_by_label("I work here now").check()

    for select in (end_month, end_year):
        expect(select, "ticked box left the end date usable").to_be_disabled()
        expect(select, "ticked box left the end date filled").to_have_value("")
    dialog.get_by_role("button", name="Add", exact=True).click()

    expect(dialog, "the dialog stayed open after the save").to_be_hidden()
    expect(page.get_by_text(re.compile("Mar 2024 to now"))).to_be_visible()


def _fill_links(page: Page) -> None:
    page.locator("#public-profile-links-form").get_by_label("LinkedIn").fill(
        "linkedin.com/in/ada"
    )
    page.locator("#public-profile-links-form-submit").click()
    expect(page.get_by_text("Links saved.")).to_be_visible()


def _add_other_link(page: Page) -> None:
    page.get_by_role("link", name="Add link").click()
    dialog = page.locator("#app-modal")
    dialog.get_by_label("Label").fill("Portfolio")
    dialog.get_by_label("Address").fill("example.com/portfolio")
    dialog.get_by_role("button", name="Add", exact=True).click()
    expect(dialog, "the dialog stayed open after the save").to_be_hidden()
    expect(page.get_by_text("https://example.com/portfolio")).to_be_visible()


def _switch_on(page: Page) -> str:
    """Switch the page on and return its link."""
    page.get_by_role("link", name="Switch on").click()
    dialog = page.locator("#app-modal")
    dialog.get_by_label("Your link").fill("ada-lovelace")
    dialog.get_by_role("button", name="Switch on").click()
    expect(dialog, "the switch on dialog stayed open").to_be_hidden()
    link = page.get_by_test_id("public-link")
    expect(link).to_have_text(re.compile("/p/ada-lovelace/$"))
    return link.inner_text()


def _assert_stale_tab_catches_up(stale_tab: Page, link: str) -> None:
    """Pressing the switch in a tab that still reads Off refuses, and shows the
    page's real state behind the refusal."""
    public_link = stale_tab.get_by_test_id("public-link")
    expect(public_link).to_have_count(0)
    stale_tab.get_by_role("link", name="Switch on").click()
    dialog = stale_tab.locator("#app-modal")
    dialog.get_by_label("Your link").fill("another-link")
    dialog.get_by_role("button", name="Switch on").click()

    expect(public_link, "the section still reads Off").to_have_text(link)
    expect(dialog, "the refusal closed").to_be_visible()
    expect(dialog.get_by_label("Your link")).to_have_count(0)
    stale_tab.keyboard.press("Escape")
    expect(dialog, "the refusal stayed open").to_be_hidden()


def _assert_fits_every_viewport(page: Page) -> None:
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)


def test_a_learner_publishes_their_profile_and_takes_it_down(
    page: Page, browser: Browser, live_server: LiveServer, learner: User
) -> None:
    sign_in(page, live_server, learner)
    visitor_context = browser.new_context()
    visitor = visitor_context.new_page()
    with no_console_errors(page):
        page.goto(
            reverse_url(
                live_server,
                "accounts:account_profile",
                kwargs={"path_string": "public-profile"},
            )
        )
        _fill_about(page)
        _fill_place(page)
        _add_current_job(page)
        _fill_links(page)
        _add_other_link(page)
        stale_tab = page.context.new_page()
        stale_tab.goto(page.url)
        link = _switch_on(page)

        assert_canvas_holds_only_boxes(page)
        _assert_fits_every_viewport(page)

    # Outside the console guard: the browser logs the refusal's 422.
    _assert_stale_tab_catches_up(stale_tab, link)
    stale_tab.close()

    with no_console_errors(visitor):
        visitor.goto(link)

        for test_id, text in (
            ("public-profile-name", "Ada Lovelace"),
            ("public-profile-open-to-work", "Open to work"),
            ("public-profile-place", "Stellenbosch, Western Cape, South Africa"),
            ("public-profile-willing-to-move", "Willing to move"),
            ("public-profile-blurb", "I map water points."),
            ("public-profile-work-experience", "Survey assistant"),
        ):
            expect(visitor.get_by_test_id(test_id)).to_contain_text(text)
        expect(
            visitor.get_by_test_id("public-profile-links").get_by_role(
                "link", name="LinkedIn"
            )
        ).to_have_attribute("href", "https://linkedin.com/in/ada")
        expect(
            visitor.get_by_test_id("public-profile-links").get_by_role(
                "link", name="Portfolio"
            )
        ).to_have_attribute("href", "https://example.com/portfolio")
        _assert_fits_every_viewport(visitor)

    with no_console_errors(page):
        page.get_by_role("button", name="Switch off").click()
        expect(page.get_by_test_id("public-link")).to_have_count(0)

    response = visitor.reload()

    assert response is not None
    assert response.status == 404
    visitor_context.close()

"""Browser tests for signing in: the login form, and a page that needs a session."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.tests.playwright_fixtures import _LOGGED_IN_PASSWORD, _login_via_ui

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def test_an_email_verified_user_signs_in_through_the_login_form(
    page: Page, live_server: LiveServer, logged_in_user: User
) -> None:
    """The login form takes an email-verified user's email and password and lets them in."""
    _login_via_ui(page, live_server, str(logged_in_user.email), _LOGGED_IN_PASSWORD)


def test_a_signed_in_page_opens_a_page_that_needs_sign_in(
    logged_in_page: Page, live_server: LiveServer
) -> None:
    """A page behind login opens directly, with no detour through the login form."""
    # The account area opens on Personal details for a signed-in user; an anonymous
    # visitor is sent to the login form instead.
    profile_url = reverse_url(live_server, "accounts:account_profile")
    personal_details_url = reverse_url(
        live_server,
        "accounts:account_profile",
        kwargs={"path_string": "personal-details"},
    )
    logged_in_page.goto(profile_url)
    expect(logged_in_page).to_have_url(personal_details_url)


def test_the_login_form_shows_and_hides_the_typed_password(
    page: Page, live_server: LiveServer, live_server_site: object
) -> None:
    """The show/hide button flips the password input between masked and plain text."""
    page.goto(reverse_url(live_server, "account_login"))
    password = page.get_by_label(re.compile(r"^Password"))
    show_button = page.get_by_role("button", name="Show password")
    password.fill("typed-secret")  # pragma: allowlist secret

    expect(password).to_have_attribute("type", "password")
    expect(show_button).to_be_visible()

    show_button.click()

    expect(password).to_have_attribute("type", "text")
    expect(password).to_have_value("typed-secret")
    hide_button = page.get_by_role("button", name="Hide password")
    expect(hide_button).to_be_visible()
    expect(hide_button.locator('svg[data-icon="hide_password"]')).to_be_visible()
    expect(page.locator('span[aria-live="polite"]')).to_have_text(
        "Your password is shown"
    )

    hide_button.click()

    expect(password).to_have_attribute("type", "password")
    expect(page.get_by_role("button", name="Show password")).to_be_visible()
    expect(page.locator('span[aria-live="polite"]')).to_have_text(
        "Your password is hidden"
    )

    password.focus()
    page.keyboard.press("Tab")
    expect(page.get_by_role("button", name="Show password")).to_be_focused()
    page.keyboard.press("Enter")
    expect(password).to_have_attribute("type", "text")
    page.keyboard.press("Space")
    expect(password).to_have_attribute("type", "password")

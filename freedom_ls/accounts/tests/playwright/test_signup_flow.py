"""Browser tests for the signup page."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.conftest import reverse_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def test_each_signup_password_field_shows_and_hides_on_its_own(
    page: Page, live_server: LiveServer, live_server_site: object
) -> None:
    """Showing the first password leaves the confirmation masked."""
    page.goto(reverse_url(live_server, "account_signup"))
    password1 = page.locator("input[name=password1]")
    password2 = page.locator("input[name=password2]")
    password1.fill("typed-secret")  # pragma: allowlist secret
    password2.fill("typed-secret")  # pragma: allowlist secret
    buttons = page.get_by_role("button", name=re.compile(r"^(Show|Hide) password$"))
    expect(buttons).to_have_count(2)

    buttons.nth(0).click()

    expect(password1).to_have_attribute("type", "text")
    expect(password2).to_have_attribute("type", "password")
    expect(buttons.nth(1)).to_have_accessible_name("Show password")

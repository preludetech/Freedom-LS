"""Browser tests for the password rules on the signup page."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.test.utils import override_settings

from freedom_ls.accounts.tests.password_validators import EMAIL_SIMILARITY_VALIDATORS
from freedom_ls.conftest import reverse_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


@override_settings(AUTH_PASSWORD_VALIDATORS=EMAIL_SIMILARITY_VALIDATORS)
def test_signup_rules_are_visible_before_typing_and_describe_the_input(
    page: Page, live_server: LiveServer, live_server_site: object
) -> None:
    """Also covers the tight list: each row once picked up the site-wide list item
    padding, leaving the rules far apart. The list keeps its own space above the field."""
    page.goto(reverse_url(live_server, "account_signup"))
    rules = page.locator("#password-rules")
    expect(rules).to_be_visible()
    expect(rules).to_have_css("margin-bottom", "4px")
    first_row = rules.locator("li").first
    expect(first_row).to_have_css("padding-top", "0px")
    expect(first_row).to_have_css("padding-bottom", "0px")
    first_rule = first_row.inner_text()

    password1 = page.locator("input[name=password1]")

    expect(password1).to_have_attribute("aria-describedby", "password-rules")
    assert first_rule
    description = page.evaluate(
        "el => document.getElementById(el.getAttribute('aria-describedby')).textContent",
        password1.element_handle(),
    )
    assert first_rule in description

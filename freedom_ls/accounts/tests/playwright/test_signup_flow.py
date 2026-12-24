"""Browser flow for the password fields on the signup page."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.test.utils import override_settings

from freedom_ls.accounts.tests.password_validators import EMAIL_SIMILARITY_VALIDATORS
from freedom_ls.conftest import reverse_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def _check_the_rules_show_before_typing_in_a_tight_list(page: Page) -> None:
    """Each row once picked up the site-wide list item padding, leaving the rules
    far apart. The list keeps its own space above the field."""
    rules = page.locator("#password-rules")
    expect(rules, "rules: hidden before typing").to_be_visible()
    expect(rules, "rules: no space above the field").to_have_css("margin-bottom", "4px")
    first_row = rules.locator("li").first
    expect(first_row, "rules: rows padded above").to_have_css("padding-top", "0px")
    expect(first_row, "rules: rows padded below").to_have_css("padding-bottom", "0px")


def _check_each_password_field_shows_and_hides_on_its_own(page: Page) -> None:
    password1 = page.locator("input[name=password1]")
    password2 = page.locator("input[name=password2]")
    password1.fill("typed-secret")  # pragma: allowlist secret
    password2.fill("typed-secret")  # pragma: allowlist secret
    buttons = page.get_by_role("button", name=re.compile(r"^(Show|Hide) password$"))
    expect(buttons, "toggles: not one per password field").to_have_count(2)

    buttons.nth(0).click()

    expect(password1, "toggles: first field not shown").to_have_attribute(
        "type", "text"
    )
    expect(password2, "toggles: confirmation shown too").to_have_attribute(
        "type", "password"
    )
    expect(
        buttons.nth(1), "toggles: confirmation button changed"
    ).to_have_accessible_name("Show password")


@override_settings(AUTH_PASSWORD_VALIDATORS=EMAIL_SIMILARITY_VALIDATORS)
def test_a_visitor_reads_the_password_rules_and_checks_what_they_typed(
    page: Page, live_server: LiveServer, live_server_site: object
) -> None:
    page.goto(reverse_url(live_server, "account_signup"))

    _check_the_rules_show_before_typing_in_a_tight_list(page)
    _check_each_password_field_shows_and_hides_on_its_own(page)

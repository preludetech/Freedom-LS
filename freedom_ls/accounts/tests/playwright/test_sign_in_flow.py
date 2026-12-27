"""Browser flow for signing in through the login form."""

from __future__ import annotations

import re
from urllib.parse import unquote_plus

import pytest
from playwright.sync_api import Browser, Locator, Page, Route, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.models import User
from freedom_ls.accounts.tests.playwright_fixtures import (
    LOGGED_IN_PASSWORD,
    login_via_ui,
)
from freedom_ls.conftest import reverse_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def _password_input(page: Page) -> Locator:
    # The anchor keeps the show/hide button, labelled "Show password", out of the match.
    return page.get_by_label(re.compile(r"^Password"))


def _check_the_button_shows_and_hides(page: Page) -> None:
    password = _password_input(page)
    show_button = page.get_by_role("button", name="Show password")
    live_region = page.locator('span[aria-live="polite"]')
    password.fill("typed-secret")  # pragma: allowlist secret

    expect(password, "toggle: not masked on load").to_have_attribute("type", "password")
    expect(show_button, "toggle: no show button").to_be_visible()

    show_button.click()

    expect(password, "toggle: not shown").to_have_attribute("type", "text")
    expect(password, "toggle: value lost").to_have_value("typed-secret")
    hide_button = page.get_by_role("button", name="Hide password")
    expect(hide_button, "toggle: no hide button").to_be_visible()
    expect(
        hide_button.locator('svg[data-icon="hide_password"]'), "toggle: no hide icon"
    ).to_be_visible()
    expect(live_region, "toggle: showing not announced").to_have_text(
        "Your password is shown"
    )

    hide_button.click()

    expect(password, "toggle: not masked again").to_have_attribute("type", "password")
    expect(show_button, "toggle: show button not back").to_be_visible()
    expect(live_region, "toggle: hiding not announced").to_have_text(
        "Your password is hidden"
    )


def _check_the_button_works_from_the_keyboard(page: Page) -> None:
    password = _password_input(page)
    password.focus()
    page.keyboard.press("Tab")
    expect(
        page.get_by_role("button", name="Show password"),
        "keyboard: Tab does not reach the button",
    ).to_be_focused()
    page.keyboard.press("Enter")
    expect(password, "keyboard: Enter did not show").to_have_attribute("type", "text")
    page.keyboard.press("Space")
    expect(password, "keyboard: Space did not mask").to_have_attribute(
        "type", "password"
    )


def _check_a_mouse_click_keeps_the_caret(page: Page) -> None:
    """A click on the button keeps focus and the caret in the input, so typing
    continues where the caret was."""
    password = _password_input(page)
    password.fill("abcdef")  # pragma: allowlist secret
    password.evaluate("input => input.setSelectionRange(3, 3)")
    page.get_by_role("button", name="Show password").click()
    # Typing straight after the click, then again once any timer or frame has
    # run: a deferred caret restore would fire between the two and pull the
    # caret back.
    page.keyboard.type("XY")
    page.clock.run_for(300)
    page.keyboard.type("Z")
    expect(password, "caret: typing did not continue in place").to_have_value(
        "abcXYZdef"
    )
    expect(password, "caret: not shown").to_have_attribute("type", "text")
    expect(password, "caret: input lost focus").to_be_focused()
    page.get_by_role("button", name="Hide password").click()
    expect(password, "caret: not masked again").to_have_attribute("type", "password")


def _check_the_password_is_masked_at_submit(page: Page) -> None:
    """The input is masked while the login request is in flight, and masked by a
    direct assignment inside the form's submit event: the browser reads the field
    for password saving then, and Alpine's own `:type` binding applies in a
    microtask that a test listener running after mask() would already see. So
    the step records `.type = ...` assignments made while the submit event is
    dispatching; Alpine's binding uses setAttribute and never shows up there."""
    password = _password_input(page)
    password.fill("typed-secret")  # pragma: allowlist secret
    login_post = re.compile(r"/accounts/login/")
    posted: list[str] = []

    def answer_post_without_navigating(route: Route) -> None:
        # A 204 keeps the page in place, so the input can be inspected after submit.
        posted.append(route.request.post_data or "")
        route.fulfill(status=204)

    page.route(login_post, answer_post_without_navigating, times=1)
    page.get_by_label(re.compile(r"^(Email|Username|Login)")).first.fill(
        "someone@example.com"
    )
    page.get_by_role("button", name="Show password").click()
    expect(password, "submit: not shown before submitting").to_have_attribute(
        "type", "text"
    )
    page.evaluate(
        """() => {
            const input = document.querySelector('input[name=password]');
            const typeProperty = Object.getOwnPropertyDescriptor(
                HTMLInputElement.prototype, 'type'
            );
            window.__typeAssignedDuringSubmit = [];
            let submitting = false;
            Object.defineProperty(input, 'type', {
                get() { return typeProperty.get.call(this); },
                set(value) {
                    if (submitting) window.__typeAssignedDuringSubmit.push(value);
                    typeProperty.set.call(this, value);
                },
            });
            input.form.addEventListener('submit', () => { submitting = true; }, true);
            input.form.addEventListener('submit', () => {
                window.__typeAtSubmit = input.type;
                submitting = false;
            });
        }"""
    )
    page.locator("form button[type=submit]").first.click()
    expect(password, "submit: not masked").to_have_attribute("type", "password")
    assert page.evaluate("window.__typeAtSubmit") == "password", (
        "submit: shown when the submit event ran"
    )
    assert page.evaluate("window.__typeAssignedDuringSubmit") == ["password"], (
        "submit: not masked inside the submit event"
    )
    assert "typed-secret" in unquote_plus(posted[0]), (  # pragma: allowlist secret
        "submit: password not posted"
    )
    page.unroute(login_post)


def _check_a_restored_page_masks_the_password(
    page: Page, live_server: LiveServer
) -> None:
    """A page restored from the back/forward cache masks the password again."""
    page.goto(reverse_url(live_server, "account_login"))
    password = _password_input(page)
    password.fill("typed-secret")  # pragma: allowlist secret
    page.get_by_role("button", name="Show password").click()
    expect(password, "restore: not shown").to_have_attribute("type", "text")
    page.evaluate(
        "window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))"
    )
    expect(password, "restore: not masked").to_have_attribute("type", "password")
    expect(
        page.get_by_role("button", name="Show password"), "restore: no show button"
    ).to_be_visible()


def _check_the_field_stays_masked_without_javascript(
    browser: Browser, live_server: LiveServer
) -> None:
    """The input stays masked and there is no button."""
    context = browser.new_context(java_script_enabled=False)
    page = context.new_page()
    page.goto(reverse_url(live_server, "account_login"))
    expect(_password_input(page), "no JavaScript: not masked").to_have_attribute(
        "type", "password"
    )
    expect(
        page.get_by_role("button", name="Show password"),
        "no JavaScript: button offered",
    ).not_to_be_visible()
    context.close()


def test_a_visitor_signs_in_through_the_login_form(
    page: Page, browser: Browser, live_server: LiveServer, logged_in_user: User
) -> None:
    page.clock.install()
    page.goto(reverse_url(live_server, "account_login"))

    _check_the_button_shows_and_hides(page)
    _check_the_button_works_from_the_keyboard(page)
    _check_a_mouse_click_keeps_the_caret(page)
    _check_the_password_is_masked_at_submit(page)
    _check_a_restored_page_masks_the_password(page, live_server)
    _check_the_field_stays_masked_without_javascript(browser, live_server)
    # Last, because it leaves the browser signed in.
    login_via_ui(page, live_server, str(logged_in_user.email), LOGGED_IN_PASSWORD)

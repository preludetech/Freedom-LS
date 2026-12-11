"""Browser tests for signing in: the login form, and a page that needs a session."""

from __future__ import annotations

import re
from urllib.parse import unquote_plus

import pytest
from playwright.sync_api import Browser, Page, Route, expect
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
    page: Page, browser: Browser, live_server: LiveServer, live_server_site: object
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

    # A mouse click on the button keeps focus and the caret in the input, so
    # typing continues where the caret was.
    password.fill("abcdef")  # pragma: allowlist secret
    password.evaluate("input => input.setSelectionRange(3, 3)")
    page.get_by_role("button", name="Show password").click()
    # Typing straight after the click, then again after a pause: a deferred
    # caret restore would fire between the two and pull the caret back.
    page.keyboard.type("XY")
    page.wait_for_timeout(300)
    page.keyboard.type("Z")
    expect(password).to_have_value("abcXYZdef")
    expect(password).to_have_attribute("type", "text")
    expect(password).to_be_focused()
    page.get_by_role("button", name="Hide password").click()
    expect(password).to_have_attribute("type", "password")
    password.fill("typed-secret")  # pragma: allowlist secret

    # Submit: the input is masked while the login request is in flight, and
    # masked by a direct assignment inside the form's submit event: the browser
    # reads the field for password saving then, and Alpine's own `:type` binding
    # applies in a microtask that a test listener running after mask() would
    # already see. So the test records `.type = ...` assignments made while the
    # submit event is dispatching; Alpine's binding uses setAttribute and never
    # shows up there.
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
    expect(password).to_have_attribute("type", "text")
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
    expect(password).to_have_attribute("type", "password")
    assert page.evaluate("window.__typeAtSubmit") == "password"
    assert page.evaluate("window.__typeAssignedDuringSubmit") == ["password"]
    assert "typed-secret" in unquote_plus(posted[0])  # pragma: allowlist secret
    page.unroute(login_post)

    # Back/forward cache: a restored page masks the password again.
    page.goto(reverse_url(live_server, "account_login"))
    password = page.get_by_label(re.compile(r"^Password"))
    password.fill("typed-secret")  # pragma: allowlist secret
    page.get_by_role("button", name="Show password").click()
    expect(password).to_have_attribute("type", "text")
    page.evaluate(
        "window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))"
    )
    expect(password).to_have_attribute("type", "password")
    expect(page.get_by_role("button", name="Show password")).to_be_visible()

    # No JavaScript: the input stays masked and there is no button.
    no_js_context = browser.new_context(java_script_enabled=False)
    no_js_page = no_js_context.new_page()
    no_js_page.goto(reverse_url(live_server, "account_login"))
    expect(no_js_page.get_by_label(re.compile(r"^Password"))).to_have_attribute(
        "type", "password"
    )
    expect(no_js_page.get_by_role("button", name="Show password")).not_to_be_visible()
    no_js_context.close()

"""Signed-in browser fixtures, shared with the apps that depend on `accounts`.

``logged_in_page`` yields a Playwright ``Page`` signed in as ``logged_in_user``, a
freshly created, email-verified learner. It calls ``sign_in``, so the browser holds a
session without the login form.

``login_via_ui`` drives the allauth login form. It is for a test whose subject is
signing in; every other test signs in with ``sign_in``.

``logged_in_user`` depends on ``live_server_site`` (sets the test ``Site``'s domain to
match ``live_server.url`` so site-aware queries hit the right row) and
``mock_site_context`` (the ambient site for code that runs in the test's own thread:
factories, view helpers called directly from the test, etc.). The live server itself
runs in a separate thread and does its own site lookup. A ``tests/conftest.py`` that
imports these fixtures also imports ``mock_site_context``.
"""

import re

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.tests.playwright_fixtures import sign_in

# Synthetic credential shared by the logged-in fixtures; never persisted.
LOGGED_IN_PASSWORD = "testpass"  # noqa: S105  # pragma: allowlist secret


def login_via_ui(
    page: Page, live_server: LiveServer, email: str, password: str
) -> None:
    """Drive the allauth login form using semantic locators."""
    login_url = reverse_url(live_server, "account_login")
    page.goto(login_url)

    # The allauth LoginForm uses ``EmailField`` with label "Email" when
    # ``ACCOUNT_LOGIN_METHODS == {"email"}`` (set in settings_base.py); the
    # password field's label is "Password"; the submit button's text is
    # "Log in", set by the project's own account/login.html override.
    page.get_by_label("Email").fill(email)
    # The anchor keeps the show/hide button, labelled "Show password", out of the match.
    page.get_by_label(re.compile(r"^Password")).fill(password)
    page.get_by_role("button", name="Log in").click()

    # Auto-wait for the redirect away from the login URL. ``LOGIN_REDIRECT_URL``
    # is "/" in settings_base.py; assert we left ``account_login`` rather than
    # asserting the exact destination, since that destination is configured
    # outside this fixture's concern.
    expect(page).not_to_have_url(login_url)


@pytest.fixture
def logged_in_user(db, live_server_site, mock_site_context) -> User:
    """A fresh, email-verified learner user — the one ``logged_in_page`` signs in.

    Exposed as its own fixture so a test can register this exact user for the
    course it browses. Content surfaces gate on registration
    (``decision.can_access_content``), so an E2E test that navigates to course
    item content must register *this* user, not an unrelated one.
    """
    user: User = UserFactory(password=LOGGED_IN_PASSWORD)

    # A verified primary address, for pages that read it. ``sign_in`` skips the
    # login form, so allauth never checks this address itself.
    EmailAddress.objects.get_or_create(
        user=user,
        email=user.email,
        defaults={"verified": True, "primary": True},
    )
    return user


@pytest.fixture
def logged_in_page(page: Page, live_server: LiveServer, logged_in_user: User) -> Page:
    """Yield a Playwright ``Page`` signed in as ``logged_in_user``.

    The session is made with ``sign_in`` per test; see
    ``freedom_ls.tests.playwright_fixtures`` for why a session saved once cannot be reused.
    """
    sign_in(page, live_server, logged_in_user)
    return page

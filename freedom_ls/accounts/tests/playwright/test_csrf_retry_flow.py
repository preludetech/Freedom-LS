"""Browser flow for the cases where a page must not retry a CSRF refusal.

The retry that succeeds, and the one that is refused again, are covered in the
Personal details and messaging flows. These are the two cases the page must
refuse to retry: the person signed in now is not the one the page was rendered
for, and the cause is the site's origin setup, which a fresh token cannot fix.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, Request, Route, expect
from pytest_django.live_server_helper import LiveServer

from django.middleware import csrf
from django.test import RequestFactory
from django.utils.crypto import get_random_string

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.base.views import csrf_failure
from freedom_ls.conftest import reverse_url
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import CSRF_CALLOUT, CSRF_REFRESH_URL_GLOB

pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

NAME_POST_GLOB = "**/personal-details/**"


def _open_name_form(page: Page, live_server: LiveServer) -> None:
    page.goto(
        reverse_url(
            live_server,
            "accounts:account_profile",
            kwargs={"path_string": "personal-details"},
        )
    )
    page.get_by_label("First name").fill("Augusta")
    page.evaluate("window.csrfRetryFlowMarker = true")


def _token_requests(page: Page) -> list[Request]:
    requests: list[Request] = []
    page.on(
        "request",
        lambda request: requests.append(request)
        if request.url.endswith("/accounts/csrf-token/")
        else None,
    )
    return requests


def test_a_refusal_after_someone_else_signs_in_is_not_retried(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    page = logged_in_page
    _open_name_form(page, live_server)
    other = UserFactory(first_name="Someone")

    # Signing in elsewhere in the browser changes the session and the token's
    # secret, as a sign-in in another tab does.
    sign_in(page, live_server, other)
    page.context.add_cookies(
        [{"name": "csrftoken", "value": get_random_string(32), "url": live_server.url}]
    )
    with page.expect_request(CSRF_REFRESH_URL_GLOB):
        page.get_by_role("button", name="Save", exact=True).click()

    callout = page.locator(CSRF_CALLOUT)
    expect(callout).to_have_count(1)
    expect(callout).to_contain_text("signed in or out in another tab")
    expect(page.get_by_label("First name")).to_have_value("Augusta")
    assert page.evaluate("window.csrfRetryFlowMarker") is True
    assert User._base_manager.get(pk=other.pk).first_name == "Someone"
    assert User._base_manager.get(pk=logged_in_user.pk).first_name != "Augusta"


def test_a_refusal_for_a_foreign_origin_is_not_retried(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    page = logged_in_page
    _open_name_form(page, live_server)
    token_requests = _token_requests(page)
    # Chromium will not let a route rewrite an XHR's Origin header, so the
    # server's own answer to a foreign origin is served in place of the save.
    refusal = csrf_failure(
        RequestFactory().post("/", HTTP_HX_REQUEST="true"),
        csrf.REASON_BAD_ORIGIN % "https://elsewhere.example",
    )

    def refuse(route: Route) -> None:
        route.fulfill(
            status=403,
            content_type="text/html",
            body=refusal.content.decode(),
        )

    page.route(NAME_POST_GLOB, refuse)
    page.get_by_role("button", name="Save", exact=True).click()

    callout = page.locator(CSRF_CALLOUT)
    expect(callout).to_contain_text("how this site is set up")
    expect(callout).to_have_count(1)
    assert token_requests == [], "a foreign-origin refusal fetched a fresh token"
    assert page.evaluate("window.csrfRetryFlowMarker") is True
    assert User._base_manager.get(pk=logged_in_user.pk).first_name != "Augusta"

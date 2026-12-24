"""Browser flows for the edges of the page's one retry of a CSRF refusal.

The retry that succeeds, and the one that is refused again, are covered in the
Personal details and messaging flows. Two cases here the page must refuse to
retry: the person signed in now is not the one the page was rendered for, and
the cause is the site's origin setup, which a fresh token cannot fix.

The rest drive a probe form placed on the page, with its POST answered by the
test: the retry sends the submit button that was clicked, a form replaced
while the fresh token is fetched still gets a callout on the page, a target
replaced in that time still gets the retry's response, a form aimed at the
course player's #interface-main is retried in place rather than navigated
away from, and a retry refused for a reason other than CSRF reloads the page
as the click would have.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Error, Page, Request, Route, expect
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


def _check_a_foreign_origin_refusal_is_not_retried(
    page: Page, live_server: LiveServer, user: User
) -> None:
    _open_name_form(page, live_server)
    token_requests: list[str] = []

    def record_token_request(request: Request) -> None:
        if request.url.endswith("/accounts/csrf-token/"):
            token_requests.append(request.url)

    page.on("request", record_token_request)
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
    expect(callout, "foreign origin: wrong callout").to_contain_text(
        "how this site is set up"
    )
    expect(callout, "foreign origin: not exactly one callout").to_have_count(1)
    assert token_requests == [], "foreign origin: a fresh token was fetched"
    assert page.evaluate("window.csrfRetryFlowMarker") is True, (
        "foreign origin: the page reloaded"
    )
    assert User._base_manager.get(pk=user.pk).first_name != "Augusta", (
        "foreign origin: the name was saved"
    )
    page.remove_listener("request", record_token_request)
    page.unroute(NAME_POST_GLOB)


def _check_a_refusal_after_someone_else_signs_in_is_not_retried(
    page: Page, live_server: LiveServer, user: User
) -> None:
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
    expect(callout, "other user: not exactly one callout").to_have_count(1)
    expect(callout, "other user: wrong callout").to_contain_text(
        "signed in or out in another tab"
    )
    expect(
        page.get_by_label("First name"), "other user: typed name lost"
    ).to_have_value("Augusta")
    assert page.evaluate("window.csrfRetryFlowMarker") is True, (
        "other user: the page reloaded"
    )
    assert User._base_manager.get(pk=other.pk).first_name == "Someone", (
        "other user: their name was changed"
    )
    assert User._base_manager.get(pk=user.pk).first_name != "Augusta", (
        "other user: the first user's name was saved"
    )


def test_a_refusal_the_page_must_not_retry_keeps_the_form_and_saves_nothing(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    page = logged_in_page
    _check_a_foreign_origin_refusal_is_not_retried(page, live_server, logged_in_user)
    # Last, because it replaces the browser's session.
    _check_a_refusal_after_someone_else_signs_in_is_not_retried(
        page, live_server, logged_in_user
    )


PROBE_POST_GLOB = "**/csrf-probe/"
PROBE_FORM = """
<form id="probe" hx-post="/csrf-probe/" hx-target="#probe-out">
  <input name="note" value="kept">
  <button name="action" value="save">Save probe</button>
  <button name="action" value="publish">Publish probe</button>
</form>
<div id="probe-out"></div>
"""


def _stale_token_refusal() -> str:
    refusal = csrf_failure(
        RequestFactory().post("/", HTTP_HX_REQUEST="true"),
        "CSRF token from POST incorrect.",
    )
    return refusal.content.decode()


def _place_probe(page: Page, live_server: LiveServer, after_refusal: str) -> None:
    """Put the probe form on a page that carries the panel framework script,
    and run `after_refusal` (JS, with `form` bound) when the refusal lands,
    before the fresh token comes back."""
    _open_name_form(page, live_server)
    page.evaluate(
        """([html, afterRefusal]) => {
            document.querySelector("main").insertAdjacentHTML("afterbegin", html);
            htmx.process(document.getElementById("probe"));
            const run = new Function("form", afterRefusal);
            document.addEventListener("htmx:afterRequest", (event) => {
                if (event.detail.xhr.status === 403) run(document.getElementById("probe"));
            });
        }""",
        [PROBE_FORM, after_refusal],
    )


def _answer_probe(page: Page, retry_status: int, retry_body: str) -> list[str]:
    """Refuse the probe's first POST as a stale token, answer the retry with
    `retry_status`, and return the bodies the probe posted."""
    bodies: list[str] = []
    refusal = _stale_token_refusal()

    def answer(route: Route) -> None:
        bodies.append(route.request.post_data or "")
        if len(bodies) == 1:
            route.fulfill(status=403, content_type="text/html", body=refusal)
        else:
            route.fulfill(
                status=retry_status, content_type="text/html", body=retry_body
            )

    page.route(PROBE_POST_GLOB, answer)
    return bodies


def _check_the_retry_sends_the_clicked_button(
    page: Page, live_server: LiveServer
) -> None:
    # Focus leaving the button is what makes htmx forget which one was clicked.
    _place_probe(page, live_server, 'form.querySelector("[name=note]").focus();')
    bodies = _answer_probe(page, 200, "<p>Probe saved</p>")

    page.get_by_role("button", name="Publish probe").click()

    expect(page.locator("#probe-out"), "clicked button: no retry").to_have_text(
        "Probe saved"
    )
    assert len(bodies) == 2, f"clicked button: {len(bodies)} posts"
    assert "action=publish" in bodies[1], f"clicked button: {bodies[1]}"
    assert "note=kept" in bodies[1], f"clicked button: {bodies[1]}"
    page.unroute(PROBE_POST_GLOB)


def _check_a_replaced_form_still_gets_a_callout(
    page: Page, live_server: LiveServer
) -> None:
    errors: list[str] = []

    def record_error(error: Error) -> None:
        errors.append(str(error))

    page.on("pageerror", record_error)
    _place_probe(page, live_server, "form.replaceWith(form.cloneNode(true));")
    _answer_probe(page, 200, "<p>Probe saved</p>")

    page.get_by_role("button", name="Save probe").click()

    callout = page.locator(CSRF_CALLOUT)
    expect(callout, "replaced form: not exactly one callout").to_have_count(1)
    expect(callout, "replaced form: callout hidden").to_be_visible()
    assert errors == [], f"replaced form: script errors {errors}"
    assert page.evaluate("window.csrfRetryFlowMarker") is True, (
        "replaced form: the page reloaded"
    )
    page.remove_listener("pageerror", record_error)
    page.unroute(PROBE_POST_GLOB)


def _check_the_retry_lands_in_a_replaced_target(
    page: Page, live_server: LiveServer
) -> None:
    _place_probe(
        page,
        live_server,
        'const out = document.getElementById("probe-out");'
        "out.replaceWith(out.cloneNode(true));",
    )
    _answer_probe(page, 200, "<p>Probe saved</p>")

    page.get_by_role("button", name="Save probe").click()

    expect(page.locator("#probe-out"), "replaced target: no response").to_have_text(
        "Probe saved"
    )
    page.unroute(PROBE_POST_GLOB)


def _check_a_course_player_form_is_retried_in_place(
    page: Page, live_server: LiveServer
) -> None:
    """The course player's own swap guard navigates away from a response without
    the player shell, which must not happen to a CSRF refusal."""
    _place_probe(page, live_server, "")
    page.evaluate(
        """() => {
            const form = document.getElementById("probe");
            form.setAttribute("hx-target", "#interface-main");
            if (!document.getElementById("interface-main")) {
                form.insertAdjacentHTML("afterend", '<div id="interface-main"></div>');
            }
            htmx.process(form);
        }"""
    )
    _answer_probe(page, 200, '<div id="interface-main"><p>Marked complete</p></div>')

    page.get_by_role("button", name="Save probe").click()

    expect(
        page.get_by_text("Marked complete"), "course player: no response"
    ).to_be_visible()
    assert page.evaluate("window.csrfRetryFlowMarker") is True, (
        "course player: the page navigated away"
    )
    page.unroute(PROBE_POST_GLOB)


def _check_a_retry_refused_for_another_reason_reloads(
    page: Page, live_server: LiveServer
) -> None:
    _place_probe(page, live_server, "")
    _answer_probe(page, 403, "<html><body>Forbidden</body></html>")

    page.get_by_role("button", name="Save probe").click()

    # The marker goes only when the document does.
    page.wait_for_function("window.csrfRetryFlowMarker === undefined")


def test_the_one_retry_survives_changes_to_the_page(
    live_server: LiveServer, logged_in_page: Page
) -> None:
    page = logged_in_page
    _check_the_retry_sends_the_clicked_button(page, live_server)
    _check_a_replaced_form_still_gets_a_callout(page, live_server)
    _check_the_retry_lands_in_a_replaced_target(page, live_server)
    _check_a_course_player_form_is_retried_in_place(page, live_server)
    _check_a_retry_refused_for_another_reason_reloads(page, live_server)

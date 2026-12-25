"""Contract tests for the FLS error pages.

The shell pages are driven through the
real machinery — the test client against a live URL, an actual
`PermissionDenied`/`BadRequest`, a real CSRF check, or allauth's own rate
limiter — rather than `render_to_string`, so a template that fails to load or
a handler that silently falls back to a bare string shows up here.

The two standalone pages (500, 503) are driven the way Django's own
`server_error` view drives `500.html`: `get_template(name).render()` with no
arguments at all, so no `RequestContext` is built and no context processor
runs. Neither needs `django_db` or `mock_site_context` — that is the whole
point of shipping them as standalone documents rather than `_base.html`
children.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from typing import TYPE_CHECKING, NamedTuple

import lxml.html
import pytest

import django
from django.conf import settings
from django.core.cache import cache
from django.template.loader import get_template
from django.test import Client, override_settings
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory

if TYPE_CHECKING:
    # Stub-only: the test client's response carries `templates`, which a plain
    # HttpResponse does not.
    from django.test.client import _MonkeyPatchedWSGIResponse

ERROR_PAGES_URLCONF = "freedom_ls.base.tests.error_pages_urls"


def _post_signup(client: Client, email: str):
    return client.post(
        reverse("account_signup"),
        {
            "email": email,
            "password1": "Sup3rS3cretPass!",  # pragma: allowlist secret
            "password2": "Sup3rS3cretPass!",  # pragma: allowlist secret
            "first_name": "Rate",
            "last_name": "Test",
        },
    )


def _post_change_password(client: Client, old_password: str):
    # The Password panel's change action, which keeps allauth's
    # change_password rate limit.
    return client.post(
        reverse(
            "accounts:account_profile",
            kwargs={
                "path_string": "personal-details/__panels/password/"
                "__actions/change_password"
            },
        ),
        headers={"HX-Request": "true"},
        data={
            "oldpassword": old_password,
            "password1": "Sup3rS3cretPass!",  # pragma: allowlist secret
            "password2": "Sup3rS3cretPass!",  # pragma: allowlist secret
        },
    )


def _hrefs(body: str, selector: str = "a[href]") -> set[str | None]:
    return {
        link.get("href")
        for link in lxml.html.document_fromstring(body).cssselect(selector)
    }


@pytest.mark.django_db
@override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"], FORCE_SITE_NAME=None)
def test_400_from_a_rejected_host_stays_a_400() -> None:
    """A `Host` Django has already rejected must not become a 500.

    `bad_request` renders with a full `RequestContext`, so every context
    processor runs whatever the template body references, and two of ours
    resolve the site from `request.get_host()` — which raises `DisallowedHost`
    a second time. Django catches that, fires `got_request_exception` and
    degrades to `handler500`, so every bot hitting the host by address would
    generate an error mail.

    No `mock_site_context`: that fixture patches `get_current_site`, which is
    exactly the call that fails here, so taking it would hide the regression.
    """
    response = Client(raise_request_exception=False).get(
        "/", HTTP_HOST="not-an-allowed-host.example.com"
    )

    assert response.status_code == 400
    assert "400.html" in [template.name for template in response.templates]


@pytest.mark.django_db
def test_429_signed_in_renders_the_error_page(mock_site_context) -> None:
    cache.clear()
    user = UserFactory()
    client = Client()
    client.force_login(user)

    with override_settings(
        ACCOUNT_RATE_LIMITS={"change_password": "1/m/user"}  # pragma: allowlist secret
    ):
        _post_change_password(client, user.email)
        throttled = _post_change_password(client, user.email)

    assert throttled.status_code == 429
    assert "429.html" in [template.name for template in throttled.templates]


@pytest.mark.django_db
def test_403_secondary_action_signs_out_and_reaches_login(mock_site_context) -> None:
    """A bare `{% url 'account_login' %}` would bounce an authenticated
    visitor straight back to their own dashboard without ever showing a
    form — the secondary action must sign the visitor out first.
    """
    forward_url = f"{reverse('account_logout')}?next={reverse('account_login')}"
    dashboard_url = reverse("learner_interface:dashboard")

    user = UserFactory()
    authenticated_client = Client()
    authenticated_client.force_login(user)
    authenticated_response = authenticated_client.get(forward_url, follow=True)

    assert authenticated_response.request["PATH_INFO"] != dashboard_url

    anonymous_response = Client().get(forward_url, follow=True)

    assert "account/login.html" in [
        template.name for template in anonymous_response.templates
    ]


@pytest.mark.django_db
def test_403_csrf_action_signs_out_before_reaching_login(mock_site_context) -> None:
    """The CSRF page routes through logout for the same reason `403.html` does.

    Its likeliest visitor is a *signed-in* user posting a form whose token
    rotated under them, and the page carries only one action — a bare login
    link would drop that user on their dashboard with neither a form nor a
    route back to what they lost.
    """
    client = Client(enforce_csrf_checks=True)
    client.force_login(UserFactory())

    response = client.post(
        reverse("account_login"),
        {
            "login": "nobody@example.com",
            "password": "wrong-password",  # pragma: allowlist secret
        },
    )

    forward_url = f"{reverse('account_logout')}?next={reverse('account_login')}"

    assert response.status_code == 403
    assert f'href="{forward_url}"' in response.content.decode()


@pytest.mark.django_db
def test_403_csrf_reload_action_points_at_the_form_that_failed(
    mock_site_context,
) -> None:
    """Reloading is the fix for the likeliest cause of a CSRF rejection, a token
    that rotated under an open tab, and it only works if the page can name the
    path whose POST was refused. `csrf_failure` renders with a request, so it
    can. The query string comes along too, or a login would lose its `next`.
    """
    client = Client(enforce_csrf_checks=True)
    failing_url = f"{reverse('account_login')}?next=/somewhere/"

    response = client.post(
        failing_url,
        {
            "login": "nobody@example.com",
            "password": "wrong-password",  # pragma: allowlist secret
        },
    )

    assert response.status_code == 403
    assert f'href="{failing_url}"' in response.content.decode()


def test_500_renders_from_a_bare_context_with_no_site_setup() -> None:
    """Pins the asymmetry: `500.html` needs neither `django_db` nor
    `mock_site_context`, unlike every shell-page test above. `server_error`
    calls `template.render()` with no arguments at all, so this is the exact
    call it makes.
    """
    body = get_template("500.html").render()

    assert "vendor/tailwind.output.css" in body
    assert lxml.html.document_fromstring(body).cssselect("header") == []
    assert "hx-headers" not in body
    assert body.count("<h1") == 1
    assert "noindex" in body


def test_503_renders_from_a_bare_context_with_no_navigation() -> None:
    body = get_template("503.html").render()

    assert "vendor/tailwind.output.css" in body
    assert lxml.html.document_fromstring(body).cssselect("header") == []
    assert "hx-headers" not in body
    assert body.count("<h1") == 1
    assert "noindex" in body
    # A maintenance page must not imply that the service is up.
    assert reverse("learner_interface:dashboard") not in _hrefs(body)
    assert "<nav" not in body


class _Rendered(NamedTuple):
    status: int
    templates: list[str]
    body: str


def _rendered(response: _MonkeyPatchedWSGIResponse) -> _Rendered:
    return _Rendered(
        response.status_code,
        [template.name for template in response.templates],
        response.content.decode(),
    )


# Each renderer below reaches its page through the real machinery: a real 404,
# a real CSRF failure, allauth's own rate limiter, axes' own lockout, and
# `get_template().render()` for the maintenance page.


def _lock_out_account(client: Client, email: str) -> _MonkeyPatchedWSGIResponse:
    """Submit failed logins until the pair is locked, and return that response."""
    login_url = reverse("account_login")
    credentials = {
        "login": email,
        "password": "wrong-password",  # pragma: allowlist secret
    }
    responses = [
        client.post(login_url, credentials) for _ in range(settings.AXES_FAILURE_LIMIT)
    ]
    return responses[-1]


def _render_404_page() -> _Rendered:
    return _rendered(Client().get("/no-such-page/"))


def _render_403_page() -> _Rendered:
    with override_settings(ROOT_URLCONF=ERROR_PAGES_URLCONF):
        return _rendered(Client().get(reverse("test_403")))


def _render_400_page() -> _Rendered:
    with override_settings(ROOT_URLCONF=ERROR_PAGES_URLCONF):
        return _rendered(Client().get(reverse("test_400")))


def _render_403_csrf_page() -> _Rendered:
    client = Client(enforce_csrf_checks=True)
    response = client.post(
        reverse("account_login"),
        {
            "login": "nobody@example.com",
            "password": "wrong-password",  # pragma: allowlist secret
        },
    )
    return _rendered(response)


def _render_429_page() -> _Rendered:
    cache.clear()
    client = Client()
    with override_settings(ACCOUNT_RATE_LIMITS={"signup": "1/m/ip"}):
        _post_signup(client, "cross-cutting-429-a@example.com")
        return _rendered(_post_signup(client, "cross-cutting-429-b@example.com"))


def _render_500_page() -> _Rendered:
    # `DEBUG` has to be off, or Django's debug page intercepts the exception
    # before `server_error` runs.
    with override_settings(ROOT_URLCONF=ERROR_PAGES_URLCONF, DEBUG=False):
        client = Client(raise_request_exception=False)
        return _rendered(client.get(reverse("test_500")))


def _render_503_page() -> _Rendered:
    return _Rendered(503, ["503.html"], get_template("503.html").render())


def _render_lockout_page() -> _Rendered:
    user = UserFactory()
    return _rendered(_lock_out_account(Client(), user.email))


def _render_403_client_ip_page() -> _Rendered:
    with override_settings(TRUSTED_PROXY_IP_HEADER="X-Real-IP"):
        response = Client().post(
            reverse("account_login"),
            {
                "login": "nobody@example.com",
                "password": "wrong-password",  # pragma: allowlist secret
            },
        )
    return _rendered(response)


def _render_403_role_without_staff_member_page() -> _Rendered:
    with override_settings(ROOT_URLCONF=ERROR_PAGES_URLCONF):
        return _rendered(Client().get(reverse("test_403_role_without_staff_member")))


PAGE_RENDERERS: dict[str, Callable[[], _Rendered]] = {
    "404": _render_404_page,
    "403": _render_403_page,
    "400": _render_400_page,
    "403_csrf": _render_403_csrf_page,
    "403_client_ip": _render_403_client_ip_page,
    "403_role_without_staff_member": _render_403_role_without_staff_member_page,
    "429": _render_429_page,
    "500": _render_500_page,
    "503": _render_503_page,
    "lockout": _render_lockout_page,
}


class _Contract(NamedTuple):
    status: int
    template: str
    # Where the page's own actions lead. An empty href reloads the page.
    routes: set[str]
    # A path that appears nowhere else, so finding it in the page is a leak.
    # None where the site header or the page itself links to the path on purpose.
    unechoed_path: str | None = None


def _contracts() -> dict[str, _Contract]:
    dashboard = reverse("learner_interface:dashboard")
    courses = reverse("learner_interface:courses")
    sign_in = reverse("account_login")
    sign_in_afresh = f"{reverse('account_logout')}?next={sign_in}"
    return {
        "404": _Contract(404, "404.html", {dashboard, courses}, "/no-such-page/"),
        "403": _Contract(403, "403.html", {courses, sign_in_afresh}, "/test-403/"),
        "400": _Contract(400, "400.html", {dashboard}, "/test-400/"),
        "403_csrf": _Contract(403, "403_csrf.html", {sign_in, sign_in_afresh}),
        "403_client_ip": _Contract(403, "403_client_ip.html", {""}),
        "403_role_without_staff_member": _Contract(
            403,
            "403_role_without_staff_member.html",
            {dashboard},
            "/test-403-role-without-staff-member/",
        ),
        "429": _Contract(429, "429.html", {""}),
        "500": _Contract(500, "500.html", {dashboard}, "/test-500/"),
        "503": _Contract(503, "503.html", {""}),
        "lockout": _Contract(
            429,
            "accounts/lockout.html",
            {sign_in, reverse("account_reset_password")},
        ),
    }


def _title(body: str) -> str:
    match = re.search(r"<title>(.*?)</title>", body, re.DOTALL)
    return match.group(1).strip() if match else ""


def _faults(page_name: str, page: _Rendered) -> list[str]:
    contract = _contracts()[page_name]
    body = page.body
    leaks = [
        "Traceback",
        "deliberate failure",
        "RuntimeError",
        django.get_version(),
        "Reference:",
        "Error ID",
    ]
    if contract.unechoed_path:
        leaks.append(contract.unechoed_path)
    faults = [f"shows {leak!r}" for leak in leaks if leak in body]
    if page.status != contract.status:
        faults.append(f"status {page.status}")
    if contract.template not in page.templates:
        faults.append(f"rendered {page.templates}")
    # Only links in the page's content: the site header has links of its own.
    if not contract.routes <= _hrefs(body, "main a[href]"):
        faults.append("offers no route forward")
    if 'content="noindex"' not in body:
        faults.append("has no noindex")
    if not _title(body):
        faults.append("has no title")
    # The lockout page names the length of its pause.
    if page_name != "lockout" and re.search(
        r"\d+\s*(second|minute|hour|attempt|request)", body, re.IGNORECASE
    ):
        faults.append("shows a countdown or rate figure")
    # The site header and the CSRF header are what the standalone pages go without.
    if page_name == "404" and not (
        lxml.html.document_fromstring(body).cssselect("header") and "hx-headers" in body
    ):
        faults.append("is not in the site shell")
    return [f"{page_name}: {fault}" for fault in faults]


@pytest.mark.django_db
def test_every_error_page_keeps_its_contract(mock_site_context) -> None:
    pages = {name: render() for name, render in PAGE_RENDERERS.items()}

    faults = [fault for name, page in pages.items() for fault in _faults(name, page)]
    titles = Counter(_title(page.body) for page in pages.values())

    assert faults == []
    # Several pages word `<title>` and `<h1>` alike, so only this notices a
    # deleted or duplicated title block.
    assert [title for title, count in titles.items() if count > 1] == []


@pytest.mark.django_db
def test_lockout_names_the_length_of_its_pause(mock_site_context, settings) -> None:
    """The one page exempt from the rule above. A remaining time is unknowable,
    since nothing can read how much of a cool-off is left, but the length of the
    pause is just `AXES_COOLOFF_TIME`, so the lockout page names it.

    The cool-off is pinned here rather than read from the deployment's own
    setting, so the assertion holds whatever a downstream configures.
    """
    settings.AXES_COOLOFF_TIME = 2

    body = PAGE_RENDERERS["lockout"]().body

    assert "2\xa0hours" in body

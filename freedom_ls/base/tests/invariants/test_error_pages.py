"""Contract tests for the FLS error pages.

The shell pages are driven through the
real machinery — the test client against a live URL, an actual
`PermissionDenied`/`BadRequest`, a real CSRF check, or allauth's own rate
limiter — rather than `render_to_string`, so a template that fails to load or
a handler that silently falls back to a bare string shows up here.

The two standalone pages (500, 503) are driven the way Django's own
`server_error` view drives `500.html`: `get_template(name).render()` with no
arguments at all, so no `RequestContext` is built and no context processor
runs. Neither needs `django_db` or `current_site` — that is the whole
point of shipping them as standalone documents rather than `_base.html`
children.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING, NamedTuple

import lxml.html
import pytest

import django
from django.contrib.sites.models import Site
from django.core.cache import cache
from django.template.loader import get_template
from django.test import Client, override_settings
from django.urls import reverse

from freedom_ls.base.page_links import use_page_links
from freedom_ls.tests.users import create_user_on

if TYPE_CHECKING:
    # Stub-only: the test client's response carries `templates`, which a plain
    # HttpResponse does not.
    from django.test.client import _MonkeyPatchedWSGIResponse

ERROR_PAGES_URLCONF = "freedom_ls.base.tests.error_pages_urls"


@pytest.fixture
def stand_in_error_page_links() -> Iterator[None]:
    """Lead the error pages' links to the pages `ERROR_PAGES_URLCONF` serves."""
    with use_page_links(
        {"dashboard": "stand_in_dashboard", "courses": "stand_in_courses"}
    ):
        yield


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

    No `current_site`: that fixture patches `get_current_site`, which is
    exactly the call that fails here, so taking it would hide the regression.
    """
    response = Client(raise_request_exception=False).get(
        "/", HTTP_HOST="not-an-allowed-host.example.com"
    )

    assert response.status_code == 400
    assert "400.html" in [template.name for template in response.templates]


@pytest.mark.django_db
def test_403_csrf_action_signs_out_before_reaching_login(
    current_site: Site, settings
) -> None:
    """The CSRF page routes through logout for the same reason `403.html` does.

    Its likeliest visitor is a *signed-in* user posting a form whose token
    rotated under them, and the page carries only one action — a bare login
    link would drop that user on their dashboard with neither a form nor a
    route back to what they lost.
    """
    settings.TRUSTED_PROXY_IP_HEADER = None
    client = Client(enforce_csrf_checks=True)
    client.force_login(create_user_on(current_site))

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
    current_site,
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
    `current_site`, unlike every shell-page test above. `server_error`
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
    assert _hrefs(body) <= {""}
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
# a real CSRF failure, allauth's own rate limiter, and
# `get_template().render()` for the maintenance page.


def _render_404_page() -> _Rendered:
    with override_settings(ROOT_URLCONF=ERROR_PAGES_URLCONF):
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
    dashboard = reverse("stand_in_dashboard", urlconf=ERROR_PAGES_URLCONF)
    courses = reverse("stand_in_courses", urlconf=ERROR_PAGES_URLCONF)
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
    if re.search(r"\d+\s*(second|minute|hour|attempt|request)", body, re.IGNORECASE):
        faults.append("shows a countdown or rate figure")
    # The site header and the CSRF header are what the standalone pages go without.
    if page_name == "404" and not (
        lxml.html.document_fromstring(body).cssselect("header") and "hx-headers" in body
    ):
        faults.append("is not in the site shell")
    return [f"{page_name}: {fault}" for fault in faults]


@pytest.mark.django_db
@pytest.mark.usefixtures("current_site", "stand_in_error_page_links")
def test_every_error_page_keeps_its_contract(settings) -> None:
    settings.TRUSTED_PROXY_IP_HEADER = None

    pages = {name: render() for name, render in PAGE_RENDERERS.items()}

    faults = [fault for name, page in pages.items() for fault in _faults(name, page)]
    titles = Counter(_title(page.body) for page in pages.values())

    assert faults == []
    # Several pages word `<title>` and `<h1>` alike, so only this notices a
    # deleted or duplicated title block.
    assert [title for title, count in titles.items() if count > 1] == []

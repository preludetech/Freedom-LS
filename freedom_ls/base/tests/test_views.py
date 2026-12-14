from unittest import mock

import pytest
from lxml import html

from django.core.exceptions import PermissionDenied
from django.http import HttpRequest
from django.middleware import csrf
from django.shortcuts import render
from django.test import Client, RequestFactory
from django.urls import reverse
from django.views import defaults

from freedom_ls.base.exceptions import ClientIPUnavailable, RoleWithoutStaffMember
from freedom_ls.base.views import (
    csrf_failure,
    csrf_failure_category,
    permission_denied,
)

COOKIE_PHRASE = "blocking cookies"
ORIGIN_PHRASE = "how this site is set up"
STALE_PHRASE = "open for a long time"

REASON_CASES = [
    (csrf.REASON_NO_CSRF_COOKIE, "cookie_missing", COOKIE_PHRASE),
    (csrf.REASON_BAD_ORIGIN % "https://evil.example", "origin", ORIGIN_PHRASE),
    (csrf.REASON_BAD_REFERER % "https://evil.example/", "origin", ORIGIN_PHRASE),
    (csrf.REASON_NO_REFERER, "origin", ORIGIN_PHRASE),
    (csrf.REASON_CSRF_TOKEN_MISSING, "stale_token", STALE_PHRASE),
    ("CSRF token from the POST or header incorrect.", "stale_token", STALE_PHRASE),
]


def visible_text(markup: str) -> str:
    document = html.fromstring(markup)
    for element in document.xpath("//script | //style"):
        element.drop_tree()
    return str(document.text_content())


@pytest.mark.parametrize(("reason", "category", "phrase"), REASON_CASES)
def test_csrf_failure_category_follows_the_reason(
    reason: str, category: str, phrase: str
) -> None:
    assert csrf_failure_category(reason) == category


@pytest.mark.django_db
@pytest.mark.parametrize(("reason", "category", "phrase"), REASON_CASES)
def test_csrf_failure_renders_the_copy_for_its_cause(
    mock_site_context, reason: str, category: str, phrase: str
) -> None:
    request = RequestFactory().post("/accounts/login/")

    response = csrf_failure(request, reason)

    assert response.status_code == 403
    assert "no-store" in response["Cache-Control"]
    assert phrase in response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(("reason", "category", "phrase"), REASON_CASES)
def test_csrf_failure_visible_text_hides_django_internals(
    mock_site_context, reason: str, category: str, phrase: str
) -> None:
    request = RequestFactory().post("/accounts/login/")

    response = csrf_failure(request, reason)

    text = visible_text(response.content.decode()).lower()
    assert reason.lower() not in text
    assert "csrf" not in text
    assert "token" not in text


@pytest.mark.django_db
def test_post_without_cookie_shows_the_cookie_copy(mock_site_context) -> None:
    client = Client(enforce_csrf_checks=True)

    response = client.post(
        reverse("account_login"), {"login": "a@example.com", "password": "x"}
    )  # pragma: allowlist secret

    assert response.status_code == 403
    assert COOKIE_PHRASE in response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("reason", "details_count"),
    [
        (csrf.REASON_NO_CSRF_COOKIE, 4),
        (csrf.REASON_NO_REFERER, 0),
        (csrf.REASON_CSRF_TOKEN_MISSING, 0),
    ],
)
def test_csrf_failure_browser_steps_only_for_missing_cookie(
    mock_site_context, reason: str, details_count: int
) -> None:
    request = RequestFactory().post("/accounts/login/")

    response = csrf_failure(request, reason)

    details = html.fromstring(response.content.decode()).xpath("//details")
    assert len(details) == details_count


@pytest.mark.django_db
def test_csrf_failure_cookie_page_browser_sections_link_to_vendor_help(
    mock_site_context,
) -> None:
    request = RequestFactory().post("/accounts/login/")

    response = csrf_failure(request, csrf.REASON_NO_CSRF_COOKIE)

    document = html.fromstring(response.content.decode())
    assert len(document.xpath("//details/summary")) == 4
    links = document.xpath("//details//a[starts-with(@href, 'https://')]")
    assert len(links) == 4
    for link in links:
        assert "btn-link" in link.get("class", "").split()
        assert link.get("target") == "_blank"
        assert "noopener" in link.get("rel", "")


@pytest.mark.django_db
def test_csrf_failure_cookie_page_browser_sections_are_not_boxed(
    mock_site_context,
) -> None:
    """The four browser sections are separated by space; each used to sit in its own bordered box."""
    request = RequestFactory().post("/accounts/login/")

    response = csrf_failure(request, csrf.REASON_NO_CSRF_COOKIE)

    details = html.fromstring(response.content.decode()).xpath("//details")
    assert len(details) == 4
    for element in details:
        classes = element.get("class", "").split()
        assert "border" not in classes
        assert not any(c.startswith("border-") for c in classes)
        assert "rounded-default" not in classes


HTMX_FRAGMENT = "partials/csrf_failure_callout.html"


def _htmx_post(**extra: str) -> HttpRequest:
    return RequestFactory().post("/messages/send/", HTTP_HX_REQUEST="true", **extra)


@pytest.mark.django_db
@pytest.mark.parametrize(("reason", "category", "phrase"), REASON_CASES)
def test_csrf_failure_htmx_request_gets_an_inline_callout(
    mock_site_context, reason: str, category: str, phrase: str
) -> None:
    with mock.patch("freedom_ls.base.views.render", wraps=render) as spy:
        response = csrf_failure(_htmx_post(), reason)

    root = html.fromstring(response.content.decode())
    assert response.status_code == 403
    assert "no-store" in response["Cache-Control"]
    assert spy.call_args.args[1] == HTMX_FRAGMENT
    assert root.get("role") == "alert"
    assert root.get("data-htmx-csrf-failure") is not None
    assert root.get("data-htmx-swap-error") is not None


@pytest.mark.django_db
@pytest.mark.parametrize(("reason", "category", "phrase"), REASON_CASES)
def test_csrf_failure_htmx_callout_names_cookies_only_when_cookie_is_missing(
    mock_site_context, reason: str, category: str, phrase: str
) -> None:
    response = csrf_failure(_htmx_post(), reason)

    text = visible_text(response.content.decode())
    assert ("Allow cookies for this site" in text) == (category == "cookie_missing")


@pytest.mark.django_db
@pytest.mark.parametrize(("reason", "category", "phrase"), REASON_CASES)
def test_csrf_failure_htmx_callout_visible_text_hides_django_internals(
    mock_site_context, reason: str, category: str, phrase: str
) -> None:
    response = csrf_failure(_htmx_post(), reason)

    text = visible_text(response.content.decode()).lower()
    assert reason.lower() not in text
    assert "csrf" not in text
    assert "token" not in text


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("current", "expected_href"),
    [
        (
            "http://testserver/learn/courses/?page=2",
            "http://testserver/learn/courses/?page=2",
        ),
        ("https://evil.example/learn/", "/"),
        (None, "/"),
    ],
)
def test_csrf_failure_htmx_callout_reload_link_stays_on_this_site(
    mock_site_context, current: str | None, expected_href: str
) -> None:
    extra = {} if current is None else {"HTTP_HX_CURRENT_URL": current}

    response = csrf_failure(_htmx_post(**extra), csrf.REASON_CSRF_TOKEN_MISSING)

    root = html.fromstring(response.content.decode())
    assert root.xpath("//a/@href") == [expected_href]


@pytest.mark.django_db
def test_permission_denied_for_a_missing_client_ip_renders_its_own_page(
    mock_site_context,
) -> None:
    with mock.patch("freedom_ls.base.views.render", wraps=render) as spy:
        response = permission_denied(
            RequestFactory().get("/"), ClientIPUnavailable("x")
        )

    assert response.status_code == 403
    assert spy.call_args.args[1] == "403_client_ip.html"


@pytest.mark.django_db
def test_permission_denied_for_a_role_without_staff_member_renders_its_own_page(
    mock_site_context,
) -> None:
    with mock.patch("freedom_ls.base.views.render", wraps=render) as spy:
        response = permission_denied(
            RequestFactory().get("/"),
            RoleWithoutStaffMember("<b>Alpha</b>", ["Mark moderator"]),
        )

    assert response.status_code == 403
    assert spy.call_args.args[1] == "403_role_without_staff_member.html"
    body = response.content.decode()
    assert "Mark moderator" in body
    assert "&lt;b&gt;Alpha&lt;/b&gt;" in body


@pytest.mark.django_db
def test_permission_denied_for_any_other_denial_renders_the_403_page(
    mock_site_context,
) -> None:
    request = RequestFactory().get("/")
    request.user = mock.Mock(is_authenticated=False)

    with mock.patch(
        "freedom_ls.base.views.defaults.permission_denied",
        wraps=defaults.permission_denied,
    ) as spy:
        response = permission_denied(request, PermissionDenied())

    assert response.status_code == 403
    assert spy.call_count == 1


@pytest.mark.django_db
@pytest.mark.parametrize(("reason", "category", "phrase"), REASON_CASES)
def test_csrf_failure_htmx_callout_marks_retryable_causes(
    mock_site_context, reason: str, category: str, phrase: str
) -> None:
    response = csrf_failure(_htmx_post(), reason)

    root = html.fromstring(response.content.decode())
    retryable = category in ("stale_token", "cookie_missing")
    assert root.get("data-csrf-retryable") == ("true" if retryable else "false")


@pytest.mark.django_db
def test_csrf_failure_cookie_page_vendor_links_have_no_side_padding(
    mock_site_context,
) -> None:
    """The vendor links used to carry the button's side padding, so their text sat indented from the browser name above."""
    request = RequestFactory().post("/accounts/login/")

    response = csrf_failure(request, csrf.REASON_NO_CSRF_COOKIE)

    links = html.fromstring(response.content.decode()).xpath(
        "//details//a[starts-with(@href, 'https://')]"
    )
    assert len(links) == 4
    for link in links:
        assert "px-0" in link.get("class", "").split()

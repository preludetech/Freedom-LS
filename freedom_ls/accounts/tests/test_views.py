"""Tests for the accounts views and the auth pages they render."""

from __future__ import annotations

import re
from datetime import timedelta
from html import unescape
from typing import TYPE_CHECKING
from unittest.mock import patch
from urllib.parse import parse_qs, quote_plus, urlparse

import lxml.html
import pytest
import time_machine
from allauth.account.models import EmailAddress, EmailConfirmationHMAC
from lxml import html as lxml_html

import django
from django.conf import settings
from django.contrib.auth import get_user
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth.password_validation import (
    get_password_validators,
    validate_password,
)
from django.contrib.sites.models import Site
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpRequest, HttpResponse
from django.template.loader import render_to_string
from django.test import Client, override_settings
from django.urls import resolve, reverse
from django.utils import timezone

from freedom_ls.accounts.decorators import acquisition_login_required
from freedom_ls.accounts.factories import (
    EmailAddressFactory,
    SiteSignupPolicyFactory,
    UserFactory,
)
from freedom_ls.accounts.models import User
from freedom_ls.accounts.tests._auth_page_helpers import (
    _header_html,
    _hrefs_to,
    _login_errors_html,
    _next_param,
    _outermost_callouts,
    _toast_severities,
)
from freedom_ls.accounts.tests._completion_view_fixtures import STORED_PHONE_NUMBERS
from freedom_ls.accounts.tests.password_validators import EMAIL_SIMILARITY_VALIDATORS
from freedom_ls.accounts.tests.profile_picture_samples import jpeg_bytes
from freedom_ls.accounts.views import FLSConfirmEmailView, email_confirm_state
from freedom_ls.base.tests.analytics_fixtures import emitted_events
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.shell_page import assert_renders_one_shell, is_after

if TYPE_CHECKING:
    # Stub-only: the test client's response carries `templates`, which a plain
    # HttpResponse does not.
    from django.test.client import _MonkeyPatchedWSGIResponse


# Tests for the registration-completion view.


PHONE_FORM_PATH = "freedom_ls.accounts.tests._completion_view_fixtures.PhoneNumberForm"
REFUSED_FORM_PATH = "freedom_ls.accounts.tests._completion_view_fixtures.RefusedForm"


@pytest.fixture
def authed_client(mock_site_context, db):
    user = UserFactory()
    client = Client()
    client.force_login(user)
    return client, user


@pytest.mark.django_db
def test_anonymous_user_redirected_to_login(mock_site_context):
    client = Client()
    response = client.get(reverse("accounts:complete_registration"))
    # login_required redirects to LOGIN_URL with a `next` parameter.
    assert response.status_code == 302
    assert "/accounts/login/" in response.url


@pytest.mark.django_db
def test_user_with_no_incomplete_forms_redirected(authed_client, site, settings):
    settings.LOGIN_REDIRECT_URL = "/"
    SiteSignupPolicyFactory(site=site, additional_registration_forms=[])
    client, _ = authed_client

    response = client.get(reverse("accounts:complete_registration"))

    assert response.status_code == 302
    assert response.url == "/"


@pytest.mark.django_db
def test_user_with_incomplete_forms_gets_200(authed_client, site):
    SiteSignupPolicyFactory(site=site, additional_registration_forms=[PHONE_FORM_PATH])
    client, _ = authed_client

    response = client.get(reverse("accounts:complete_registration"))

    assert response.status_code == 200
    body = response.content.decode("utf-8")
    assert "phone_number" in body  # field name leaks via id_for_label / name


@pytest.mark.django_db
def test_posting_valid_data_persists_and_redirects(authed_client, site, settings):
    """The form's `save(user)` must run with `request.user` and persist data."""
    settings.LOGIN_REDIRECT_URL = "/"
    SiteSignupPolicyFactory(site=site, additional_registration_forms=[PHONE_FORM_PATH])
    client, user = authed_client

    response = client.post(
        reverse("accounts:complete_registration"),
        {"PhoneNumberForm-phone_number": "+27 11 555 1234"},
    )

    assert response.status_code == 302
    assert response.url == "/"
    user.refresh_from_db()
    # The fixture stores the value on the user via a signal-free save_field.
    assert STORED_PHONE_NUMBERS[user.pk] == "+27 11 555 1234"


@pytest.mark.django_db
def test_posting_invalid_data_re_renders_with_errors(authed_client, site):
    SiteSignupPolicyFactory(site=site, additional_registration_forms=[PHONE_FORM_PATH])
    client, user = authed_client

    response = client.post(
        reverse("accounts:complete_registration"),
        {"PhoneNumberForm-phone_number": ""},  # required field empty
    )

    assert response.status_code == 200
    assert user.pk not in STORED_PHONE_NUMBERS


@pytest.mark.django_db
def test_a_refused_form_shows_its_form_callout_above_the_fields(authed_client, site):
    SiteSignupPolicyFactory(
        site=site, additional_registration_forms=[REFUSED_FORM_PATH]
    )
    client, _ = authed_client

    response = client.post(
        reverse("accounts:complete_registration"),
        {"RefusedForm-phone_number": ""},
    )

    page = lxml_html.fromstring(response.content.decode())
    (field_error,) = page.cssselect("#id_RefusedForm-phone_number_error")
    assert len(field_error.cssselect('[data-tone="error"]')) == 1
    (form_callout,) = page.cssselect("fieldset [data-panel-callout-form]")
    assert form_callout.get("data-tone") == "error"
    (field,) = page.cssselect('input[name="RefusedForm-phone_number"]')
    document_order = list(page.iter())
    assert document_order.index(form_callout) < document_order.index(field)


@pytest.mark.django_db
def test_next_param_honored_when_safe(authed_client, site, settings):
    settings.LOGIN_REDIRECT_URL = "/"
    SiteSignupPolicyFactory(site=site, additional_registration_forms=[PHONE_FORM_PATH])
    client, _ = authed_client

    response = client.post(
        reverse("accounts:complete_registration") + "?next=/courses/",
        {
            "PhoneNumberForm-phone_number": "+27 11 555 1234",
            "next": "/courses/",
        },
    )

    assert response.status_code == 302
    assert response.url == "/courses/"


@pytest.mark.django_db
def test_unsafe_next_param_falls_back_to_login_redirect(authed_client, site, settings):
    settings.LOGIN_REDIRECT_URL = "/"
    SiteSignupPolicyFactory(site=site, additional_registration_forms=[PHONE_FORM_PATH])
    client, _ = authed_client

    response = client.post(
        reverse("accounts:complete_registration"),
        {
            "PhoneNumberForm-phone_number": "+27 11 555 1234",
            "next": "https://evil.example.com/phish",
        },
    )

    assert response.status_code == 302
    assert response.url == "/"


@pytest.mark.django_db
def test_user_id_post_field_is_ignored(authed_client, site, settings):
    """The view always uses `request.user`; a `user_id` POST field is ignored."""
    settings.LOGIN_REDIRECT_URL = "/"
    SiteSignupPolicyFactory(site=site, additional_registration_forms=[PHONE_FORM_PATH])
    client, user = authed_client
    other_user = UserFactory()

    response = client.post(
        reverse("accounts:complete_registration"),
        {
            "PhoneNumberForm-phone_number": "+27 11 555 1234",
            "user_id": str(other_user.pk),
        },
    )
    assert response.status_code == 302

    # The stored phone is for the logged-in user, not the spoofed one.
    assert STORED_PHONE_NUMBERS[user.pk] == "+27 11 555 1234"
    assert other_user.pk not in STORED_PHONE_NUMBERS


@pytest.mark.django_db
def test_post_without_csrf_token_is_rejected(mock_site_context, site, settings):
    """Guards against an accidental CSRF-exemption regression."""
    settings.LOGIN_REDIRECT_URL = "/"
    SiteSignupPolicyFactory(site=site, additional_registration_forms=[PHONE_FORM_PATH])
    user = UserFactory()
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)

    response = client.post(
        reverse("accounts:complete_registration"),
        {"PhoneNumberForm-phone_number": "+27 11 555 1234"},
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_get_with_next_renders_hidden_field(authed_client, site):
    SiteSignupPolicyFactory(site=site, additional_registration_forms=[PHONE_FORM_PATH])
    client, _ = authed_client

    response = client.get(reverse("accounts:complete_registration") + "?next=/courses/")
    assert response.status_code == 200
    body = response.content.decode("utf-8")
    assert 'name="next"' in body
    assert 'value="/courses/"' in body


@pytest.fixture
def apply_url() -> str:
    """A page behind sign-in, as the page a visitor was on their way to."""
    return reverse("accounts:account_profile")


# The dev settings have no password validators, and with none no page could
# render the rules the login page must leave out.
@override_settings(AUTH_PASSWORD_VALIDATORS=EMAIL_SIMILARITY_VALIDATORS)
@pytest.mark.django_db
def test_the_login_page_for_a_pending_apply_carries_it_to_signup(
    mock_site_context, apply_url
):
    html = Client().get(f"{reverse('account_login')}?next={apply_url}").content.decode()
    root = lxml_html.fromstring(html)
    non_header_html = html.replace(_header_html(html), "")
    signup_hrefs = _hrefs_to(html, "account_signup")
    password_input = root.cssselect("input[name='password']")[0]
    buttons = root.cssselect("button[aria-controls]")

    # One link in the header and one in the form.
    assert [_next_param(href) for href in signup_hrefs] == [apply_url, apply_url]
    assert len(_hrefs_to(non_header_html, "account_signup")) == 1
    assert password_input.get("type") == "password"
    assert password_input.get("autocomplete") == "current-password"
    assert [b.get("aria-controls") for b in buttons] == [password_input.get("id")]
    assert _hrefs_to(html, "account_reset_password") != []
    assert not root.cssselect("#password-rules")
    assert _login_errors_html(html) == ""


@pytest.mark.django_db
def test_switch_to_signup_is_hidden_when_signups_closed(mock_site_context, apply_url):
    SiteSignupPolicyFactory(allow_signups=False)

    response = Client().get(f"{reverse('account_login')}?next={apply_url}")

    assert _hrefs_to(response.content.decode(), "account_signup") == []


@pytest.mark.django_db
def test_switch_to_signup_is_hidden_when_socialaccount_only(
    mock_site_context, apply_url, settings
):
    settings.SOCIALACCOUNT_ONLY = True

    response = Client().get(f"{reverse('account_login')}?next={apply_url}")
    html = response.content.decode()

    assert 'href="None"' not in html
    assert _hrefs_to(html.replace(_header_html(html), ""), "account_signup") == []


def _post_login(client: Client, *, login: str, password: str, next_url: str):
    return client.post(
        reverse("account_login"),
        {"login": login, "password": password, "next": next_url},
    )


def _signup_offer_hrefs(html: str) -> list[str]:
    """The signup links in the offer under the "Log in" button."""
    offers = lxml_html.fromstring(html).cssselect('[data-testid="signup-offer"]')
    return [
        href
        for offer in offers
        for href in _hrefs_to(lxml_html.tostring(offer).decode(), "account_signup")
    ]


@pytest.mark.django_db
def test_a_refused_login_shows_one_callout_that_offers_an_account(
    mock_site_context: object, apply_url: str
) -> None:
    response = _post_login(
        Client(),
        login="nobody@example.com",
        password="wrong-password",  # pragma: allowlist secret
        next_url=apply_url,
    )
    html = response.content.decode()
    (callout,) = _outermost_callouts(html)
    signup_hrefs = _hrefs_to(lxml_html.tostring(callout).decode(), "account_signup")

    assert response.status_code == 200
    assert response.context["form"].has_error(
        NON_FIELD_ERRORS, "email_password_mismatch"
    )
    assert callout.get("data-testid") == "login-errors"
    assert callout.get("data-tone") == "error"
    assert len(callout.cssselect('[role="alert"]')) == 1
    assert len(signup_hrefs) == 1
    query = parse_qs(urlparse(signup_hrefs[0]).query)
    assert query.get("next") == [apply_url]
    assert query.get("email") == ["nobody@example.com"]
    assert not lxml_html.fromstring(html).cssselect('[data-testid="signup-offer"]')


@pytest.mark.django_db
def test_callout_is_identical_for_a_known_and_an_unknown_email(
    mock_site_context, apply_url
):
    known_email: str = UserFactory().email
    unknown_email = "nobody@example.com"

    known_response = _post_login(
        Client(),
        login=known_email,
        password="wrong-password",  # pragma: allowlist secret
        next_url=apply_url,
    )
    unknown_response = _post_login(
        Client(),
        login=unknown_email,
        password="wrong-password",  # pragma: allowlist secret
        next_url=apply_url,
    )

    known_errors = _login_errors_html(known_response.content.decode())
    unknown_errors = _login_errors_html(unknown_response.content.decode())

    assert (
        known_errors.replace(quote_plus(known_email), quote_plus(unknown_email))
        == unknown_errors
    )


@pytest.mark.django_db
def test_a_blank_submit_shows_no_callout_and_offers_an_account(
    mock_site_context, apply_url
):
    response = _post_login(Client(), login="", password="", next_url=apply_url)
    html = response.content.decode()
    (offer_href,) = _signup_offer_hrefs(html)
    query = parse_qs(urlparse(offer_href).query)

    assert _login_errors_html(html) == ""
    assert query.get("next") == [apply_url]
    assert "email" not in query
    page = lxml_html.fromstring(html)
    for field_id in ("id_login_error", "id_password_error"):
        (error,) = page.cssselect(f"#{field_id}")
        assert len(error.cssselect('[data-tone="error"]')) == 1


@pytest.mark.django_db
def test_a_refused_login_offers_no_account_when_signups_are_closed(
    mock_site_context, apply_url
):
    SiteSignupPolicyFactory(allow_signups=False)

    response = _post_login(
        Client(),
        login="nobody@example.com",
        password="wrong-password",  # pragma: allowlist secret
        next_url=apply_url,
    )

    html = response.content.decode()
    (callout,) = _outermost_callouts(html)
    assert callout.get("data-tone") == "error"
    assert _hrefs_to(html, "account_signup") == []


@pytest.mark.django_db
def test_unusable_email_does_not_break_the_link(mock_site_context, apply_url):
    response = _post_login(
        Client(),
        login='"><script>',
        password="wrong-password",  # pragma: allowlist secret
        next_url=apply_url,
    )
    html = response.content.decode()

    assert "<script>" not in html
    (offer_href,) = _signup_offer_hrefs(html)
    assert parse_qs(urlparse(offer_href).query).get("email") == ['"><script>']


@pytest.mark.django_db
def test_signup_non_field_errors_are_one_alert(mock_site_context):
    response = Client().post(
        reverse("account_signup"),
        {
            "email": "bot@example.com",  # pragma: allowlist secret
            "password1": "TestPass123!xyz",  # pragma: allowlist secret
            "password2": "TestPass123!xyz",  # pragma: allowlist secret
            "first_name": "Kim",
            "last_name": "Ndlovu",
            "accept_terms": "on",
            "accept_privacy": "on",
            "fax_number": "555",
        },
    )

    (callout,) = _outermost_callouts(response.content.decode())
    assert callout.get("data-tone") == "error"
    assert len(callout.cssselect('[role="alert"]')) == 1


@pytest.mark.django_db
def test_an_unticked_consent_box_has_an_error_callout(
    mock_site_context, site, legal_repo_mock
):
    SiteSignupPolicyFactory(site=site, require_terms_acceptance=True)

    response = Client().post(reverse("account_signup"), {})

    page = lxml_html.fromstring(response.content.decode())
    for name in ("accept_terms", "accept_privacy"):
        (error,) = page.cssselect(f"#id_{name}_error")
        assert len(error.cssselect('[data-tone="error"]')) == 1


# The page django-axes serves once a login attempt is locked out.


def _lock_out(
    client: Client,
    email: str,
    url_name: str = "account_login",
    email_field: str = "login",
) -> _MonkeyPatchedWSGIResponse:
    """Submit failed logins until the pair is locked, and return that response."""
    login_url = reverse(url_name)
    credentials = {
        email_field: email,
        "password": "wrong-password",  # pragma: allowlist secret
    }
    responses = [
        client.post(login_url, credentials) for _ in range(settings.AXES_FAILURE_LIMIT)
    ]
    return responses[-1]


_OTHER_ERROR_TEMPLATES = (
    "400.html",
    "403.html",
    "403_client_ip.html",
    "403_csrf.html",
    "403_role_without_staff_member.html",
    "404.html",
    "429.html",
    "500.html",
    "503.html",
)


def _title(body: str) -> str:
    match = re.search(r"<title>(.*?)</title>", body, re.DOTALL)
    return match.group(1).strip() if match else ""


@pytest.mark.django_db
def test_lockout_serves_a_branded_page_with_a_route_forward_and_the_wait(
    mock_site_context, settings
) -> None:
    """The wait the page names follows AXES_COOLOFF_TIME, not a fixed guess: a
    page that says "a few minutes" beside an hour-long cool-off sends the visitor
    back to a sign-in form that still rejects them.
    """
    settings.AXES_COOLOFF_TIME = 2
    user = UserFactory()

    response = _lock_out(Client(), user.email)
    body = response.content.decode()
    templates = [t.name for t in response.templates]

    assert response.status_code == 429
    assert "accounts/lockout.html" in templates
    # The same panel as 429.html.
    assert "cotton/error-page.html" in templates
    routes = {
        link.get("href")
        for link in lxml_html.document_fromstring(body).cssselect("main a[href]")
    }
    assert {reverse("account_login"), reverse("account_reset_password")} <= routes
    assert "2\xa0hours" in body
    assert 'content="noindex"' in body
    for leak in (
        "Traceback",
        "deliberate failure",
        "RuntimeError",
        django.get_version(),
        "Reference:",
        "Error ID",
    ):
        assert leak not in body
    # Several error pages word `<title>` and `<h1>` alike, so only this notices
    # a lost or borrowed title block.
    assert _title(body)
    assert _title(body) not in {
        _title(render_to_string(name)) for name in _OTHER_ERROR_TEMPLATES
    }


@pytest.mark.django_db
def test_lockout_page_is_noindex_via_the_robots_block(mock_site_context, rf):
    """A real page that should not be indexed keeps its canonical link."""
    body = render_to_string("accounts/lockout.html", request=rf.get("/accounts/login/"))

    page = lxml_html.document_fromstring(body)
    assert page.xpath('//meta[@name="robots"]/@content') == ["noindex"]
    assert page.xpath('//link[@rel="canonical"]/@href') == [
        "http://testserver/accounts/login/"
    ]


@pytest.mark.django_db
def test_403_secondary_action_signs_out_and_reaches_login(
    mock_site_context, settings
) -> None:
    """A bare `{% url 'account_login' %}` would bounce an authenticated
    visitor straight back to their own dashboard without ever showing a
    form — the secondary action must sign the visitor out first.
    """
    settings.ACCOUNT_LOGOUT_ON_GET = False
    forward_url = f"{reverse('account_logout')}?next={reverse('account_login')}"
    authenticated_client = Client()
    authenticated_client.force_login(UserFactory())

    authenticated_response = authenticated_client.get(forward_url, follow=True)
    anonymous_response = Client().get(forward_url, follow=True)

    assert "account/logout.html" in [
        template.name for template in authenticated_response.templates
    ]
    assert "account/login.html" in [
        template.name for template in anonymous_response.templates
    ]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("url_name", "email_field"),
    [("admin:login", "username"), ("account_login", "login")],
)
def test_lockout_refuses_the_right_password_for_that_account_only(
    mock_site_context, url_name: str, email_field: str
) -> None:
    login_url = reverse(url_name)
    # UserFactory sets each password to the account's email address.
    locked, other = UserFactory.create_batch(2, superuser=True)
    EmailAddressFactory(user=locked)
    EmailAddressFactory(user=other)
    _lock_out(Client(), locked.email, url_name, email_field)
    locked_client, other_client = Client(), Client()

    # Sign-in ignores the address's case, so capitals must not get past the lockout.
    refused = locked_client.post(
        login_url, {email_field: locked.email.upper(), "password": locked.email}
    )
    other_client.post(login_url, {email_field: other.email, "password": other.email})

    assert refused.status_code == 429
    assert not get_user(locked_client).is_authenticated
    assert get_user(other_client) == other


def _fail_from_changing_addresses(email: str, url_name: str, email_field: str) -> None:
    """Fail to sign in to one account until the limit, each time from a new address."""
    for attempt in range(settings.AXES_FAILURE_LIMIT):
        Client().post(
            reverse(url_name),
            {
                email_field: email,
                "password": "wrong-password",  # pragma: allowlist secret
            },
            headers={"X-Real-IP": f"198.51.100.{attempt}"},
        )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("url_name", "email_field"),
    [("admin:login", "username"), ("account_login", "login")],
)
def test_failures_from_changing_addresses_lock_the_account(
    mock_site_context, settings, url_name: str, email_field: str
) -> None:
    settings.TRUSTED_PROXY_IP_HEADER = "X-Real-IP"
    settings.ALLAUTH_TRUSTED_CLIENT_IP_HEADER = "X-Real-IP"
    # UserFactory sets the password to the account's email address.
    user = UserFactory(superuser=True)
    EmailAddressFactory(user=user)
    _fail_from_changing_addresses(user.email, url_name, email_field)
    client = Client()

    response = client.post(
        reverse(url_name),
        {email_field: user.email, "password": user.email},
        headers={"X-Real-IP": "203.0.113.1"},
    )

    assert response.status_code == 429
    assert not get_user(client).is_authenticated


@pytest.mark.django_db
def test_the_signup_page_for_a_pending_apply_carries_it_to_login(
    mock_site_context, apply_url
):
    response = Client().get(f"{reverse('account_signup')}?next={apply_url}")
    html = response.content.decode()
    non_header_html = html.replace(_header_html(html), "")
    login_hrefs = _hrefs_to(html, "account_login")

    # One link in the header and one in the form.
    assert [_next_param(href) for href in login_hrefs] == [apply_url, apply_url]
    assert len(_hrefs_to(non_header_html, "account_login")) == 1


@pytest.mark.django_db
def test_email_from_query_prefills_the_form(mock_site_context):
    response = Client().get(f"{reverse('account_signup')}?email=a@b.example")

    assert 'value="a@b.example"' in response.content.decode()


@pytest.mark.django_db
def test_invalid_email_from_query_is_dropped(mock_site_context):
    response = Client().get(f"{reverse('account_signup')}?email=not-an-email")

    assert "not-an-email" not in response.content.decode()


# The signup and email-confirmation flow surfaces Django messages as toasts.
#
# Allauth ships templates for `account/messages/email_confirmation_sent.txt`
# and `account/messages/email_confirmed.txt` and calls `add_message` from
# its email-verification flow. This test guards that those messages reach
# the toast live regions on the post-signup and post-confirm landing pages.


def _assert_toast_body(html: str, region_id: str, expected_text: str) -> None:
    """Assert the response renders a toast in the named region containing `expected_text`."""
    region_marker = f'id="{region_id}"'
    assert region_marker in html, f"region {region_id} missing from response"
    region_start = html.find(region_marker)
    # Take a generous slice — the toast container is the next ~4kB.
    region_slice = html[region_start : region_start + 8000]
    assert '<div id="toast-' in region_slice, (
        f"no toast node in region {region_id}; slice: {region_slice[:500]!r}"
    )
    assert expected_text in region_slice, (
        f"expected '{expected_text}' in toast region {region_id}; slice: {region_slice!r}"
    )


@pytest.mark.django_db
def test_signing_up_shows_the_confirmation_toast_and_emits_the_sign_up_event(
    mock_site_context: object, stand_in_analytics: None
) -> None:
    """`save_user` runs before allauth touches the session, and mandatory email
    verification defers login, so the event recorded during signup must survive
    allauth's own redirect chain to the page the new user lands on. Guards
    against a later allauth upgrade changing that chain.
    """
    with patch("freedom_ls.webhooks.events.attempt_delivery"):
        response = Client().post(
            reverse("account_signup"),
            {
                "email": "msg-signup@example.com",  # pragma: allowlist secret
                "password1": "TestPass123!xyz",  # pragma: allowlist secret
                "password2": "TestPass123!xyz",  # pragma: allowlist secret
                "first_name": "Msg",
                "last_name": "Test",
                "accept_terms": "on",
                "accept_privacy": "on",
            },
            follow=True,
        )
    html = response.content.decode()

    assert response.status_code == 200
    _assert_toast_body(html, "toast-region-polite", "msg-signup@example.com")
    assert emitted_events(html) == [{"name": "sign_up", "params": {"method": "email"}}]


@pytest.mark.django_db
def test_email_confirmation_renders_success_toast(mock_site_context) -> None:
    """Post-confirm landing page should render a success toast in the polite region."""
    client = Client()
    client.post(
        reverse("account_signup"),
        {
            "email": "msg-confirm@example.com",  # pragma: allowlist secret
            "password1": "TestPass123!xyz",  # pragma: allowlist secret
            "password2": "TestPass123!xyz",  # pragma: allowlist secret
            "first_name": "Msg",
            "last_name": "Confirm",
            "accept_terms": "on",
            "accept_privacy": "on",
        },
    )

    email_address = EmailAddress.objects.get(email="msg-confirm@example.com")
    key = EmailConfirmationHMAC(email_address).key
    confirm_url = reverse("account_confirm_email", args=[key])

    response = client.post(confirm_url, follow=True)

    assert response.status_code == 200
    _assert_toast_body(
        response.content.decode(),
        "toast-region-polite",
        "msg-confirm@example.com",
    )


# The post-auth target survives every login/signup link on the auth pages.
#
# An anonymous visitor who is redirected to sign-in or sign-up with a `next`
# target reaches that target after authenticating, however they authenticate —
# whether they use the in-form link or the header's Login/Sign up buttons.


def _signup_via(client: Client, signup_href: str, email: str) -> str:
    """Sign up from `signup_href`, confirm the email and return the landing path."""
    signup_page = client.get(signup_href)
    next_values = re.findall(
        r'name="next"[^>]*value="([^"]*)"', signup_page.content.decode()
    )
    payload = {
        "email": email,
        "password1": "TestPass123!xyz",  # pragma: allowlist secret
        "password2": "TestPass123!xyz",  # pragma: allowlist secret
        "first_name": "Signup",
        "last_name": "Visitor",
        "accept_terms": "on",
        "accept_privacy": "on",
    }
    if next_values:
        payload["next"] = unescape(next_values[0])
    client.post(signup_href, payload)

    token = EmailConfirmationHMAC(EmailAddress.objects.get(email=email))
    confirmed = client.post(
        reverse("account_confirm_email", args=[token.key]), follow=False
    )
    return confirmed["Location"]


@pytest.mark.django_db
def test_a_signup_link_on_the_login_page_lands_on_the_apply_page(
    mock_site_context, apply_url
):
    """The sign-in page is reached directly with a pending apply-page `next`, as
    the header's own Login link reaches it."""
    client = Client()
    html = client.get(f"{reverse('account_login')}?next={apply_url}").content.decode()
    (header_link,) = _hrefs_to(_header_html(html), "account_signup")
    (form_link,) = _hrefs_to(html.replace(_header_html(html), ""), "account_signup")

    landing = _signup_via(client, form_link, "in-form@example.com")

    # The header link is the same request, so it lands there too.
    assert header_link == form_link
    assert landing == apply_url


# Tests for `acquisition_login_required`, the login_required variant that
# sends an anonymous visitor to signup rather than straight to login.


def _view(request: HttpRequest) -> HttpResponse:
    return HttpResponse("view reached")


@pytest.mark.django_db
def test_anonymous_request_is_sent_to_signup_with_next(mock_site_context, rf):
    request = rf.get("/somewhere/?a=1")
    request.user = AnonymousUser()

    response = acquisition_login_required(_view)(request)

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("account_signup"))
    assert _next_param(response["Location"]) == "/somewhere/?a=1"


@pytest.mark.django_db
def test_authenticated_request_reaches_the_view(mock_site_context, rf):
    request = rf.get("/somewhere/")
    request.user = UserFactory()

    response = acquisition_login_required(_view)(request)

    assert response.content == b"view reached"


@pytest.mark.django_db
def test_htmx_request_gets_hx_redirect(mock_site_context, rf):
    request = rf.get("/somewhere/?a=1", HTTP_HX_REQUEST="true")
    request.user = AnonymousUser()

    response = acquisition_login_required(_view)(request)

    assert response.status_code == 204
    assert response["HX-Redirect"].startswith(reverse("account_signup"))
    assert _next_param(response["HX-Redirect"]) == "/somewhere/?a=1"


@pytest.mark.django_db
def test_signups_closed_sends_the_visitor_to_login(mock_site_context, rf):
    SiteSignupPolicyFactory(allow_signups=False)
    request = rf.get("/somewhere/?a=1")
    request.user = AnonymousUser()

    response = acquisition_login_required(_view)(request)

    assert response["Location"].startswith(reverse("account_login"))
    assert _next_param(response["Location"]) == "/somewhere/?a=1"


@pytest.mark.django_db
def test_no_policy_row_follows_the_global_setting(mock_site_context, rf, settings):
    settings.ALLOW_SIGN_UPS = False
    request = rf.get("/somewhere/?a=1")
    request.user = AnonymousUser()

    response = acquisition_login_required(_view)(request)

    assert response["Location"].startswith(reverse("account_login"))


@pytest.mark.django_db
def test_a_view_under_plain_login_required_is_unaffected(mock_site_context, rf):
    request = rf.get("/somewhere/?a=1")
    request.user = AnonymousUser()

    response = login_required(_view)(request)

    assert response["Location"].startswith(reverse("account_login"))


# The failure rate limits that sit above the account lockout.
#
# The lockout keys on address and username together, so it never fires on an
# address working through many usernames, nor on many addresses working through
# one account. allauth's `login_failed` limit is what catches both.


LOGIN_FAILED_LIMIT = "10/m/ip,5/5m/key"


def _post_wrong_password_login(client: Client, email: str):
    return client.post(
        reverse("account_login"),
        {"login": email, "password": "wrong-password"},  # pragma: allowlist secret
    )


# In a concrete project `config` is the project's own package, so this would
# check the project's settings_base instead of FLS's.
@pytest.mark.fls_internal
def test_shipped_password_validators_reject_a_password_copied_from_the_email() -> None:
    """Reads settings_base directly: settings_dev empties the validator list."""
    from config import settings_base

    validators = get_password_validators(settings_base.AUTH_PASSWORD_VALIDATORS)
    user = User(email="marigold.tester@example.com")

    with pytest.raises(ValidationError) as rejection:
        validate_password("marigold.tester", user=user, password_validators=validators)

    assert rejection.value.error_list[0].code == "password_too_similar"


@pytest.mark.ci_only
@pytest.mark.django_db
def test_failed_logins_from_one_address_are_capped_before_any_lockout(
    mock_site_context,
) -> None:
    """One address working through many usernames is capped, and never locked.

    Eleven failures from one client, each naming a different address, leave every
    address and username pair on one failure, so the lockout cannot fire. The
    eleventh comes back as the login form carrying allauth's own error rather
    than the lockout page.
    """
    cache.clear()
    client = Client()

    with override_settings(ACCOUNT_RATE_LIMITS={"login_failed": LOGIN_FAILED_LIMIT}):
        for attempt in range(10):
            allowed = _post_wrong_password_login(client, f"spray{attempt}@example.com")
            assert not allowed.context["form"].has_error(
                NON_FIELD_ERRORS, "too_many_login_attempts"
            )

        throttled = _post_wrong_password_login(client, "spray10@example.com")

    assert throttled.context["form"].has_error(
        NON_FIELD_ERRORS, "too_many_login_attempts"
    )
    assert "accounts/lockout.html" not in [
        template.name for template in throttled.templates
    ]


# Integration test that allauth's `ACCOUNT_RATE_LIMITS` actually fires for signup.
#
# Marked `@pytest.mark.ci_only` because the windows are real-time and the
# controlled wall-clock waits make the test too slow for a tight local loop.
# The default local `uv run pytest` invocation excludes `ci_only`. CI must
# include it (e.g. `uv run pytest -m "ci_only or not ci_only"`).
#
# This guards against silent regressions from a typo'd allauth setting key
# or the wrong value-format.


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


@pytest.mark.ci_only
@pytest.mark.django_db
def test_signup_throttles_after_per_ip_limit(mock_site_context):
    """The third signup within the per-IP window is throttled by allauth."""
    client = Client()

    with override_settings(ACCOUNT_RATE_LIMITS={"signup": "2/m/ip"}):
        _post_signup(client, "r0@example.com")
        _post_signup(client, "r1@example.com")
        throttled = _post_signup(client, "r2@example.com")

    # allauth returns HTTP 429 for rate-limited signups.
    assert throttled.status_code == 429


@pytest.mark.django_db
def test_the_retired_picture_url_is_a_404(mock_site_context):
    client = Client()
    client.force_login(UserFactory())

    response = client.get("/accounts/profile/picture/")

    assert response.status_code == 404


PERSONAL_DETAILS_PATH = "/accounts/profile/personal-details"


@pytest.mark.django_db
def test_the_profile_url_redirects_to_personal_details(mock_site_context):
    client = Client()
    client.force_login(UserFactory())

    response = client.get("/accounts/profile/")

    assert response.status_code == 302
    assert response.url == PERSONAL_DETAILS_PATH


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/accounts/profile/"),
        ("get", PERSONAL_DETAILS_PATH),
        ("get", f"{PERSONAL_DETAILS_PATH}/__panels/name"),
        ("post", f"{PERSONAL_DETAILS_PATH}/__panels/name/__actions/edit_name"),
    ],
)
def test_anonymous_requests_to_the_account_area_go_to_login(
    mock_site_context, method, path
):
    response = getattr(Client(), method)(path)

    assert response.status_code == 302
    assert reverse("account_login") in response.url


@pytest.mark.django_db
@pytest.mark.parametrize(
    "make_user",
    [
        lambda: UserFactory(first_name="Ada", last_name="Lovelace"),
        lambda: UserFactory(first_name="Ada", last_name="Lovelace", staff=True),
        lambda: UserFactory(first_name="Ada", last_name="Lovelace", superuser=True),
    ],
    ids=["learner", "educator", "admin"],
)
def test_every_kind_of_user_reads_and_saves_their_own_name_and_picture(
    mock_site_context, pathless_profile_picture_storage, make_user
):
    user = make_user()
    client = Client()
    client.force_login(user)

    page = client.get(PERSONAL_DETAILS_PATH)
    saved = client.post(
        f"{PERSONAL_DETAILS_PATH}/__panels/name/__actions/edit_name",
        {"first_name": "Grace", "last_name": "Hopper"},
        headers={"HX-Request": "true"},
    )

    user.refresh_from_db()
    assert page.status_code == 200
    assert 'value="Ada"' in page.content.decode()
    assert 'value="Lovelace"' in page.content.decode()
    assert saved.status_code == 200
    assert (user.first_name, user.last_name) == ("Grace", "Hopper")
    assert _toast_severities(saved.content.decode()) == ["success"]
    assert 'id="header-avatar"' in saved.content.decode()

    uploaded = client.post(
        f"{PERSONAL_DETAILS_PATH}/__panels/profile-picture/__actions/upload_profile_picture",
        {"profile_picture": SimpleUploadedFile("me.jpg", jpeg_bytes())},
        headers={"HX-Request": "true"},
    )

    user.refresh_from_db()
    assert uploaded.status_code == 200
    assert user.profile_picture
    assert _toast_severities(uploaded.content.decode()) == ["success"]
    assert 'id="header-avatar"' in uploaded.content.decode()


@pytest.mark.django_db
def test_personal_details_renders_in_the_account_shell(mock_site_context, site):
    client = Client()
    client.force_login(UserFactory())

    response = client.get(PERSONAL_DETAILS_PATH)
    html = response.content.decode()
    page = lxml.html.fromstring(html)

    assert re.search(r'<nav id="sidebar-nav"[^>]*aria-label="Account"', html)
    assert re.search(rf'<a href="{PERSONAL_DETAILS_PATH}"\s+aria-current="page"', html)
    for element_id in (
        "interface-main",
        "main-content",
        "instance-header",
        "app-modal",
        "app-modal-body",
        "quick-view",
        "scope-announcer",
    ):
        assert f'id="{element_id}"' in html
    title = re.search(r"<title>(.*?)</title>", html, re.DOTALL)
    assert title is not None
    assert response.context["site_title"] in title.group(1)
    assert html.count('aria-label="Open navigation panel"') == 1
    assert 'data-storage-key="sidebar-account"' in html
    assert_renders_one_shell(html)
    assert html.count('id="page-title"') == 1

    nav = html[html.index('<nav id="sidebar-nav"') :]
    nav = nav[: nav.index("</nav>")]
    assert "hx-get" not in nav
    assert "hx-boost" not in nav

    # No dialog is open, so the site header and footer keep focus.
    assert not page.cssselect("body > header[inert], body > footer[inert]")

    # Each form posts without JavaScript.
    (name_form,) = page.xpath("//form[@id='account-name-form']")
    (picture_form,) = page.xpath("//form[@id='account-picture-form']")
    assert (name_form.get("method"), name_form.get("action")) == (
        "post",
        f"{PERSONAL_DETAILS_PATH}/__panels/name/__actions/edit_name",
    )
    assert (picture_form.get("method"), picture_form.get("action")) == (
        "post",
        f"{PERSONAL_DETAILS_PATH}/__panels/profile-picture/__actions/upload_profile_picture",
    )
    assert len(name_form.xpath(".//input[@name='csrfmiddlewaretoken']")) == 1
    assert len(picture_form.xpath(".//input[@name='csrfmiddlewaretoken']")) == 1


@pytest.mark.django_db
def test_shell_page_renders_one_compact_footer_after_main(mock_site_context):
    client = Client()
    client.force_login(UserFactory())

    body = client.get(PERSONAL_DETAILS_PATH).content.decode()

    # Panels may carry their own <footer>; the site footer is the only one that
    # is a direct child of <body>.
    page = lxml.html.fromstring(body)
    footers = page.cssselect("body > footer")
    assert len(footers) == 1
    assert is_after(footers[0], page.cssselect("main")[0])
    assert 'data-compact="true"' in body
    terms_url = reverse("accounts:legal_doc", kwargs={"doc_type": "terms"})
    privacy_url = reverse("accounts:legal_doc", kwargs={"doc_type": "privacy"})
    assert body.index(terms_url) < body.index(privacy_url)


@pytest.mark.django_db
def test_an_htmx_navigation_swaps_the_account_nav_after_the_framework_nav(
    mock_site_context,
):
    client = Client()
    client.force_login(UserFactory())

    html = client.get(
        PERSONAL_DETAILS_PATH,
        headers={"HX-Request": "true", "HX-Target": "main-content"},
    ).content.decode()

    account_nav = html.rindex('aria-label="Account"')
    assert 'hx-swap-oob="true"' in html[account_nav:]
    assert html.index('aria-label="Sections"') < account_nav


@pytest.mark.django_db
def test_login_without_the_client_ip_header_shows_the_client_ip_page(
    mock_site_context,
) -> None:
    with override_settings(TRUSTED_PROXY_IP_HEADER="X-Real-IP"):
        response = Client().post(
            reverse("account_login"),
            {
                "login": "nobody@example.com",
                "password": "wrong-password",  # pragma: allowlist secret
            },
        )

    assert response.status_code == 403
    assert "403_client_ip.html" in [t.name for t in response.templates]
    assert "X-Real-IP" not in response.content.decode()


# Without allauth's per-IP rate limit, nothing refuses the request until the
# sign-in that follows signup, by which point the account would exist.
@pytest.mark.django_db
def test_signup_without_the_client_ip_header_creates_no_account(
    mock_site_context,
) -> None:
    with override_settings(TRUSTED_PROXY_IP_HEADER="X-Real-IP"):
        response = Client().post(
            reverse("account_signup"),
            {
                "email": "new@example.com",
                "password1": "Zq9!xkjhgfdsa",  # pragma: allowlist secret
                "password2": "Zq9!xkjhgfdsa",  # pragma: allowlist secret
                "first_name": "New",
                "last_name": "Person",
                "accept_terms": "on",
                "accept_privacy": "on",
            },
        )

    assert response.status_code == 403
    assert "403_client_ip.html" in [t.name for t in response.templates]
    assert not User._base_manager.filter(email="new@example.com").exists()


# Production names the header to allauth too, and allauth's rate limits then
# refuse the request before any FLS code reads the address.
@pytest.mark.django_db
@pytest.mark.parametrize(
    ("url_name", "data"),
    [
        (
            "account_login",
            {
                "login": "nobody@example.com",
                "password": "wrong-password",  # pragma: allowlist secret
            },
        ),
        (
            "account_signup",
            {
                "email": "new@example.com",
                "password1": "Zq9!xkjhgfdsa",  # pragma: allowlist secret
                "password2": "Zq9!xkjhgfdsa",  # pragma: allowlist secret
            },
        ),
        ("account_reset_password", {"email": "nobody@example.com"}),
    ],
)
def test_allauth_without_the_client_ip_header_shows_the_client_ip_page(
    mock_site_context, url_name: str, data: dict[str, str]
) -> None:
    with override_settings(
        TRUSTED_PROXY_IP_HEADER="X-Real-IP",
        ALLAUTH_TRUSTED_CLIENT_IP_HEADER="X-Real-IP",
        ACCOUNT_RATE_LIMITS={
            "login": "30/m/ip",
            "signup": "20/m/ip",
            "reset_password": "20/m/ip",  # pragma: allowlist secret
        },
    ):
        response = Client().post(reverse(url_name), data)

    assert response.status_code == 403
    assert "403_client_ip.html" in [t.name for t in response.templates]


# Verification links that allauth no longer accepts.


@pytest.fixture
def unverified_address(db: None, mock_site_context: Site) -> EmailAddress:
    user = UserFactory()
    return EmailAddress.objects.create(
        user=user, email=user.email, primary=True, verified=False
    )


def _expired_key(address: EmailAddress) -> str:
    with time_machine.travel(timezone.now() - timedelta(days=10)):
        key: str = EmailConfirmationHMAC(address).key
    return key


def _confirm_url(key: str) -> str:
    return reverse("account_confirm_email", args=[key])


def test_allauth_confirm_url_resolves_to_the_fls_view(
    unverified_address: EmailAddress,
) -> None:
    key = EmailConfirmationHMAC(unverified_address).key

    match = resolve(_confirm_url(key))

    assert match.func.view_class is FLSConfirmEmailView


@pytest.mark.parametrize(
    ("verified", "expected"),
    [(None, "invalid"), (False, "expired"), (True, "already_verified")],
)
def test_email_confirm_state_names_each_input(
    verified: bool | None, expected: str
) -> None:
    address = None if verified is None else EmailAddress(verified=verified)

    assert email_confirm_state(address) == expected


def test_an_expired_key_for_an_unverified_address_offers_a_resend(
    unverified_address: EmailAddress,
) -> None:
    key = _expired_key(unverified_address)

    response = Client().get(_confirm_url(key))

    assert response.status_code == 200
    assert response.context["state"] == "expired"
    assert 'id="sidebar-nav"' not in response.content.decode()
    form = lxml.html.fromstring(response.content.decode()).xpath(
        "//form[@action=$action]",
        action=reverse("accounts:resend_email_verification_link"),
    )
    assert len(form) == 1
    assert form[0].xpath("string(.//input[@name='key']/@value)") == key


def test_an_expired_key_for_a_verified_address_is_already_verified(
    unverified_address: EmailAddress,
) -> None:
    key = _expired_key(unverified_address)
    unverified_address.verified = True
    unverified_address.save()

    response = Client().get(_confirm_url(key))

    assert response.status_code == 200
    assert response.context["state"] == "already_verified"
    assert reverse("account_login") in response.content.decode()
    assert 'id="sidebar-nav"' not in response.content.decode()


def test_a_tampered_key_is_invalid(unverified_address: EmailAddress) -> None:
    key = _expired_key(unverified_address)

    response = Client().get(_confirm_url(key + "x"))

    assert response.status_code == 200
    assert response.context["state"] == "invalid"
    assert 'id="sidebar-nav"' not in response.content.decode()


def test_a_key_for_another_sites_address_is_invalid(
    db: None, mock_site_context: Site
) -> None:
    other_user = UserFactory(site=SiteFactory())
    address = EmailAddress.objects.create(
        user=other_user, email=other_user.email, primary=True, verified=False
    )

    response = Client().get(_confirm_url(_expired_key(address)))

    assert response.context["state"] == "invalid"


@pytest.fixture
def other_site_address(db: None, mock_site_context: Site) -> EmailAddress:
    other_user = UserFactory(site=SiteFactory())
    return EmailAddress.objects.create(
        user=other_user, email=other_user.email, primary=True, verified=False
    )


def test_an_unexpired_key_for_another_sites_address_is_invalid(
    other_site_address: EmailAddress,
) -> None:
    key = EmailConfirmationHMAC(other_site_address).key

    response = Client().get(_confirm_url(key))

    assert response.context["state"] == "invalid"


def test_confirming_another_sites_address_answers_404(
    other_site_address: EmailAddress,
) -> None:
    key = EmailConfirmationHMAC(other_site_address).key

    response = Client().post(_confirm_url(key))

    assert response.status_code == 404
    other_site_address.refresh_from_db()
    assert not other_site_address.verified


def test_a_valid_key_still_renders_the_confirm_form(
    unverified_address: EmailAddress,
) -> None:
    key = EmailConfirmationHMAC(unverified_address).key

    response = Client().get(_confirm_url(key))

    assert response.status_code == 200
    assert "state" not in response.context
    assert 'type="submit"' in response.content.decode()
    assert reverse("accounts:resend_email_verification_link") not in (
        response.content.decode()
    )


def test_resend_sends_one_fresh_link(unverified_address: EmailAddress) -> None:
    key = _expired_key(unverified_address)

    response = Client().post(
        reverse("accounts:resend_email_verification_link"), {"key": key}
    )

    assert response.status_code == 302
    assert response["Location"] == reverse("account_email_verification_sent")
    assert [message.to for message in mail.outbox] == [[unverified_address.email]]


@override_settings(ACCOUNT_RATE_LIMITS={"confirm_email": "1/3m/key"})
def test_a_second_resend_inside_the_limit_answers_429(
    unverified_address: EmailAddress,
) -> None:
    cache.clear()
    key = _expired_key(unverified_address)
    client = Client()
    url = reverse("accounts:resend_email_verification_link")
    client.post(url, {"key": key})

    response = client.post(url, {"key": key})

    assert response.status_code == 429
    assert "account/email_confirm.html" in [t.name for t in response.templates]
    assert response.context["resend_limited"] is True
    assert 'id="sidebar-nav"' not in response.content.decode()
    assert len(mail.outbox) == 1


def test_resend_for_a_verified_address_sends_nothing(
    unverified_address: EmailAddress,
) -> None:
    key = _expired_key(unverified_address)
    unverified_address.verified = True
    unverified_address.save()

    response = Client().post(
        reverse("accounts:resend_email_verification_link"), {"key": key}
    )

    assert response["Location"] == reverse("accounts:confirm_email", args=[key])
    assert mail.outbox == []


def test_resend_for_a_tampered_key_sends_nothing(
    unverified_address: EmailAddress,
) -> None:
    key = _expired_key(unverified_address) + "x"

    response = Client().post(
        reverse("accounts:resend_email_verification_link"), {"key": key}
    )

    assert response["Location"] == reverse("accounts:confirm_email", args=[key])
    assert mail.outbox == []


def test_resend_for_another_sites_key_sends_nothing(
    db: None, mock_site_context: Site
) -> None:
    other_user = UserFactory(site=SiteFactory())
    address = EmailAddress.objects.create(
        user=other_user, email=other_user.email, primary=True, verified=False
    )
    key = _expired_key(address)

    response = Client().post(
        reverse("accounts:resend_email_verification_link"), {"key": key}
    )

    assert response["Location"] == reverse("accounts:confirm_email", args=[key])
    assert mail.outbox == []


def test_resend_with_a_key_the_url_cannot_hold_goes_to_login(
    unverified_address: EmailAddress,
) -> None:
    response = Client().post(
        reverse("accounts:resend_email_verification_link"), {"key": "a/b"}
    )

    assert response["Location"] == reverse("account_login")
    assert mail.outbox == []


def test_resend_without_a_key_goes_to_login(db: None, mock_site_context: Site) -> None:
    response = Client().post(reverse("accounts:resend_email_verification_link"))

    assert response["Location"] == reverse("account_login")


def test_resend_rejects_get_and_sends_nothing(
    unverified_address: EmailAddress,
) -> None:
    key = _expired_key(unverified_address)

    response = Client().get(
        reverse("accounts:resend_email_verification_link"), {"key": key}
    )

    assert response.status_code == 405
    assert mail.outbox == []


@pytest.mark.django_db
def test_csrf_token_gives_a_fresh_token_and_no_user_when_signed_out(
    mock_site_context,
):
    response = Client().get(reverse("accounts:csrf_token"))

    assert response.status_code == 200
    assert "no-store" in response["Cache-Control"]
    assert response.json()["user"] == ""
    assert response.json()["token"]
    assert response.cookies[settings.CSRF_COOKIE_NAME].value


@pytest.mark.django_db
def test_csrf_token_names_the_signed_in_user(mock_site_context):
    user = UserFactory()
    client = Client()
    client.force_login(user)

    response = client.get(reverse("accounts:csrf_token"))

    assert response.json()["user"] == str(user.pk)


@pytest.mark.django_db
def test_csrf_token_answers_a_user_with_an_incomplete_registration(
    mock_site_context, site
):
    SiteSignupPolicyFactory(site=site, additional_registration_forms=[PHONE_FORM_PATH])
    user = UserFactory()
    client = Client()
    client.force_login(user)

    response = client.get(reverse("accounts:csrf_token"))

    assert response.status_code == 200
    assert response.json()["user"] == str(user.pk)

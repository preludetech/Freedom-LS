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
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpRequest, HttpResponse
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
    _alert_html,
    _header_html,
    _hrefs_to,
    _login_errors_html,
    _next_param,
)
from freedom_ls.accounts.tests._completion_view_fixtures import STORED_PHONE_NUMBERS
from freedom_ls.accounts.tests.profile_picture_samples import jpeg_bytes
from freedom_ls.accounts.views import FLSConfirmEmailView, email_confirm_state
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.shell_page import assert_renders_one_shell

if TYPE_CHECKING:
    # Stub-only: the test client's response carries `templates`, which a plain
    # HttpResponse does not.
    from django.test.client import _MonkeyPatchedWSGIResponse


# Tests for the registration-completion view.


PHONE_FORM_PATH = "freedom_ls.accounts.tests._completion_view_fixtures.PhoneNumberForm"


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


# The login page names itself and carries a button-weight switch to signup.
#
# An anonymous visitor who lands on `/accounts/login/` should be able to tell,
# at a glance, that this is the login page, and find a prominent way to sign up
# instead if they don't already have an account.


def _title_html(html: str) -> str:
    """The `<title>…</title>` fragment of the page."""
    match = re.search(r"<title.*?</title>", html, re.DOTALL)
    assert match, "page has no <title> element"
    return match.group(0)


@pytest.fixture
def apply_url(course_with_topic):
    course = course_with_topic(access_type="application_gated")
    return reverse("course_applications:apply", kwargs={"course_slug": course.slug})


@pytest.fixture
def login_page(mock_site_context, apply_url):
    response = Client().get(f"{reverse('account_login')}?next={apply_url}")
    return apply_url, response.content.decode()


@pytest.mark.django_db
def test_heading_says_log_in(login_page):
    _, html = login_page

    assert "<h1>Log in</h1>" in html
    assert "Log in" in _title_html(html)


@pytest.mark.django_db
def test_switch_to_signup_is_a_link_labelled_create_an_account(login_page):
    apply_url, html = login_page
    non_header_html = html.replace(_header_html(html), "")

    switch_hrefs = _hrefs_to(non_header_html, "account_signup")

    assert len(switch_hrefs) == 1
    assert "Create an account" in non_header_html
    assert _next_param(switch_hrefs[0]) == apply_url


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
    assert "Create an account" not in html


@pytest.mark.django_db
def test_login_password_input_has_one_show_hide_button(login_page):
    _, html = login_page
    root = lxml_html.fromstring(html)

    password_input = root.cssselect("input[name='password']")[0]
    buttons = root.cssselect("button[aria-controls]")

    assert password_input.get("type") == "password"
    assert password_input.get("autocomplete") == "current-password"
    assert [b.get("aria-controls") for b in buttons] == [password_input.get("id")]


@pytest.mark.django_db
def test_password_reset_link_still_renders(login_page):
    _, html = login_page

    assert _hrefs_to(html, "account_reset_password") != []


def _post_login(client: Client, *, login: str, password: str, next_url: str):
    return client.post(
        reverse("account_login"),
        {"login": login, "password": password, "next": next_url},
    )


@pytest.mark.django_db
def test_failed_login_shows_an_error_callout_then_the_signup_callout(
    mock_site_context: object, apply_url: str
) -> None:
    response = _post_login(
        Client(),
        login="nobody@example.com",
        password="wrong-password",  # pragma: allowlist secret
        next_url=apply_url,
    )
    html = response.content.decode()
    alert_html = _alert_html(html)
    errors_html = _login_errors_html(html)

    assert response.status_code == 200
    assert "callout-error" in alert_html
    assert "not correct" in alert_html
    assert "New here?" not in alert_html
    assert "New here?" in errors_html
    assert "Create an account" in errors_html


@pytest.mark.django_db
def test_callout_link_carries_next_and_the_typed_email(mock_site_context, apply_url):
    response = _post_login(
        Client(),
        login="nobody@example.com",
        password="wrong-password",  # pragma: allowlist secret
        next_url=apply_url,
    )
    errors_html = _login_errors_html(response.content.decode())
    signup_hrefs = _hrefs_to(errors_html, "account_signup")

    assert len(signup_hrefs) == 1
    query = parse_qs(urlparse(signup_hrefs[0]).query)
    assert query.get("next") == [apply_url]
    assert query.get("email") == ["nobody@example.com"]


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
def test_callout_shows_on_a_blank_submit(mock_site_context, apply_url):
    response = _post_login(Client(), login="", password="", next_url=apply_url)
    errors_html = _login_errors_html(response.content.decode())
    signup_hrefs = _hrefs_to(errors_html, "account_signup")

    assert errors_html
    assert "New here?" in errors_html
    assert len(signup_hrefs) == 1
    assert "email" not in parse_qs(urlparse(signup_hrefs[0]).query)


@pytest.mark.django_db
def test_callout_does_not_render_on_a_clean_get(login_page):
    _, html = login_page

    assert "New here?" not in _login_errors_html(html)


@pytest.mark.django_db
def test_callout_is_hidden_when_signups_closed(mock_site_context, apply_url):
    SiteSignupPolicyFactory(allow_signups=False)

    response = _post_login(
        Client(),
        login="nobody@example.com",
        password="wrong-password",  # pragma: allowlist secret
        next_url=apply_url,
    )

    errors_html = _login_errors_html(response.content.decode())
    assert errors_html
    assert _hrefs_to(errors_html, "account_signup") == []


@pytest.mark.django_db
def test_unusable_email_does_not_break_the_link(mock_site_context, apply_url):
    response = _post_login(
        Client(),
        login='"><script>',
        password="wrong-password",  # pragma: allowlist secret
        next_url=apply_url,
    )
    html = response.content.decode()
    errors_html = _login_errors_html(html)

    assert "<script>" not in html
    signup_hrefs = _hrefs_to(errors_html, "account_signup")
    assert len(signup_hrefs) == 1
    assert parse_qs(urlparse(signup_hrefs[0]).query).get("email") == ['"><script>']


# The page django-axes serves once a login attempt is locked out.


# The bare body django-axes returns when no lockout template is configured.
AXES_DEFAULT_BODY = "Account locked: too many login attempts"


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


@pytest.mark.django_db
def test_lockout_serves_the_branded_page(mock_site_context) -> None:
    user = UserFactory()

    response = _lock_out(Client(), user.email)

    assert response.status_code == 429
    assert "accounts/lockout.html" in [t.name for t in response.templates]


@pytest.mark.django_db
def test_lockout_renders_the_shared_error_panel(mock_site_context) -> None:
    """Lockout and 429.html must render the same panel."""
    user = UserFactory()

    response = _lock_out(Client(), user.email)

    assert "429 · Account locked" in response.content.decode()


@pytest.mark.django_db
def test_lockout_page_offers_a_route_forward(mock_site_context) -> None:
    """A locked-out visitor must not land on a dead end."""
    user = UserFactory()

    response = _lock_out(Client(), user.email)
    body = response.content.decode()

    assert AXES_DEFAULT_BODY not in body
    assert reverse("account_login") in body
    assert reverse("account_reset_password") in body


@pytest.mark.django_db
def test_lockout_page_promises_the_configured_cool_off(
    mock_site_context, settings
) -> None:
    """The wait the page names must follow AXES_COOLOFF_TIME, not a fixed
    guess: a page that says "a few minutes" beside an hour-long cool-off sends
    the visitor back to a sign-in form that still rejects them.
    """
    settings.AXES_COOLOFF_TIME = 2
    user = UserFactory()

    response = _lock_out(Client(), user.email)

    assert "paused for about 2\xa0hours" in response.content.decode()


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


# The signup page names itself and carries a button-weight switch to login.
#
# An anonymous visitor who lands on `/accounts/signup/` should be able to tell,
# at a glance, that this is the signup page, and find a prominent way to log in
# instead if they already have an account.


@pytest.fixture
def signup_page(mock_site_context, apply_url):
    response = Client().get(f"{reverse('account_signup')}?next={apply_url}")
    return apply_url, response.content.decode()


@pytest.mark.django_db
def test_heading_says_create_an_account(signup_page):
    _, html = signup_page

    assert "<h1>Create an account</h1>" in html
    assert "Create an account" in _title_html(html)


@pytest.mark.django_db
def test_switch_to_login_is_a_link_labelled_log_in(signup_page):
    apply_url, html = signup_page
    non_header_html = html.replace(_header_html(html), "")

    switch_hrefs = _hrefs_to(non_header_html, "account_login")

    assert len(switch_hrefs) == 1
    assert "Log in" in non_header_html
    assert _next_param(switch_hrefs[0]) == apply_url


@pytest.mark.django_db
def test_email_from_query_prefills_the_form(mock_site_context):
    response = Client().get(f"{reverse('account_signup')}?email=a@b.example")

    assert 'value="a@b.example"' in response.content.decode()


@pytest.mark.django_db
def test_invalid_email_from_query_is_dropped(mock_site_context):
    response = Client().get(f"{reverse('account_signup')}?email=not-an-email")

    assert "not-an-email" not in response.content.decode()


# Test that signup + email-confirmation flow surfaces Django messages as toasts.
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


@pytest.mark.django_db(transaction=True)
def test_signup_renders_email_confirmation_toast(mock_site_context) -> None:
    """Post-signup landing page should render an info toast in the polite region."""
    client = Client()
    response = client.post(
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

    assert response.status_code == 200
    _assert_toast_body(
        response.content.decode(),
        "toast-region-polite",
        "msg-signup@example.com",
    )


@pytest.mark.django_db(transaction=True)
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


@pytest.fixture
def login_page_for_apply(mock_site_context, course_with_topic):
    """The sign-in page reached directly with a pending apply-page `next`.

    Apply itself now sends an anonymous visitor to signup (see
    test_acquisition_login_required.py), so this fixture reaches the sign-in
    page the way the header's own Login link and a closed-signups site would:
    directly, with `next` already set to the apply URL.
    """
    course = course_with_topic(access_type="application_gated")
    apply_url = reverse(
        "course_applications:apply", kwargs={"course_slug": course.slug}
    )
    client = Client()
    login_page = client.get(f"{reverse('account_login')}?next={apply_url}")
    return client, apply_url, login_page.content.decode()


@pytest.fixture
def signup_page_for_apply(mock_site_context, course_with_topic):
    """The sign-up page reached directly with a pending apply-page `next`."""
    course = course_with_topic(access_type="application_gated")
    apply_url = reverse(
        "course_applications:apply", kwargs={"course_slug": course.slug}
    )
    client = Client()
    signup_page = client.get(f"{reverse('account_signup')}?next={apply_url}")
    return apply_url, signup_page.content.decode()


@pytest.mark.django_db
def test_login_page_offers_two_signup_links(login_page_for_apply):
    _, _, html = login_page_for_apply

    assert len(_hrefs_to(html, "account_signup")) == 2


@pytest.mark.django_db
def test_every_signup_link_on_login_page_carries_next(login_page_for_apply):
    _, apply_url, html = login_page_for_apply

    next_per_link = {
        href: _next_param(href) for href in _hrefs_to(html, "account_signup")
    }

    assert all(v == apply_url for v in next_per_link.values()), next_per_link


@pytest.mark.django_db
def test_every_login_link_on_signup_page_carries_next(signup_page_for_apply):
    apply_url, html = signup_page_for_apply

    next_per_link = {
        href: _next_param(href) for href in _hrefs_to(html, "account_login")
    }

    assert all(v == apply_url for v in next_per_link.values()), next_per_link


@pytest.mark.django_db(transaction=True)
def test_in_form_signup_link_lands_on_apply_page(login_page_for_apply):
    client, apply_url, html = login_page_for_apply
    non_header_html = html.replace(_header_html(html), "")
    in_form_link = _hrefs_to(non_header_html, "account_signup")[0]

    landing = _signup_via(client, in_form_link, "in-form@example.com")

    assert landing == apply_url


@pytest.mark.django_db(transaction=True)
def test_header_signup_link_lands_on_apply_page(login_page_for_apply):
    client, apply_url, html = login_page_for_apply
    header_link = _hrefs_to(_header_html(html), "account_signup")[0]

    landing = _signup_via(client, header_link, "header@example.com")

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
# one account. allauth's `login_failed` limit is what catches both, and these
# tests pin the value and the behaviour.


LOGIN_FAILED_LIMIT = "10/m/ip,5/5m/key"


TOO_MANY_ATTEMPTS = "Too many failed login attempts"


def _post_wrong_password_login(client: Client, email: str):
    return client.post(
        reverse("account_login"),
        {"login": email, "password": "wrong-password"},  # pragma: allowlist secret
    )


# In a concrete project `config` is the project's own package, so this would
# check the project's settings_base instead of FLS's.
@pytest.mark.fls_internal
def test_login_failed_limit_is_stated_rather_than_inherited() -> None:
    """The value is written out, not left to allauth's computed default.

    Reads settings_base directly: the suite runs under settings_dev, which sets
    ACCOUNT_RATE_LIMITS to False and so carries no limits at all.
    """
    from config import settings_base

    limits = settings_base.ACCOUNT_RATE_LIMITS
    assert isinstance(limits, dict)
    assert limits["login_failed"] == LOGIN_FAILED_LIMIT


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


def test_deprecated_login_attempts_settings_are_unset() -> None:
    """Defining either one re-derives login_failed and raises a check warning."""
    assert not hasattr(settings, "ACCOUNT_LOGIN_ATTEMPTS_LIMIT")
    assert not hasattr(settings, "ACCOUNT_LOGIN_ATTEMPTS_TIMEOUT")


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
            assert TOO_MANY_ATTEMPTS not in allowed.content.decode()

        throttled = _post_wrong_password_login(client, "spray10@example.com")

    body = throttled.content.decode()
    assert TOO_MANY_ATTEMPTS in body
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
@pytest.mark.django_db(transaction=True)
def test_signup_throttles_after_per_ip_limit(mock_site_context):
    """The third signup within the per-IP window is throttled by allauth."""
    client = Client()

    with override_settings(ACCOUNT_RATE_LIMITS={"signup": "2/m/ip"}):
        _post_signup(client, "r0@example.com")
        _post_signup(client, "r1@example.com")
        throttled = _post_signup(client, "r2@example.com")

    # allauth returns HTTP 429 for rate-limited signups.
    assert throttled.status_code == 429


# Sign-up analytics event reaches the landing page after allauth's redirect chain.


@pytest.mark.django_db(transaction=True)
class TestSignUpAnalyticsEventEndToEnd:
    def test_signing_up_emits_the_sign_up_event_on_the_landing_page(
        self, mock_site_context: object
    ) -> None:
        """`save_user` runs before allauth touches the session, and mandatory
        email verification defers login, so the event recorded during signup must
        survive allauth's own redirect chain to the page the new user lands
        on. Guards against a later allauth upgrade changing that chain.
        """
        with (
            override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST"),
            patch("freedom_ls.webhooks.events.attempt_delivery"),
        ):
            response = Client().post(
                reverse("account_signup"),
                {
                    "email": "ga-signup-test@example.com",  # pragma: allowlist secret
                    "password1": "TestPass123!xyz",  # pragma: allowlist secret
                    "password2": "TestPass123!xyz",  # pragma: allowlist secret
                    "first_name": "Ga",
                    "last_name": "Test",
                    "accept_terms": "on",
                    "accept_privacy": "on",
                },
                follow=True,
            )

        assert (
            """gtag('event', 'sign_up', {"method": "email"})"""
            in response.content.decode()
        )


# Tests for the account profile page.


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


def test_the_profile_url_reverses_with_and_without_a_path():
    assert reverse("accounts:account_profile") == "/accounts/profile/"
    assert (
        reverse("accounts:account_profile", kwargs={"path_string": "personal-details"})
        == PERSONAL_DETAILS_PATH
    )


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
    assert "Name saved" in saved.content.decode()
    assert 'id="header-avatar"' in saved.content.decode()

    uploaded = client.post(
        f"{PERSONAL_DETAILS_PATH}/__panels/profile-picture/__actions/upload_profile_picture",
        {"profile_picture": SimpleUploadedFile("me.jpg", jpeg_bytes())},
        headers={"HX-Request": "true"},
    )

    user.refresh_from_db()
    assert uploaded.status_code == 200
    assert user.profile_picture
    assert "Profile picture saved" in uploaded.content.decode()
    assert 'id="header-avatar"' in uploaded.content.decode()


@pytest.mark.django_db
def test_the_page_renders_the_account_shell(mock_site_context, site):
    client = Client()
    client.force_login(UserFactory())

    response = client.get(PERSONAL_DETAILS_PATH)
    html = response.content.decode()

    assert re.search(r'<nav id="sidebar-nav"[^>]*aria-label="Account"', html)
    assert re.search(r'<a href="/accounts/profile/"\s+aria-current="page"', html)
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
    assert title.group(1).strip() == (
        f"Personal details — {response.context['site_title']}"
    )
    assert html.count('aria-label="Open navigation panel"') == 1
    assert 'data-storage-key="sidebar-account"' in html
    assert_renders_one_shell(html)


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
def test_no_account_sidebar_link_is_an_htmx_link(mock_site_context):
    client = Client()
    client.force_login(UserFactory())

    html = client.get(PERSONAL_DETAILS_PATH).content.decode()
    nav = html[html.index('<nav id="sidebar-nav"') :]
    nav = nav[: nav.index("</nav>")]

    assert "hx-get" not in nav
    assert "hx-boost" not in nav


@pytest.mark.django_db
def test_personal_details_has_no_empty_content_header_band(mock_site_context):
    """The page header band used to sit under an empty padded shell header.

    The shell's own content header (a centred wrapper with a padded <header>
    and an empty title) rendered above the panel's page header on every width.
    """
    client = Client()
    client.force_login(UserFactory())

    html = client.get(PERSONAL_DETAILS_PATH).content.decode()
    main = html[html.index('id="interface-main"') : html.index("<footer")]

    assert "max-w-7xl" not in main
    assert '<header class="pt-4' not in main
    assert main.count('id="page-title"') == 1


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

    assert response.context["state"] == "already_verified"
    assert reverse("account_login") in response.content.decode()


def test_a_tampered_key_is_invalid(unverified_address: EmailAddress) -> None:
    key = _expired_key(unverified_address)

    response = Client().get(_confirm_url(key + "x"))

    assert response.context["state"] == "invalid"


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
    assert "Wait a little before asking for another" in response.content.decode()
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


def test_resend_rejects_get(db: None, mock_site_context: Site) -> None:
    response = Client().get(reverse("accounts:resend_email_verification_link"))

    assert response.status_code == 405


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


@pytest.mark.django_db
def test_csrf_token_refuses_post(mock_site_context):
    response = Client().post(reverse("accounts:csrf_token"))

    assert response.status_code == 405

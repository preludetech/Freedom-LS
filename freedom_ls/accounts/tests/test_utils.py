"""Tests for `freedom_ls.accounts.utils`."""

from __future__ import annotations

from datetime import timedelta

import pytest
import time_machine
from allauth.account.models import EmailAddress, EmailConfirmationHMAC

from django.contrib.sites.models import Site
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory
from django.utils import timezone
from django.utils.module_loading import import_string

from freedom_ls.accounts.factories import SiteSignupPolicyFactory, UserFactory
from freedom_ls.accounts.models import SiteSignupPolicy
from freedom_ls.accounts.utils import (
    get_client_ip,
    get_client_ip_or_none,
    get_email_address_from_key,
    get_own_user,
    get_signup_policy_for_request,
)
from freedom_ls.base.exceptions import ClientIPUnavailable
from freedom_ls.site_aware_models.models import _CACHED_SITE_ATTR, _thread_locals
from freedom_ls.tests.factories import SiteFactory


def _request_with_meta(**meta: str):
    factory = RequestFactory()
    request = factory.get("/")
    for key, value in meta.items():
        request.META[key] = value
    return request


def test_get_client_ip_uses_remote_addr_when_no_proxy_header_configured(settings):
    settings.TRUSTED_PROXY_IP_HEADER = None
    request = _request_with_meta(REMOTE_ADDR="203.0.113.7")

    assert get_client_ip(request) == "203.0.113.7"


def test_get_client_ip_returns_configured_header_value_verbatim(settings):
    settings.TRUSTED_PROXY_IP_HEADER = "X-Real-IP"
    request = RequestFactory().get(
        "/",
        headers={"x-real-ip": "198.51.100.42"},
        REMOTE_ADDR="10.0.0.1",
    )

    assert get_client_ip(request) == "198.51.100.42"


def test_get_client_ip_returns_configured_header_ipv6_value(settings):
    settings.TRUSTED_PROXY_IP_HEADER = "X-Real-IP"
    request = RequestFactory().get(
        "/",
        headers={"x-real-ip": "2001:db8::1"},
        REMOTE_ADDR="10.0.0.1",
    )

    assert get_client_ip(request) == "2001:db8::1"


def test_get_client_ip_raises_when_header_carries_several_addresses(settings):
    settings.TRUSTED_PROXY_IP_HEADER = "X-Real-IP"
    request = RequestFactory().get(
        "/",
        headers={"x-real-ip": "198.51.100.42, 10.0.0.1"},
        REMOTE_ADDR="10.0.0.1",
    )

    # Never split: the leftmost entry of an appended header is whatever the visitor
    # typed. A comma means the edge appends rather than sets, so the value is
    # distrusted whole rather than picked apart.
    with pytest.raises(ClientIPUnavailable):
        get_client_ip(request)


def test_get_client_ip_raises_when_header_is_not_an_address(settings):
    settings.TRUSTED_PROXY_IP_HEADER = "X-Real-IP"
    request = RequestFactory().get(
        "/",
        headers={"x-real-ip": "not-an-address"},
        REMOTE_ADDR="10.0.0.1",
    )

    with pytest.raises(ClientIPUnavailable):
        get_client_ip(request)


def test_get_client_ip_raises_when_header_value_not_disclosed_in_message(settings):
    settings.TRUSTED_PROXY_IP_HEADER = "X-Real-IP"
    request = RequestFactory().get(
        "/",
        headers={"x-real-ip": "not-an-address"},
        REMOTE_ADDR="10.0.0.1",
    )

    with pytest.raises(ClientIPUnavailable) as excinfo:
        get_client_ip(request)

    assert "not-an-address" not in str(excinfo.value)


def test_get_client_ip_falls_back_to_empty_string_when_nothing_set(settings):
    settings.TRUSTED_PROXY_IP_HEADER = None
    request = RequestFactory().get("/")
    # RequestFactory sets REMOTE_ADDR to "127.0.0.1" by default; remove it
    request.META.pop("REMOTE_ADDR", None)

    assert get_client_ip(request) == ""


def test_get_client_ip_raises_when_proxy_header_missing(settings):
    settings.TRUSTED_PROXY_IP_HEADER = "X-Real-IP"
    request = _request_with_meta(REMOTE_ADDR="10.0.0.5")

    with pytest.raises(ClientIPUnavailable):
        get_client_ip(request)


def test_get_client_ip_or_none_returns_none_when_proxy_header_missing(settings):
    settings.TRUSTED_PROXY_IP_HEADER = "X-Real-IP"
    request = _request_with_meta(REMOTE_ADDR="10.0.0.5")

    assert get_client_ip_or_none(request) is None


def test_get_client_ip_or_none_returns_none_when_proxy_header_malformed(settings):
    settings.TRUSTED_PROXY_IP_HEADER = "X-Real-IP"
    request = RequestFactory().get("/", headers={"x-real-ip": "not-an-address"})

    assert get_client_ip_or_none(request) is None


def test_get_client_ip_or_none_returns_none_for_empty_remote_addr(settings):
    settings.TRUSTED_PROXY_IP_HEADER = None
    request = RequestFactory().get("/")
    request.META["REMOTE_ADDR"] = ""

    assert get_client_ip_or_none(request) is None


@pytest.mark.parametrize(
    ("header", "headers", "remote_addr", "expected"),
    [
        (None, {}, "203.0.113.7", "203.0.113.7"),
        ("X-Real-IP", {"x-real-ip": "198.51.100.42"}, "10.0.0.1", "198.51.100.42"),
    ],
)
def test_get_client_ip_or_none_returns_the_address_otherwise(
    settings, header, headers, remote_addr, expected
):
    settings.TRUSTED_PROXY_IP_HEADER = header
    request = RequestFactory().get("/", headers=headers, REMOTE_ADDR=remote_addr)

    assert get_client_ip_or_none(request) == expected


def test_client_ip_unavailable_is_a_permission_denied():
    assert issubclass(ClientIPUnavailable, PermissionDenied)


def test_axes_lockout_parameters_pairs_address_with_username_and_keeps_username(
    settings,
):
    # Two independent rules. The nested entry needs address and username together,
    # so one person's mistakes cannot lock out a shared NAT. The flat entry locks
    # on username alone, which is the only cap on a spray that rotates addresses
    # against one account at the Django admin login -- allauth's login_failed rate
    # limit does not wrap that view.
    assert settings.AXES_LOCKOUT_PARAMETERS == [
        ["ip_address", "username"],
        "username",
    ]


def test_axes_client_ip_callable_imports_to_get_client_ip(settings):
    assert import_string(settings.AXES_CLIENT_IP_CALLABLE) is get_client_ip


def test_axes_lockout_template_is_configured(settings):
    # Left unset, axes answers a lockout with its own bare plain-text body.
    assert settings.AXES_LOCKOUT_TEMPLATE == "accounts/lockout.html"


@pytest.mark.django_db
def test_get_signup_policy_for_request_returns_none_when_no_policy(mock_site_context):
    request = RequestFactory().get("/")

    assert get_signup_policy_for_request(request) is None


@pytest.mark.django_db
def test_get_signup_policy_for_request_returns_policy_when_one_exists(
    mock_site_context, site
):
    policy = SiteSignupPolicy.objects.create(site=site, allow_signups=False)

    request = RequestFactory().get("/")

    assert get_signup_policy_for_request(request) == policy


def test_get_signup_policy_for_request_handles_none_request():
    assert get_signup_policy_for_request(None) is None


@pytest.mark.django_db
def test_get_signup_policy_for_request_uses_the_request_site_when_another_site_is_ambient(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A leftover ambient site must not hide the policy the request asked for.

    A policy that reads as missing is not cosmetic here: the signup form falls
    back to the global defaults, stops asking for terms acceptance, and records
    no LegalConsent.
    """
    policy_site = SiteFactory(name="PolicySite", domain="policy.example.com")
    ambient_site = SiteFactory(name="AmbientSite", domain="ambient.example.com")
    policy = SiteSignupPolicyFactory(site=policy_site, allow_signups=False)

    ambient_request = RequestFactory().get("/")
    setattr(ambient_request, _CACHED_SITE_ATTR, ambient_site)
    monkeypatch.setattr(_thread_locals, "request", ambient_request, raising=False)

    request = RequestFactory().get("/")
    setattr(request, _CACHED_SITE_ATTR, policy_site)

    assert get_signup_policy_for_request(request) == policy


@pytest.mark.django_db
def test_get_own_user_returns_a_different_object_with_the_same_pk(
    rf, mock_site_context
):
    user = UserFactory()
    request = rf.get("/")
    request.user = user

    own = get_own_user(request)

    assert own is not user
    assert own.pk == user.pk


@pytest.fixture
def unverified_address(db: None, mock_site_context: Site) -> EmailAddress:
    user = UserFactory()
    return EmailAddress.objects.create(
        user=user, email=user.email, primary=True, verified=False
    )


def test_get_email_address_from_key_returns_the_address_for_allauths_key_format(
    unverified_address: EmailAddress,
) -> None:
    key = EmailConfirmationHMAC(unverified_address).key

    found = get_email_address_from_key(RequestFactory().get("/"), key)

    assert found == unverified_address


def test_get_email_address_from_key_rejects_a_tampered_key(
    unverified_address: EmailAddress,
) -> None:
    key = EmailConfirmationHMAC(unverified_address).key

    assert get_email_address_from_key(RequestFactory().get("/"), key + "x") is None


def test_get_email_address_from_key_rejects_a_key_for_a_deleted_address(
    unverified_address: EmailAddress,
) -> None:
    key = EmailConfirmationHMAC(unverified_address).key
    unverified_address.delete()

    assert get_email_address_from_key(RequestFactory().get("/"), key) is None


def test_get_email_address_from_key_rejects_a_key_for_a_user_on_another_site(
    db: None,
    mock_site_context: Site,
) -> None:
    other_site = SiteFactory()
    other_user = UserFactory(site=other_site)
    address = EmailAddress.objects.create(
        user=other_user, email=other_user.email, primary=True, verified=False
    )
    key = EmailConfirmationHMAC(address).key

    assert get_email_address_from_key(RequestFactory().get("/"), key) is None


def test_get_email_address_from_key_still_finds_the_address_after_the_key_expires(
    unverified_address: EmailAddress,
) -> None:
    with time_machine.travel(timezone.now() - timedelta(days=10)):
        key = EmailConfirmationHMAC(unverified_address).key

    assert get_email_address_from_key(RequestFactory().get("/"), key) == (
        unverified_address
    )

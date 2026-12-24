"""Shared helpers for the accounts app."""

from __future__ import annotations

import ipaddress
from typing import cast

from allauth.account import app_settings as allauth_account_settings
from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress

from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.contrib.sites.models import Site
from django.core import signing
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, resolve_url
from django.urls import reverse

from freedom_ls.base.exceptions import ClientIPUnavailable
from freedom_ls.site_aware_models.models import get_cached_site

from .config import config
from .models import SiteSignupPolicy, User


def get_client_ip(request: HttpRequest) -> str:
    """Return the client IP address: the configured header's value, or REMOTE_ADDR.

    When `config.TRUSTED_PROXY_IP_HEADER` names a header (e.g. "X-Real-IP"), that
    header is the only source: its value is returned whole, never split, because
    the leftmost entry of an appended header is whatever the visitor typed. The
    header must be one the edge *sets* rather than appends, so it carries exactly
    one address. A missing header or a value that is not a single valid address
    means the edge is misconfigured or was bypassed, so the request is refused
    rather than credited with a fallback address that every other visitor behind
    the same misconfigured edge would also get. REMOTE_ADDR is used only when no
    header is configured at all, which is what keeps this correct on a deployment
    with no proxy in front.

    The return value goes into GenericIPAddressField columns without a
    full_clean, so an unparseable value would reach Postgres as an inet and
    take the whole request down with it.

    This is the only sanctioned way to derive a client IP for LegalConsent
    records, django-axes lockouts and similar evidence trails.

    django-axes calls this, so it stays strict and a login with no client IP is
    still refused. Callers that only record or log an IP use
    `get_client_ip_or_none` and store null rather than a fallback address.

    Raises:
        ClientIPUnavailable: the configured header is absent or its value is not
            a single valid IP address. The message names the header, never the
            rejected value, since that value is attacker-controlled and would
            otherwise be written into logs.
    """
    header_name: str | None = config.TRUSTED_PROXY_IP_HEADER

    if header_name:
        value = str(request.headers.get(header_name, ""))
        if not _is_ip_address(value):
            raise ClientIPUnavailable(
                f"Client IP header {header_name!r} is missing or malformed."
            )
        return value

    return str(request.META.get("REMOTE_ADDR", "") or "")


def get_client_ip_or_none(request: HttpRequest) -> str | None:
    """The client IP for a record that is still worth keeping without one."""
    try:
        ip = get_client_ip(request)
    except ClientIPUnavailable:
        return None
    return ip or None


def get_lockout_username(
    request: HttpRequest, credentials: dict[str, str] | None
) -> str | None:
    """The email address django-axes counts a sign-in attempt against.

    A failed admin login reports the address as "username", because Django's
    AuthenticationForm names it that. allauth, and axes' own checks, use "email".
    Reading only one of them records the other form's failures against nobody, so
    the lockout never refuses the right password there.

    Lowercased because sign-in ignores the address's case while axes compares
    exactly, so each change of capitals would otherwise get a fresh count.
    """
    if not credentials:
        return None
    email = credentials.get("email") or credentials.get("username")
    return email.lower() if email else None


def _is_ip_address(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


_SIGNUP_POLICY_ATTR = "_fls_signup_policy"


def get_signup_policy_for_request(
    request: HttpRequest | None,
) -> SiteSignupPolicy | None:
    """Return the `SiteSignupPolicy` for the request's current site, or `None`.

    The answer is kept on the request, so the signup middleware and the signup context
    processor share one read."""
    if request is None:
        return None

    if hasattr(request, _SIGNUP_POLICY_ATTR):
        cached: SiteSignupPolicy | None = getattr(request, _SIGNUP_POLICY_ATTR)
        return cached

    site = get_cached_site(request)
    if not isinstance(site, Site):
        return None

    # _base_manager, not the site-aware `objects`: site is already resolved from
    # this request, and the site-aware manager would AND a second site read from
    # the ambient thread-local request. A mismatch there returns None rather than
    # erroring, which drops the signup form back to the global defaults.
    policy: SiteSignupPolicy | None
    try:
        policy = SiteSignupPolicy._base_manager.get(site=site)
    except SiteSignupPolicy.DoesNotExist:
        policy = None
    setattr(request, _SIGNUP_POLICY_ATTR, policy)
    return policy


def get_effective_require_name(policy: SiteSignupPolicy | None) -> bool:
    if policy is not None:
        return policy.require_name
    return bool(config.REQUIRE_NAME)


def get_effective_require_terms_acceptance(policy: SiteSignupPolicy | None) -> bool:
    if policy is not None:
        return policy.require_terms_acceptance
    return bool(config.REQUIRE_TERMS_ACCEPTANCE)


def get_effective_additional_registration_forms(
    policy: SiteSignupPolicy | None,
) -> list[str]:
    if policy is not None:
        return list(policy.additional_registration_forms)
    return list(config.ADDITIONAL_REGISTRATION_FORMS)


def acquisition_auth_url(request: HttpRequest) -> str | None:
    """The auth page an acquisition call to action sends an anonymous visitor to.

    Signup while the site is open for signups. Otherwise None, which
    redirect_to_auth resolves to LOGIN_URL, the same page login_required uses.
    """
    if get_adapter(request).is_open_for_signup(request):
        return reverse("account_signup")
    return None


def redirect_to_auth(
    request: HttpRequest,
    *,
    next_url: str | None = None,
    auth_url: str | None = None,
) -> HttpResponse:
    """Send a visitor to an auth page, optionally returning them to next_url.

    htmx follows a 302 inside its own XHR and swaps the target page's HTML
    into the element that made the request, landing a login form inside a
    button. An htmx request instead gets 204 with an HX-Redirect header, so
    the browser performs a real navigation.

    next_url must be GET-safe, since the browser returns to it with a GET
    once auth completes. It must already be built server-side (e.g. with
    reverse()) — passing through a next taken from user input would open a
    redirect; validate with url_has_allowed_host_and_scheme first if that
    ever changes. auth_url defaults to settings.LOGIN_URL, matching
    login_required.
    """
    if next_url:
        target = redirect_to_login(next_url, auth_url).url
    else:
        target = resolve_url(auth_url or settings.LOGIN_URL)

    if request.headers.get("HX-Request"):
        response = HttpResponse(status=204)
        response["HX-Redirect"] = target
        return response
    return redirect(target)


def redirect_to_acquisition_auth(request: HttpRequest) -> HttpResponse:
    """Send an anonymous visitor to the acquisition auth page and back again.

    What an acquisition call to action does with a visitor: acquisition_auth_url
    with next set to the page they were on, through redirect_to_auth so an
    htmx request gets its HX-Redirect.
    """
    return redirect_to_auth(
        request,
        next_url=request.get_full_path(),
        auth_url=acquisition_auth_url(request),
    )


def get_own_user(request: HttpRequest) -> User:
    """A fresh copy of the signed-in user.

    A ModelForm writes submitted values onto its instance while it validates,
    and request.user is what the header renders, so a form gets its own copy
    and a refused submission never shows there. The base manager, because the
    lookup is by the signed-in user's own pk, which the session already
    vouches for, and `objects` filters to the request's site.
    """
    return User._base_manager.get(pk=cast(int, request.user.pk))


def get_email_address_from_key(request: HttpRequest, key: str) -> EmailAddress | None:
    """The address a verification key names, even once the key has expired.

    allauth's own lookup applies its expiry; holding a genuine link still
    shows the person received mail at that address, so the expired page can
    offer to send a new one. Sites share a signing key, so an address whose
    user belongs to another site counts as no address.
    """
    try:
        pk = signing.loads(key, salt=allauth_account_settings.SALT)
    except signing.BadSignature:
        return None
    site = get_cached_site(request)
    if not isinstance(site, Site):
        return None
    return (
        EmailAddress.objects.select_related("user")
        .filter(pk=pk, user__site_id=site.pk)
        .first()
    )

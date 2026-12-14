from typing import Literal

from django.http import HttpRequest, HttpResponse
from django.middleware import csrf
from django.shortcuts import render
from django.utils.cache import patch_cache_control
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import defaults

from .exceptions import ClientIPUnavailable, RoleWithoutStaffMember

CsrfFailureCategory = Literal["cookie_missing", "origin", "stale_token"]

# REASON_BAD_ORIGIN and REASON_BAD_REFERER are format strings, so a rendered
# reason only shares the text before its placeholder.
_ORIGIN_PREFIXES = tuple(
    reason.split("%s", 1)[0]
    for reason in (csrf.REASON_BAD_ORIGIN, csrf.REASON_BAD_REFERER)
)
_ORIGIN_REASONS = frozenset(
    {
        csrf.REASON_NO_REFERER,
        csrf.REASON_MALFORMED_REFERER,
        csrf.REASON_INSECURE_REFERER,
    }
)


def csrf_failure_category(reason: str) -> CsrfFailureCategory:
    if reason == csrf.REASON_NO_CSRF_COOKIE:
        return "cookie_missing"
    if reason in _ORIGIN_REASONS or reason.startswith(_ORIGIN_PREFIXES):
        return "origin"
    return "stale_token"


def _reload_url(request: HttpRequest) -> str:
    """The page the person is on. Not request.get_full_path(): that is the
    HTMX endpoint, which is often POST-only."""
    current = request.headers.get("HX-Current-URL", "")
    if url_has_allowed_host_and_scheme(
        current, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return current
    return "/"


def csrf_failure(request: HttpRequest, reason: str = "") -> HttpResponse:
    """Explain a refused form post by its cause, never by Django's reason text.

    Can run before context processors have been applied, so the templates
    read only the request and the category. An HTMX request gets a callout
    fragment instead of a full page, which the page's script places in front
    of the requesting form.
    """
    context: dict[str, str] = {"category": csrf_failure_category(reason)}
    template = "403_csrf.html"
    if request.headers.get("HX-Request") == "true":
        template = "partials/csrf_failure_callout.html"
        context["reload_url"] = _reload_url(request)
    response = render(request, template, context, status=403)
    patch_cache_control(response, no_store=True)
    return response


def permission_denied(request: HttpRequest, exception: Exception) -> HttpResponse:
    """403s, with their own page when the site could not read the client IP and
    when a role does nothing because its holder is not a staff member."""
    if isinstance(exception, ClientIPUnavailable):
        return render(request, "403_client_ip.html", status=403)
    if isinstance(exception, RoleWithoutStaffMember):
        return render(
            request,
            "403_role_without_staff_member.html",
            {
                "organisation_name": exception.organisation_name,
                "role_names": exception.role_names,
            },
            status=403,
        )
    return defaults.permission_denied(request, exception)

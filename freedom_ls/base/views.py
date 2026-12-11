from typing import Literal

from django.http import HttpRequest, HttpResponse
from django.middleware import csrf
from django.shortcuts import render
from django.utils.cache import patch_cache_control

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


def csrf_failure(request: HttpRequest, reason: str = "") -> HttpResponse:
    """Explain a refused form post by its cause, never by Django's reason text.

    Can run before context processors have been applied, so the templates
    read only the request and the category.
    """
    response = render(
        request,
        "403_csrf.html",
        {"category": csrf_failure_category(reason)},
        status=403,
    )
    patch_cache_control(response, no_store=True)
    return response

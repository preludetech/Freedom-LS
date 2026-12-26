"""Middleware that redirects authenticated users with incomplete registration
forms to the completion view.

Match strategy for the exempt list is **explicit** — either the request path
starts with one of the prefixes returned by `_exempt_path_prefixes()` (derived
from `STATIC_URL` / `MEDIA_URL`), or the resolved view name (from
`resolve(request.path).view_name`, which includes any `app_name:` namespace)
is in `EXEMPT_URL_NAMES` or was added with `exempt_from_registration_gate`. No
substring or `in` matching.

Completion status is cached in `request.session[CACHE_SESSION_KEY]` and keyed
on a hash of the configured `additional_registration_forms` list — a site
config change automatically invalidates the cache. The completion view also
clears the cache on successful submit. Admin edits to learner data do NOT
invalidate the cache mid-session: the next login will re-evaluate.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import timedelta
from typing import cast

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import Q
from django.http import HttpRequest, HttpResponse
from django.urls import Resolver404, resolve, reverse
from django.utils import timezone

from .config import config
from .models import User

EXEMPT_URL_NAMES: frozenset[str] = frozenset(
    {
        "health:liveness",
        "health:readiness",
        "account_login",
        "account_logout",
        "account_signup",
        "account_email_verification_sent",
        "account_confirm_email",
        "accounts:confirm_email",
        "accounts:resend_email_verification_link",
        "account_email",
        "account_reset_password",
        "account_reset_password_done",
        "account_reset_password_from_key",
        "account_reset_password_from_key_done",
        "accounts:legal_doc",
        "accounts:complete_registration",
        "accounts:csrf_token",
    }
)

#: View names that apps higher than this one have exempted.
CONTRIBUTED_EXEMPT_URL_NAMES: set[str] = set()


def exempt_from_registration_gate(url_name: str) -> None:
    """Let a signed-in user with incomplete registration forms open the view
    named `url_name` (with its namespace). Call it from AppConfig.ready()."""
    CONTRIBUTED_EXEMPT_URL_NAMES.add(url_name)


def _exempt_path_prefixes() -> tuple[str, ...]:
    """Path prefixes that bypass the registration check.

    Derived from `STATIC_URL` / `MEDIA_URL` so the middleware tracks the
    project's actual static/media routes. Settings values may be relative
    (e.g. `static/`); normalise to a leading-slash path prefix that matches
    `request.path`.
    """

    def _normalise(url: str) -> str:
        if not url.startswith("/"):
            url = "/" + url
        if not url.endswith("/"):
            url = url + "/"
        return url

    return (
        _normalise(settings.STATIC_URL),
        _normalise(settings.MEDIA_URL),
    )


class LastActiveMiddleware:
    """Records when a signed-in person last used the site.

    Only session sign-ins reach here as a user: API keys authenticate inside
    the API view, after middleware, and set no request.user. At most one
    write per interval per user; update() runs no save(), so updated_at (the
    API's sync cursor) and post_save receivers stay still.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            now = timezone.now()
            cutoff = now - timedelta(seconds=config.LAST_ACTIVE_WRITE_SECONDS)
            if user.last_active is None or user.last_active < cutoff:
                # The base manager: the request's site may not be set yet.
                User._base_manager.filter(pk=user.pk).filter(
                    Q(last_active__isnull=True) | Q(last_active__lt=cutoff)
                ).update(last_active=now)
                user.last_active = now
        return self.get_response(request)


CACHE_SESSION_KEY = "_registration_completion_state"


def _hash_dotted_paths(dotted_paths: list[str]) -> str:
    serialised = json.dumps(sorted(dotted_paths))
    return hashlib.sha256(serialised.encode("utf-8")).hexdigest()


class RegistrationCompletionMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if not self._should_check(request):
            return self.get_response(request)

        if self._is_exempt(request):
            return self.get_response(request)

        # `_should_check` already verified `user.is_authenticated`, so this is a
        # concrete `User` not `AnonymousUser`.
        user = cast(AbstractBaseUser, request.user)
        if getattr(user, "is_superuser", False):
            return self.get_response(request)

        # Local imports to avoid app-loading order issues.
        from .registration_forms import get_incomplete_forms
        from .utils import (
            get_effective_additional_registration_forms,
            get_signup_policy_for_request,
            redirect_to_auth,
        )

        policy = get_signup_policy_for_request(request)
        dotted_paths = get_effective_additional_registration_forms(policy)
        dotted_paths_hash = _hash_dotted_paths(dotted_paths)

        if self._is_complete_cached(request, dotted_paths_hash):
            return self.get_response(request)

        incomplete = get_incomplete_forms(user, dotted_paths)

        if not incomplete:
            self._mark_complete(request, dotted_paths_hash)
            return self.get_response(request)

        completion_url = reverse("accounts:complete_registration")
        # A full-page GET/HEAD path is safe to replay as `next` once the form
        # is done. A POST is not: carrying it forward would recreate the same
        # 405 this whole redirect exists to avoid. Nor is an htmx GET, whose
        # path is a partial that renders as a bare fragment when the browser
        # navigates to it full-page.
        if request.method in ("GET", "HEAD") and not request.headers.get("HX-Request"):
            return redirect_to_auth(
                request, next_url=request.get_full_path(), auth_url=completion_url
            )
        return redirect_to_auth(request, auth_url=completion_url)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _should_check(self, request: HttpRequest) -> bool:
        user = getattr(request, "user", None)
        return bool(user is not None and user.is_authenticated)

    def _is_exempt(self, request: HttpRequest) -> bool:
        path = request.path or ""
        for prefix in _exempt_path_prefixes():
            if path.startswith(prefix):
                return True
        try:
            match = resolve(path)
        except Resolver404:
            return False
        view_name = match.view_name or ""
        return (
            view_name in EXEMPT_URL_NAMES or view_name in CONTRIBUTED_EXEMPT_URL_NAMES
        )

    def _is_complete_cached(self, request: HttpRequest, expected_hash: str) -> bool:
        session = getattr(request, "session", None)
        if session is None:
            return False
        entry = session.get(CACHE_SESSION_KEY)
        if not isinstance(entry, dict):
            return False
        return entry.get("hash") == expected_hash

    def _mark_complete(self, request: HttpRequest, dotted_paths_hash: str) -> None:
        session = getattr(request, "session", None)
        if session is None:
            return
        session[CACHE_SESSION_KEY] = {"hash": dotted_paths_hash}

"""Applies the presence rule on the server, where a closed tab or disabled script
cannot dodge it."""

from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum
from typing import cast

from django.http import HttpRequest, HttpResponse
from django.urls import Resolver404, resolve
from django.utils import timezone
from django.utils.cache import add_never_cache_headers

from freedom_ls.accounts.models import User
from freedom_ls.learner_interface.presence import (
    CLEARED_SNAPSHOT,
    is_navigation,
    last_interaction_for,
    perform_auto_exit,
    presence_enforced,
)
from freedom_ls.learner_progress.models import AutoExitTrigger, LastInteraction

# The page's own clock and exit calls, and the leave-the-page save, answer for
# themselves: checking them here would race the exit they exist to perform.
UNCHECKED_URL_NAMES = {
    "record_presence_interaction",
    "presence_auto_exit",
    "form_submit_and_exit",
}

# Saves of an answer's file, in the form_engine namespace, that a learner makes
# without navigating.
ANSWER_FILE_SAVES = {"question_file_upload", "question_file_remove"}


class RequestKind(StrEnum):
    NAVIGATION = "navigation"
    HTMX_SAVE = "htmx_save"


class PresenceMiddleware:
    """Exits a learner whose last interaction has lapsed, before the view runs."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        kind = self._kind(request)
        if kind is None:
            return self.get_response(request)
        record = last_interaction_for(cast(User, request.user), with_placement=True)
        if record is not None and record.is_stale(timezone.now()):
            # Before the view: a stale request must write nothing of its own.
            return perform_auto_exit(request, record, AutoExitTrigger.SERVER_CHECK)
        response = self.get_response(request)
        if kind is RequestKind.NAVIGATION and presence_enforced(request):
            # A history navigation must re-request the page so the server
            # re-stamps the rule; a cached copy would leave the clock unenforced.
            add_never_cache_headers(response)
        if (
            kind is RequestKind.NAVIGATION
            and record is not None
            and record.collection_item_id is not None
            and not presence_enforced(request)
            and response.status_code < 400
        ):
            # The learner moved to a page that keeps no clock: it stops here.
            # The base manager, as in last_interaction_for.
            LastInteraction._base_manager.filter(pk=record.pk).update(
                last_interaction_at=timezone.now(), **CLEARED_SNAPSHOT
            )
        return response

    def _kind(self, request: HttpRequest) -> RequestKind | None:
        if not request.user.is_authenticated:
            return None
        try:
            # request.resolver_match is not set this early.
            match = resolve(
                request.path_info, urlconf=getattr(request, "urlconf", None)
            )
        except Resolver404:
            return None
        # Namespaces, not a path prefix, so a project that mounts the apps
        # elsewhere still matches.
        if "learner_interface" in match.namespaces:
            if match.url_name in UNCHECKED_URL_NAMES:
                return None
            if is_navigation(request):
                return RequestKind.NAVIGATION
            if "HX-Request" in request.headers and request.method != "GET":
                return RequestKind.HTMX_SAVE
            return None
        if (
            "form_engine" in match.namespaces
            and match.url_name in ANSWER_FILE_SAVES
            and "HX-Request" in request.headers
            and request.method != "GET"
        ):
            return RequestKind.HTMX_SAVE
        return None

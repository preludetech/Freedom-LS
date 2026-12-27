"""Stand-in pages for tests of what a page's shell renders, with no view behind them."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from django.contrib.sessions.middleware import SessionMiddleware
from django.http import HttpRequest, HttpResponse
from django.template import engines
from django.template.loader import render_to_string
from django.test import RequestFactory

from freedom_ls.base.analytics_events import (
    ANALYTICS_EVENTS_SESSION_KEY,
    AnalyticsEventPayload,
)

_COURSE_LAYOUT_PAGE = (
    "{% extends '_base.html' %}"
    "{% block content %}"
    '<div id="interface-main">{% include "partials/analytics_events.html" %}</div>'
    "{% endblock %}"
)


def request_with_session(
    *,
    events: Sequence[AnalyticsEventPayload] = (),
    headers: Mapping[str, str] | None = None,
) -> HttpRequest:
    """A request for "/" with a session, holding `events` as pending ones."""
    request = RequestFactory().get("/", headers=headers)
    SessionMiddleware(lambda r: HttpResponse()).process_request(request)
    if events:
        request.session[ANALYTICS_EVENTS_SESSION_KEY] = list(events)
    return request


def render_page(request: HttpRequest) -> str:
    """The page shell, on a page that analytics may run on."""
    return render_to_string("_base.html", {"analytics_enabled": True}, request)


def render_course_layout_page(request: HttpRequest) -> str:
    """A page that includes the events partial inside `#interface-main` as well as
    at the end of the shell, as a course player does."""
    return (
        engines["django"]
        .from_string(_COURSE_LAYOUT_PAGE)
        .render({"analytics_enabled": True}, request)
    )

"""The time zone of the person looking at the page.

The browser names its zone in a cookie (`base/js/alpine-components.js`). A view wrapped in
`in_viewer_zone` runs in that zone, so text the server writes and periods it counts agree
with the times the browser rewrites.

It wraps views one by one and is no middleware: a course's sale end and the daily referral
counts read the current zone too, and a visitor's cookie must not move those.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import tzinfo
from functools import cache, wraps
from typing import Concatenate
from zoneinfo import ZoneInfo, available_timezones

from django.http import HttpRequest
from django.http.response import HttpResponseBase
from django.utils import timezone

VIEWER_ZONE_COOKIE = "fls_time_zone"


@cache
def _zone_names() -> frozenset[str]:
    return frozenset(available_timezones())


def viewer_zone(request: HttpRequest) -> tzinfo:
    """The zone the viewer's browser sent, or the current zone without a known one."""
    name = request.COOKIES.get(VIEWER_ZONE_COOKIE, "")
    return ZoneInfo(name) if name in _zone_names() else timezone.get_current_timezone()


def in_viewer_zone[**P, R: HttpResponseBase](
    view: Callable[Concatenate[HttpRequest, P], R],
) -> Callable[Concatenate[HttpRequest, P], R]:
    """Run a view in the viewer's zone. The view renders its response before it returns; a
    streamed body is written after the zone is restored."""

    @wraps(view)
    def wrapper(request: HttpRequest, /, *args: P.args, **kwargs: P.kwargs) -> R:
        with timezone.override(viewer_zone(request)):
            return view(request, *args, **kwargs)

    return wrapper

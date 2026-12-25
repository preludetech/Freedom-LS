"""The viewer's time zone, as the browser's cookie names it."""

from __future__ import annotations

import pytest

from django.http import HttpRequest, HttpResponse
from django.test import RequestFactory
from django.utils import timezone

from freedom_ls.base.viewer_zone import VIEWER_ZONE_COOKIE, in_viewer_zone


@in_viewer_zone
def _zone_view(request: HttpRequest) -> HttpResponse:
    return HttpResponse(timezone.get_current_timezone_name())


def _request(zone: str) -> HttpRequest:
    request = RequestFactory().get("/")
    request.COOKIES[VIEWER_ZONE_COOKIE] = zone
    return request


def test_a_view_runs_in_the_cookie_zone_and_the_zone_is_restored_after() -> None:
    before = timezone.get_current_timezone_name()

    response = _zone_view(_request("Pacific/Auckland"))

    assert response.content == b"Pacific/Auckland"
    assert timezone.get_current_timezone_name() == before


@pytest.mark.parametrize("name", ["", "Mars/Olympus", "../../etc/passwd", "Pacific"])
def test_an_unknown_zone_leaves_the_current_one(name: str) -> None:
    with timezone.override("Africa/Johannesburg"):
        assert _zone_view(_request(name)).content == b"Africa/Johannesburg"

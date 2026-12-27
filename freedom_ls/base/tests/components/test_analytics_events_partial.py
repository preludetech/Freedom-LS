"""Which events the page shell emits, and when it takes them from the session."""

from __future__ import annotations

import pytest

from django.contrib.sites.models import Site
from django.template.loader import render_to_string

from freedom_ls.base.analytics_events import AnalyticsEventPayload
from freedom_ls.base.page_parts import use_page_parts
from freedom_ls.base.tests.analytics_fixtures import (
    STAND_IN_EVENTS_PART,
    emitted_events,
)
from freedom_ls.base.tests.stand_in_renders import render_page, request_with_session

_PENDING_SIGN_UP: AnalyticsEventPayload = {
    "name": "sign_up",
    "params": {"method": "email"},
}

pytestmark = pytest.mark.usefixtures("stand_in_analytics")


@pytest.mark.django_db
def test_a_recorded_event_leaves_the_session_when_no_platform_emits_it(
    current_site: Site,
) -> None:
    request = request_with_session(events=[_PENDING_SIGN_UP])

    with use_page_parts("analytics_events", []):
        html = render_page(request)

    assert emitted_events(html) == []
    assert "google_analytics_events" not in request.session


@pytest.mark.django_db
def test_a_recorded_event_stays_on_a_page_analytics_may_not_run_on(
    current_site: Site,
) -> None:
    request = request_with_session(events=[_PENDING_SIGN_UP])

    html = render_to_string("_base.html", {"analytics_enabled": False}, request)

    assert emitted_events(html) == []
    assert request.session["google_analytics_events"] == [_PENDING_SIGN_UP]


@pytest.mark.django_db
def test_one_recorded_event_reaches_every_platform_from_the_same_pop(
    current_site: Site,
) -> None:
    request = request_with_session(events=[_PENDING_SIGN_UP])
    second_part = ("stand_in_analytics/second_events.html", "freedom_ls.base")

    with use_page_parts("analytics_events", [STAND_IN_EVENTS_PART, second_part]):
        html = render_page(request)

    assert emitted_events(html) == [_PENDING_SIGN_UP]
    assert html.count('data-second-platform-event="sign_up"') == 1

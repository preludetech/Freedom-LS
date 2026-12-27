"""A stand-in analytics platform, for tests that read the events a page emits."""

from __future__ import annotations

import copy
import json
from collections.abc import Iterator
from pathlib import Path

import lxml.html
import pytest
from pytest_django.fixtures import SettingsWrapper

from freedom_ls.base.analytics_events import AnalyticsEventPayload, use_platform_apps
from freedom_ls.base.page_parts import use_page_parts

STAND_IN_EVENTS_PART = ("stand_in_analytics/events.html", "freedom_ls.base")

_TEMPLATE_DIR = Path(__file__).parent / "templates"


@pytest.fixture
def stand_in_analytics(settings: SettingsWrapper) -> Iterator[None]:
    """Make one stand-in part the only platform that pages emit events to.

    Read what a page emitted with `emitted_events`.
    """
    templates = copy.deepcopy(settings.TEMPLATES)
    templates[0]["DIRS"] = [*templates[0].get("DIRS", []), _TEMPLATE_DIR]
    settings.TEMPLATES = templates
    with (
        use_platform_apps(["freedom_ls.base"]),
        use_page_parts("analytics_events", [STAND_IN_EVENTS_PART]),
        use_page_parts("head_analytics", []),
        use_page_parts("head_pixels", []),
    ):
        yield


def emitted_events(html: str) -> list[AnalyticsEventPayload]:
    """The events the stand-in part wrote into `html`, in document order."""
    scripts = lxml.html.fromstring(html).xpath("//script[@data-analytics-event]")
    return [
        {
            "name": script.get("data-analytics-event"),
            "params": json.loads(script.text),
        }
        for script in scripts
    ]

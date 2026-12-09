"""Plain helpers for educator_interface's Playwright tests, imported by hand
the way panel_framework/tests/view_helpers.py is.
"""

from __future__ import annotations

import pytest_django.live_server_helper

from django.urls import reverse

from freedom_ls.tests.playwright_helpers import no_console_errors

__all__ = ["TOUCH_HEIGHT", "interface_url", "no_console_errors"]


def interface_url(
    live_server: pytest_django.live_server_helper.LiveServer,
    organisation_slug: str,
    path_string: str,
) -> str:
    path = reverse(
        "educator_interface:interface",
        kwargs={"organisation_slug": organisation_slug, "path_string": path_string},
    )
    return f"{live_server.url}{path}"


#: How tall a control is to the touch: the taller of its own box and its
#: ::after. Below md a `.btn` keeps its desktop look and gets an invisible
#: 44px ::after hit area, so its box alone reads short.
TOUCH_HEIGHT = """(el) => {
    const after = getComputedStyle(el, "::after");
    const afterHeight = after.content === "none" ? 0 : parseFloat(after.height) || 0;
    return Math.max(el.getBoundingClientRect().height, afterHeight);
}"""

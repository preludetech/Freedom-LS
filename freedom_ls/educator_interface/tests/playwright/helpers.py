"""Plain helpers for educator_interface's Playwright tests, imported by hand
the way panel_framework/tests/view_helpers.py is.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator

import pytest
import pytest_django.live_server_helper
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page, expect
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from django.urls import reverse

from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
    no_console_errors,
)

__all__ = [
    "BUTTON_HEIGHT",
    "HIT_AREA_SPAN",
    "SMALLEST_CONTROL",
    "TOUCH_HEIGHT",
    "assert_no_overflow_at_every_viewport",
    "assert_tab_row_fades_its_edges",
    "interface_url",
    "named_failures",
    "no_console_errors",
    "tab_to",
]

_MAX_TABS = 60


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


@contextlib.contextmanager
def named_failures(name: str) -> Iterator[None]:
    """Puts ``name`` in front of a failure raised inside the block, for checks
    run in a loop whose own message cannot say which pass failed."""
    try:
        yield
    except (AssertionError, PlaywrightError) as error:
        raise AssertionError(f"{name}: {error}") from error


#: How tall a control is to the touch: the taller of its own box and its
#: ::after. Below md a `.btn` keeps its desktop look and gets an invisible
#: 44px ::after hit area, so its box alone reads short.
TOUCH_HEIGHT = """(el) => {
    const after = getComputedStyle(el, "::after");
    const afterHeight = after.content === "none" ? 0 : parseFloat(after.height) || 0;
    return Math.max(el.getBoundingClientRect().height, afterHeight);
}"""


#: Every header, tab, search and open-dialog control under 44px to the touch,
#: described by tag, text and size. An empty list means none is too small.
SMALLEST_CONTROL = """() => {
    const controls = document.querySelectorAll(
        "header a, header button, #main-content .btn, #main-content input[type=search], #main-content nav a, dialog[open] a, dialog[open] button, dialog[open] input:not([type=hidden]), dialog[open] select"
    );
    // A visually hidden checkbox or radio is tapped through its label.
    const hitTarget = (el) => (el.classList.contains("sr-only") && el.closest("label")) || el;
    // A button's hit area is the taller of its box and its ::after.
    const hitHeight = (el, box) => {
        const after = getComputedStyle(el, "::after");
        const afterHeight = after.content === "none" ? 0 : parseFloat(after.height) || 0;
        return Math.max(box.height, afterHeight);
    };
    return [...controls]
        .map((el) => ({ el, box: hitTarget(el).getBoundingClientRect() }))
        .filter(({ box }) => box.width > 0 && box.height > 0)
        // A dialog footer's button is as wide as its label, so a short label is
        // narrower than 44px; its hit area is still 44px tall.
        .filter(({ el, box }) => Math.round(hitHeight(el, box)) < 44
            || (!el.closest("[data-modal-footer]") && Math.round(box.width) < 44))
        .map(({ el, box }) => `${el.tagName} ${el.textContent.trim().slice(0, 20)} ${box.width}x${box.height}`);
}"""

#: How tall a button looks, which is its own box without any hit area.
BUTTON_HEIGHT = """(button) => button.getBoundingClientRect().height"""

#: The extent of a button's invisible hit area (its ::after), as
#: [top, bottom, left, right] in page coordinates.
HIT_AREA_SPAN = """(button) => {
    const box = button.getBoundingClientRect();
    const height = parseFloat(getComputedStyle(button, "::after").height) || 0;
    const centre = box.top + box.height / 2;
    return [centre - height / 2, centre + height / 2, box.left, box.right];
}"""


def tab_to(page: Page, target: Locator) -> None:
    """Presses Tab until ``target`` holds focus, failing if it never does."""
    for _ in range(_MAX_TABS):
        page.keyboard.press("Tab")
        if target.evaluate("element => element === document.activeElement"):
            return
    pytest.fail("Tab never reached the target control")


def assert_no_overflow_at_every_viewport(page: Page, step: str) -> None:
    """Nothing scrolls sideways at any QA viewport. Leaves the page at the widest."""
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        try:
            assert_no_horizontal_overflow(page)
        except PlaywrightTimeoutError:
            pytest.fail(f"{step}: horizontal overflow at {viewport['width']}px")


def assert_tab_row_fades_its_edges(
    page: Page, tabs_at_the_end: tuple[str, ...]
) -> None:
    """On a phone the row fades each edge with tabs past it; on a desktop it fades none.

    The caller has just opened the page at phone width, so the row is unscrolled.
    """
    strip = page.locator("ul.panel-tab-strip")
    expect(strip, "phone: the tab row has no tabs past its end").to_have_attribute(
        "data-overflow-end", ""
    )
    expect(strip, "phone: the unscrolled row fades its start").not_to_have_attribute(
        "data-overflow-start", ""
    )

    strip.evaluate("el => { el.scrollLeft = el.scrollWidth; }")
    expect(strip, "phone: the scrolled row has no start fade").to_have_attribute(
        "data-overflow-start", ""
    )
    for name in tabs_at_the_end:
        expect(
            strip.get_by_role("link", name=name),
            f"phone: the {name} tab is not in view at the end of the row",
        ).to_be_in_viewport()
    assert_no_horizontal_overflow(page)

    page.set_viewport_size(QA_VIEWPORTS[-1])
    expect(strip, "desktop: the tab row is not visible").to_be_visible()
    expect(strip, "desktop: the row fades its start").not_to_have_attribute(
        "data-overflow-start", ""
    )
    expect(strip, "desktop: the row fades its end").not_to_have_attribute(
        "data-overflow-end", ""
    )

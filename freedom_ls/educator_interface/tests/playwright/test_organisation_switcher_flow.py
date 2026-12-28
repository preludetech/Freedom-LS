"""The organisation switcher in a browser: a superuser creating the first
organisation from the landing a site with no organisations shows, more from the
switcher, and its popover with more organisations than fit on screen or in a
box that scrolls.

Where a fixed popover lands, whether its options can be reached and where
focus goes when a dialog closes are layout and browser state the Django test
client never runs.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, ViewportSize, expect
from pytest_django.live_server_helper import LiveServer

from django.urls import reverse

from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_no_horizontal_overflow,
)

from .helpers import interface_url, named_failures

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_DESKTOP = {"width": 1440, "height": 900}
_ORGANISATION_COUNT = 20
_DOCKED_MIN_WIDTH = 1024
_FLOW_WIDTHS: tuple[ViewportSize, ...] = (
    *QA_VIEWPORTS,
    {"width": 1280, "height": 900},
)


def _open_create_dialog(page: Page, viewport: ViewportSize) -> None:
    """Open the switcher and choose "Create organisation". Below the width
    where the sidebar docks, the switcher lives in the navigation sheet."""
    # A trigger only carries aria-expanded once Alpine has bound it, and a
    # click before that does nothing, so wait for the bound state first.
    if viewport["width"] < _DOCKED_MIN_WIDTH:
        sheet_toggle = page.get_by_role("button", name="Open navigation panel")
        expect(sheet_toggle).to_have_attribute("aria-expanded", "false")
        sheet_toggle.click()
    switcher = page.get_by_role("button", name="Switch organisation")
    expect(switcher).to_have_attribute("aria-expanded", "false")
    switcher.click()
    expect(switcher).to_have_attribute("aria-expanded", "true")
    page.get_by_role("menuitem", name="Create organisation").click()
    expect(page.locator("#app-modal").get_by_label("Name")).to_be_visible()
    expect(page.locator("#app-modal-body")).not_to_have_class(
        re.compile(r"htmx-settling")
    )


def _assert_landing_holds_only_boxes(page: Page, live_server: LiveServer) -> None:
    """A site with no organisations lands on a page of boxes with no switcher,
    at every width."""
    page.goto(f"{live_server.url}{reverse('educator_interface:root')}")
    for viewport in _FLOW_WIDTHS:
        page.set_viewport_size(viewport)
        where = f"landing at {viewport['width']}px"
        expect(
            page.get_by_role("heading", name="No organisations yet"),
            f"{where}: no heading",
        ).to_be_visible()
        expect(page.locator("#scope-switcher"), f"{where}: a switcher").to_have_count(0)
        with named_failures(where):
            assert_canvas_holds_only_boxes(page)
            assert_no_horizontal_overflow(page)


def _create_the_first_organisation_from_the_landing(page: Page) -> None:
    """The landing's create button loads the whole page inside the new
    organisation."""
    modal = page.locator("#app-modal")
    page.get_by_role("link", name="Create organisation").click()
    expect(modal.get_by_label("Name"), "first: no dialog").to_be_visible()
    expect(
        page.locator("#app-modal-body"), "first: dialog never settled"
    ).not_to_have_class(re.compile(r"htmx-settling"))
    modal.get_by_label("Name").fill("First Co")
    modal.get_by_role("button", name="Create", exact=True).click()

    expect(page, "first: not inside the new organisation").to_have_url(
        re.compile(r"/organisations/first-co/dashboard")
    )
    expect(
        page.locator("#scope-switcher [title]"), "first: switcher's name"
    ).to_have_text("First Co")
    with named_failures("first organisation's dashboard"):
        assert_no_horizontal_overflow(page)


def _assert_create_from_the_switcher(
    page: Page, viewport: ViewportSize, name: str, slug: str
) -> None:
    """The dialog opens from the last switcher item, Escape closes it and puts
    focus back where the person was, and a save lands in the new organisation
    with the switcher naming it and the navigation sheet closed."""
    where = f"switcher at {viewport['width']}px"
    docked = viewport["width"] >= _DOCKED_MIN_WIDTH
    modal = page.locator("#app-modal")

    with named_failures(f"{where}: opening the dialog"):
        _open_create_dialog(page, viewport)
        assert_no_horizontal_overflow(page)

    page.keyboard.press("Escape")
    expect(modal, f"{where}: Escape left the dialog open").to_be_hidden()
    trigger_name = "Switch organisation" if docked else "Open navigation panel"
    expect(
        page.get_by_role("button", name=trigger_name),
        f"{where}: focus not returned",
    ).to_be_focused()
    expect(
        page.locator("#scope-switcher .dropdown-panel"),
        f"{where}: switcher left open",
    ).to_be_hidden()

    with named_failures(f"{where}: opening the dialog again"):
        _open_create_dialog(page, viewport)
    modal.get_by_label("Name").fill(name)
    modal.get_by_role("button", name="Create", exact=True).click()

    expect(modal, f"{where}: dialog still open after saving").to_be_hidden()
    expect(page, f"{where}: not in the new organisation").to_have_url(
        re.compile(rf"/organisations/{slug}/dashboard")
    )
    expect(
        page.locator("#scope-switcher [title]"), f"{where}: switcher's name"
    ).to_have_text(name)
    if not docked:
        expect(
            page.locator("dialog[aria-label='Navigation']"),
            f"{where}: navigation sheet left open",
        ).not_to_be_visible()
    with named_failures(f"{where}: new organisation's dashboard"):
        assert_no_horizontal_overflow(page)


def _assert_a_long_list_opens_inside_the_viewport(page: Page, url: str) -> None:
    """With more organisations than fit below the trigger, the popover used to
    flip above it with no room there either, so its top sat far off the top of
    the screen and most organisations could not be reached."""
    for index in range(_ORGANISATION_COUNT):
        OrganisationFactory(name=f"Org {index:02d}")
    page.set_viewport_size(_DESKTOP)
    page.goto(url)

    page.get_by_role("button", name="Switch organisation").click()
    menu = page.get_by_role("menu", name="Switch organisation")
    expect(menu, "long list: popover not open").to_be_visible()

    panel_box = page.evaluate(
        "() => { const r = document.querySelector('[role=menu][aria-label=\"Switch organisation\"]')"
        ".closest('.dropdown-panel').getBoundingClientRect();"
        " return {top: r.top, bottom: r.bottom}; }"
    )
    assert panel_box["top"] >= 0, f"long list: popover off the top: {panel_box}"
    assert panel_box["bottom"] <= _DESKTOP["height"], (
        f"long list: popover off the bottom: {panel_box}"
    )

    last = page.get_by_role("menuitemradio", name=f"Org {_ORGANISATION_COUNT - 1:02d}")
    last.scroll_into_view_if_needed()
    expect(last, "long list: last organisation out of reach").to_be_in_viewport()


def _assert_only_a_popover_closes_when_its_box_scrolls(page: Page, url: str) -> None:
    """Docked, the switcher's menu is a fixed popover, which a scroll of the
    sidebar would leave behind its button, so it closes. In the navigation
    sheet the menu scrolls with its button and stays open."""
    for viewport in (_DESKTOP, QA_VIEWPORTS[0]):
        where = f"box scroll at {viewport['width']}px"
        docked = viewport["width"] >= _DOCKED_MIN_WIDTH
        page.set_viewport_size(viewport)
        page.goto(url)
        if not docked:
            sheet_toggle = page.get_by_role("button", name="Open navigation panel")
            expect(sheet_toggle).to_have_attribute("aria-expanded", "false")
            sheet_toggle.click()
        switcher = page.get_by_role("button", name="Switch organisation")
        expect(switcher).to_have_attribute("aria-expanded", "false")
        switcher.click()
        expect(switcher, f"{where}: menu not open").to_have_attribute(
            "aria-expanded", "true"
        )
        # A scroll event is delivered with the next frame, so two frames later
        # its listeners have run.
        moved = switcher.evaluate(
            """button => {
                const box = button.closest('.side-panel-body');
                box.style.maxHeight = '80px';
                box.style.overflowY = 'auto';
                const before = box.scrollTop;
                box.scrollTop = before > 0 ? 0 : 40;
                const moved = box.scrollTop !== before;
                return new Promise(done => requestAnimationFrame(
                    () => requestAnimationFrame(() => done(moved))
                ));
            }"""
        )
        assert moved, f"{where}: the box had nothing to scroll"
        expect(switcher, f"{where}: wrong menu state").to_have_attribute(
            "aria-expanded", "false" if docked else "true"
        )


def test_a_superuser_creates_the_first_organisation_then_more_from_the_switcher(
    live_server: LiveServer,
    superuser_logged_in_page: Page,
) -> None:
    page = superuser_logged_in_page
    Organisation.objects.all().delete()

    _assert_landing_holds_only_boxes(page, live_server)
    _create_the_first_organisation_from_the_landing(page)

    learners_url = interface_url(live_server, "first-co", "learners")
    for index, viewport in enumerate(_FLOW_WIDTHS):
        page.set_viewport_size(viewport)
        # A fresh page: nothing of the organisation just created stays open.
        page.goto(learners_url)
        _assert_create_from_the_switcher(
            page, viewport, f"Created {index}", f"created-{index}"
        )

    _assert_a_long_list_opens_inside_the_viewport(page, learners_url)
    _assert_only_a_popover_closes_when_its_box_scrolls(page, learners_url)

"""The organisation switcher in a browser: its popover with more organisations
than fit on screen, and a superuser creating an organisation from it and from
the landing a site with no organisations shows.

Where a fixed popover lands, whether its options can be reached and where
focus goes when a dialog closes are layout and browser state the Django test
client never runs.
"""

from __future__ import annotations

import re
from typing import cast

import pytest
from playwright.sync_api import Page, ViewportSize, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser
from django.urls import reverse

from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_no_horizontal_overflow,
)

from .helpers import interface_url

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


def test_a_long_organisation_list_opens_inside_the_viewport(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """With more organisations than fit below the trigger, the popover used to
    flip above it with no room there either, so its top sat far off the top of
    the screen and most organisations could not be reached."""
    page = educator_logged_in_page
    page.set_viewport_size(_DESKTOP)
    grantor = LearnerFactory(user__superuser=True).user
    organisations = [
        cast(Organisation, OrganisationFactory(name=f"Org {index:02d}"))
        for index in range(_ORGANISATION_COUNT)
    ]
    for organisation in organisations:
        assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(interface_url(live_server, organisations[0].slug, "learners"))

    page.get_by_role("button", name="Switch organisation").click()
    menu = page.get_by_role("menu", name="Switch organisation")
    expect(menu).to_be_visible()

    panel_box = page.evaluate(
        "() => { const r = document.querySelector('[role=menu][aria-label=\"Switch organisation\"]')"
        ".closest('.dropdown-panel').getBoundingClientRect();"
        " return {top: r.top, bottom: r.bottom}; }"
    )
    assert panel_box["top"] >= 0
    assert panel_box["bottom"] <= _DESKTOP["height"]

    last = page.get_by_role("menuitemradio", name=f"Org {_ORGANISATION_COUNT - 1:02d}")
    last.scroll_into_view_if_needed()
    expect(last).to_be_in_viewport()


def test_a_superuser_creates_an_organisation_from_the_switcher(
    live_server: LiveServer,
    superuser_logged_in_page: Page,
) -> None:
    """The dialog opens from the last switcher item, Escape closes it and puts
    focus back where the person was, and a save lands in the new organisation
    with the switcher naming it and the navigation sheet closed."""
    page = superuser_logged_in_page
    first = cast(Organisation, OrganisationFactory(name="Acme"))
    modal = page.locator("#app-modal")

    for index, viewport in enumerate(_FLOW_WIDTHS):
        name = f"Created {index}"
        page.set_viewport_size(viewport)
        page.goto(interface_url(live_server, first.slug, "learners"))

        _open_create_dialog(page, viewport)
        assert_no_horizontal_overflow(page)

        page.keyboard.press("Escape")
        expect(modal).to_be_hidden()
        if viewport["width"] >= _DOCKED_MIN_WIDTH:
            expect(
                page.get_by_role("button", name="Switch organisation")
            ).to_be_focused()
        else:
            expect(
                page.get_by_role("button", name="Open navigation panel")
            ).to_be_focused()
        expect(page.locator("#scope-switcher .dropdown-panel")).to_be_hidden()

        _open_create_dialog(page, viewport)
        modal.get_by_label("Name").fill(name)
        modal.get_by_role("button", name="Create", exact=True).click()

        expect(modal).to_be_hidden()
        expect(page).to_have_url(
            re.compile(rf"/organisations/created-{index}/dashboard")
        )
        expect(page.locator("#scope-switcher [title]")).to_have_text(name)
        if viewport["width"] < _DOCKED_MIN_WIDTH:
            expect(page.locator("dialog[aria-label='Navigation']")).not_to_be_visible()
        assert_no_horizontal_overflow(page)


@pytest.mark.parametrize(
    "viewport",
    _FLOW_WIDTHS,
    ids=[f"{viewport['width']}px" for viewport in _FLOW_WIDTHS],
)
def test_a_superuser_on_a_site_with_no_organisations_creates_the_first(
    live_server: LiveServer,
    superuser_logged_in_page: Page,
    viewport: ViewportSize,
) -> None:
    """The landing draws only boxes and no switcher, and its create button
    loads the whole page inside the new organisation."""
    page = superuser_logged_in_page
    Organisation.objects.all().delete()
    modal = page.locator("#app-modal")

    page.set_viewport_size(viewport)
    page.goto(f"{live_server.url}{reverse('educator_interface:root')}")
    expect(page.get_by_role("heading", name="No organisations yet")).to_be_visible()
    expect(page.locator("#scope-switcher")).to_have_count(0)
    assert_canvas_holds_only_boxes(page)
    assert_no_horizontal_overflow(page)

    page.get_by_role("link", name="Create organisation").click()
    expect(modal.get_by_label("Name")).to_be_visible()
    expect(page.locator("#app-modal-body")).not_to_have_class(
        re.compile(r"htmx-settling")
    )
    modal.get_by_label("Name").fill("First Co")
    modal.get_by_role("button", name="Create", exact=True).click()

    expect(page).to_have_url(re.compile(r"/organisations/first-co/dashboard"))
    expect(page.locator("#scope-switcher [title]")).to_have_text("First Co")
    assert_no_horizontal_overflow(page)

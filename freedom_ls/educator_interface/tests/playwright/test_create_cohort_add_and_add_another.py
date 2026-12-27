"""The Create cohort dialog, in one flow.

Proves: on a phone no control on the cohorts page or in the dialog is under
44px to the touch, and the dialog footer's buttons keep their desktop look
(under 40px tall) with hit areas that do not overlap; the footer's actions sit
at the right edge at 375px, and still do, level with Cancel, on a page narrow
enough to wrap them; on desktop the footer's buttons are full height, "Add and add another"
keeps the dialog open with an empty field, and "Add" opens the last cohort's
page while the first cohort exists."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import FloatRect, Locator, Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.models import Cohort
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.playwright_helpers import assert_no_horizontal_overflow

from .helpers import BUTTON_HEIGHT, HIT_AREA_SPAN, SMALLEST_CONTROL, interface_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

# The dialog footer's gap-3 and px-6, in pixels.
FOOTER_GAP = 12
FOOTER_PADDING = 24


def _box(locator: Locator, where: str) -> FloatRect:
    box = locator.bounding_box()
    assert box is not None, f"{locator} has no box {where}"
    return box


def _assert_add_at_right_edge(footer: Locator, add: Locator, where: str) -> None:
    footer_box = _box(footer, where)
    add_box = _box(add, where)
    content_right = footer_box["x"] + footer_box["width"] - FOOTER_PADDING
    assert abs(add_box["x"] + add_box["width"] - content_right) <= 1, (
        f"Add button not at the footer's right edge {where}"
    )


def _assert_footer_buttons_are_small_with_tall_hit_areas(footer: Locator) -> None:
    buttons = footer.get_by_role("button")
    count = buttons.count()
    assert count >= 2, f"375px: expected at least two footer buttons, found {count}"
    for index in range(count):
        button = buttons.nth(index)
        assert button.evaluate(BUTTON_HEIGHT) < 40, (
            "375px: dialog footer button not small"
        )
        top, bottom, _, _ = button.evaluate(HIT_AREA_SPAN)
        assert bottom - top >= 44, "375px: dialog footer button hit area under 44px"
    first_span = buttons.nth(0).evaluate(HIT_AREA_SPAN)
    last_span = buttons.nth(count - 1).evaluate(HIT_AREA_SPAN)
    assert first_span[3] <= last_span[2], "375px: dialog footer hit areas overlap"


def _assert_footer_actions_stay_right_when_wrapped(page: Page, footer: Locator) -> None:
    """On a page too narrow for one row the actions wrap among themselves: Add
    stays at the right edge, with Cancel level with it at the bottom left."""
    add = footer.get_by_role("button", name="Add", exact=True)
    add_another = footer.get_by_role("button", name="Add and add another")
    cancel = footer.get_by_role("button", name="Cancel")
    _assert_add_at_right_edge(footer, add, "at 375px")

    # The buttons fit on one row at 375px, so narrow the page to just under
    # the width that row needs: the three buttons, the two gap-3 gaps (12px)
    # between them and the footer's px-6 padding. Measuring the buttons keeps
    # the wrap independent of the fonts the machine has.
    one_row_width = (
        sum(_box(button, "at 375px")["width"] for button in (cancel, add_another, add))
        + 2 * FOOTER_GAP
        + 2 * FOOTER_PADDING
    )
    page.set_viewport_size({"width": int(one_row_width) - 8, "height": 812})
    add_top = _box(add, "when narrowed")["y"]
    assert add_top > _box(add_another, "when narrowed")["y"], (
        "the footer should wrap when it is narrower than its buttons"
    )
    assert abs(add_top - _box(cancel, "when narrowed")["y"]) <= 1, (
        "Cancel not level with Add when wrapped"
    )
    _assert_add_at_right_edge(footer, add, "when wrapped")


def _assert_dialog_suits_a_phone(page: Page) -> None:
    """Opens the dialog from the cohorts page, and leaves it closed."""
    # Below sm the dialog is a bottom sheet that slides up. Reduced motion
    # turns the slide off, so every box is read on a sheet that has stopped.
    page.emulate_media(reduced_motion="reduce")
    assert page.evaluate(SMALLEST_CONTROL) == [], (
        "375px: cohorts page has a small control"
    )
    page.get_by_role("link", name="Create cohort").first.click()
    footer = page.locator("#app-modal [data-modal-footer]:visible")
    expect(footer, "dialog footer not visible at 375px").to_be_visible()
    assert page.evaluate(SMALLEST_CONTROL) == [], (
        "375px: create dialog has a small control"
    )
    _assert_footer_buttons_are_small_with_tall_hit_areas(footer)
    assert_no_horizontal_overflow(page)
    _assert_footer_actions_stay_right_when_wrapped(page, footer)
    footer.get_by_role("button", name="Cancel").click()
    expect(
        page.locator("#app-modal"), "dialog still open after Cancel"
    ).not_to_be_visible()
    page.emulate_media(reduced_motion="no-preference")


def _add_two_cohorts(page: Page) -> None:
    """On desktop, with "Add and add another" and then "Add"."""
    page.get_by_role("link", name="Create cohort").first.click()
    dialog = page.locator("#app-modal")
    cancel = dialog.locator("[data-modal-footer]:visible").get_by_role(
        "button", name="Cancel"
    )
    expect(cancel, "desktop: dialog footer not visible").to_be_visible()
    assert round(cancel.evaluate(BUTTON_HEIGHT)) >= 40, (
        "desktop: dialog footer button shrank above md"
    )

    dialog.get_by_label("Name").fill("First Cohort")
    dialog.get_by_role("button", name="Add and add another").click()

    expect(dialog, "dialog closed after Add and add another").to_be_visible()
    expect(
        dialog.get_by_label("Name"), "Name field not cleared after Add and add another"
    ).to_have_value("")

    dialog.get_by_label("Name").fill("Second Cohort")
    dialog.get_by_role("button", name="Add", exact=True).click()


def test_create_cohort_dialog_flow(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory()
    # An existing cohort gives the list page a row and its controls.
    CohortFactory(organisation=organisation, name="Alpha Cohort")
    assign_object_role(educator_user, organisation, "organisation_admin")

    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(interface_url(live_server, organisation.slug, "cohorts"))
    _assert_dialog_suits_a_phone(page)

    page.set_viewport_size({"width": 1280, "height": 900})
    _add_two_cohorts(page)

    expect(page.locator("#instance-title")).to_have_text("Second Cohort")
    second = Cohort.objects.get(organisation=organisation, name="Second Cohort")
    expect(page).to_have_url(re.compile(rf"/cohorts/{second.pk}$"))
    assert Cohort.objects.filter(
        organisation=organisation, name="First Cohort"
    ).exists(), "first cohort was not created"

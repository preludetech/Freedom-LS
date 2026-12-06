"""The Create cohort dialog, in one flow.

Proves: the footer's actions sit at the right edge at 375px, and still do on
a page narrow enough to wrap the footer; on
desktop "Add and add another" keeps the dialog open with an empty field, and
"Add" opens the last cohort's page while the first cohort exists."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import FloatRect, Locator, Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.learner_management.models import Cohort
from freedom_ls.organisations.factories import OrganisationFactory

from .helpers import interface_url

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


def test_create_cohort_dialog_flow(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory()
    educator_user.is_superuser = True
    educator_user.save()
    cohorts_url = interface_url(live_server, organisation.slug, "cohorts")

    # Once the footer wraps, its actions row must still end at the right edge.
    # The actions wrapper was once only as wide as its content, so its right
    # alignment did nothing on its own row below Cancel.
    #
    # Below sm the dialog is a bottom sheet that slides up. Reduced motion
    # turns the slide off, so every box is read on a sheet that has stopped.
    page.emulate_media(reduced_motion="reduce")
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(cohorts_url)
    page.get_by_role("button", name="Create cohort").first.click()
    footer = page.locator("#app-modal [data-modal-footer]:visible")
    expect(footer, "dialog footer not visible at 375px").to_be_visible()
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
    assert _box(add, "when narrowed")["y"] > _box(cancel, "when narrowed")["y"], (
        "the footer should wrap when it is narrower than its buttons"
    )
    _assert_add_at_right_edge(footer, add, "when wrapped")
    cancel.click()
    expect(
        page.locator("#app-modal"), "dialog still open after Cancel"
    ).not_to_be_visible()

    page.emulate_media(reduced_motion="no-preference")
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(cohorts_url)
    page.get_by_role("button", name="Create cohort").first.click()
    dialog = page.locator("#app-modal")
    dialog.get_by_label("Name").fill("First Cohort")
    dialog.get_by_role("button", name="Add and add another").click()

    expect(dialog, "dialog closed after Add and add another").to_be_visible()
    expect(
        dialog.get_by_label("Name"), "Name field not cleared after Add and add another"
    ).to_have_value("")

    dialog.get_by_label("Name").fill("Second Cohort")
    dialog.get_by_role("button", name="Add", exact=True).click()

    expect(page.locator("#instance-title")).to_have_text("Second Cohort")
    second = Cohort.objects.get(organisation=organisation, name="Second Cohort")
    expect(page).to_have_url(re.compile(rf"/cohorts/{second.pk}$"))
    assert Cohort.objects.filter(
        organisation=organisation, name="First Cohort"
    ).exists(), "first cohort was not created"

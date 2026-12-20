"""The Edit roles dialog in a real browser: its role groups are plain headings,
and each cohort row reads name, role choice, Remove on one line."""

from __future__ import annotations

import pytest
from playwright.sync_api import FloatRect, Locator, Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_management.factories import CohortFactory, LearnerFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.reports.tests.helpers import requires_tailwind_bundle

from .helpers import interface_url

# transaction=True so the live server's own DB connection sees the seed
# this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

DESKTOP = {"width": 1280, "height": 800}
TABLET = {"width": 768, "height": 1024}
ALIGN_TOLERANCE = 1.5


def _box(locator: Locator) -> FloatRect:
    box = locator.bounding_box()
    assert box is not None, f"{locator} has no box"
    return box


def _text_left(locator: Locator) -> float:
    """Left edge of the text inside a control, past its own padding."""
    left: float = locator.evaluate(
        """el => el.getBoundingClientRect().left
            + parseFloat(getComputedStyle(el).paddingLeft)
            + parseFloat(getComputedStyle(el).borderLeftWidth)"""
    )
    return left


@requires_tailwind_bundle
def test_edit_roles_dialog_groups_are_plain_and_cohort_rows_sit_on_one_line(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    """The role groups used to be bordered boxes, the select stretched to the
    dialog's full width so each cohort row stacked on three lines, the select
    could clip its option text, and Remove and Add cohort sat 24px right of
    the content above them."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    cohort = CohortFactory(organisation=organisation, name="Alpha Cohort")
    CohortFactory(organisation=organisation, name="Beta Cohort")
    person = UserFactory(first_name="Pat", last_name="Person", email="pat@x.test")
    assign_role(grantor, person, "organisation_staff_viewer", organisation)
    assign_role(grantor, person, "cohort_viewer", cohort)

    for viewport in (DESKTOP, TABLET):
        where = f"at {viewport['width']}x{viewport['height']}"
        page.set_viewport_size(viewport)
        page.goto(interface_url(live_server, organisation.slug, "staff"))
        page.locator("#main-content").get_by_role(
            "link", name="Edit roles for Pat Person", exact=True
        ).locator("visible=true").first.click()
        modal = page.locator("#app-modal")
        expect(modal.get_by_text("Cohort roles", exact=True)).to_be_visible()

        for fieldset in modal.locator("fieldset").all():
            style = fieldset.evaluate(
                """el => { const s = getComputedStyle(el);
                    return [s.borderTopWidth, s.paddingTop, s.paddingLeft]; }"""
            )
            assert style == ["0px", "0px", "0px"], f"role group is a box {where}"

        row = modal.locator("[data-cohort-row]").first
        name = row.locator("span").first
        select = row.locator("select")
        remove = row.get_by_role("button", name="Remove Alpha Cohort")
        name_box, select_box, remove_box = _box(name), _box(select), _box(remove)
        centres = [b["y"] + b["height"] / 2 for b in (name_box, select_box, remove_box)]
        assert max(centres) - min(centres) <= 4, f"cohort row wraps {where}: {centres}"
        assert name_box["x"] < select_box["x"] < remove_box["x"], f"order {where}"
        assert select_box["width"] < 300, f"select stretched to {select_box} {where}"
        assert select.evaluate("el => el.scrollWidth <= el.clientWidth"), (
            f"select clips its option text {where}"
        )
        option_width = select.evaluate(
            """el => { const c = document.createElement("canvas").getContext("2d");
                c.font = getComputedStyle(el).font;
                return Math.max(...[...el.options].map(o => c.measureText(o.text).width)); }"""
        )
        assert select_box["width"] >= option_width + 40, (
            f"select leaves no room for its arrow {where}"
        )

        add = modal.get_by_role("button", name="Add cohort")
        assert abs(_text_left(remove) - remove_box["x"]) <= ALIGN_TOLERANCE, (
            f"Remove carries left padding {where}"
        )
        assert abs(_text_left(add) - _box(add)["x"]) <= ALIGN_TOLERANCE, (
            f"Add cohort carries left padding {where}"
        )

        last_org = modal.get_by_text("Organisation roles", exact=True)
        org_checkbox = modal.locator("[data-org-role]").last
        heading = modal.get_by_text("Cohort roles", exact=True)
        gap = _box(heading)["y"] - (
            _box(org_checkbox)["y"] + _box(org_checkbox)["height"]
        )
        assert gap >= 16, f"only {gap}px before the Cohort roles heading {where}"
        assert last_org.is_visible()
        page.keyboard.press("Escape")

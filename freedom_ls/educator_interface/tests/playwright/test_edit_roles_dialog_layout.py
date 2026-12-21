"""The Edit roles dialog in a real browser: its role groups are plain headings,
and each cohort row reads name, role choice, Remove on one line."""

from __future__ import annotations

import re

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


PHONE = {"width": 375, "height": 812}


@requires_tailwind_bundle
def test_edit_roles_dialog_cohort_rows_share_one_two_line_layout_on_a_phone(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    """On a phone the cohort rows wrapped by the length of the name: a short
    name kept the select beside it and dropped Remove alone onto a second line,
    a long name sat alone with the select and Remove below. Every row, a row
    added in the browser included, now has the name on the first line and the
    select with Remove beside it on the second."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    names = [
        "Agri Logistics Cohort",
        "Bonded Warehouse Cohort",
        "Dispatch Planning Cohort",
    ]
    names.append("Cross Border Freight Forwarding Operations Cohort")
    person = UserFactory(first_name="Pat", last_name="Person", email="pat@x.test")
    assign_role(grantor, person, "organisation_staff_viewer", organisation)
    for name in names:
        assign_role(
            grantor,
            person,
            "cohort_viewer",
            CohortFactory(organisation=organisation, name=name),
        )
    CohortFactory(organisation=organisation, name="Late Addition Cohort")

    page.set_viewport_size(PHONE)
    page.goto(interface_url(live_server, organisation.slug, "staff"))
    page.locator("#main-content").get_by_role(
        "link", name="Edit roles for Pat Person", exact=True
    ).locator("visible=true").first.click()
    modal = page.locator("#app-modal")
    expect(modal.get_by_text("Cohort roles", exact=True)).to_be_visible()

    modal.get_by_role("button", name="Add cohort").click()
    modal.get_by_role("button", name="Late Addition Cohort").click()
    rows = modal.locator("[data-cohort-row]")
    expect(rows).to_have_count(len(names) + 1)

    arrangements = []
    for index in range(rows.count()):
        row = rows.nth(index)
        name_box = _box(row.locator("span").first)
        select_box = _box(row.locator("select"))
        remove_box = _box(row.get_by_role("button", name=re.compile("^Remove ")))
        select_mid = select_box["y"] + select_box["height"] / 2
        remove_mid = remove_box["y"] + remove_box["height"] / 2
        label = f"row {index} on a phone"
        assert abs(select_mid - remove_mid) <= 4, (
            f"Remove is off the select's line, {label}"
        )
        assert remove_box["x"] > select_box["x"], f"Remove not beside select, {label}"
        assert name_box["y"] + name_box["height"] <= select_box["y"] + 1, (
            f"name is not above the select, {label}"
        )
        arrangements.append(
            (
                round(name_box["x"]),
                round(select_box["x"]),
                round(select_box["y"] - name_box["y"]) > 0,
            )
        )
    assert len(set(arrangements)) == 1, f"rows are laid out differently: {arrangements}"


@requires_tailwind_bundle
def test_edit_roles_dialog_cohort_rows_form_columns_from_a_tablet_up(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    """From 640px up each cohort row was its own wrapping flex row, so a name
    too long for the space beside the select took the whole line and dropped
    the select and Remove to a second line at the left, out of line with the
    other rows. Names, selects and Removes now each share one column down the
    list, a long name wraps inside its column, and each select and Remove sits
    level with its name, a row added in the browser included."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    names = [
        "Agri Cohort",
        "Cross Border Freight Forwarding Operations And Customs Clearance Cohort",
        "Bonded Warehouse Cohort",
        "Supercalifragilisticexpialidocious" * 3,
    ]
    person = UserFactory(first_name="Pat", last_name="Person", email="pat@x.test")
    assign_role(grantor, person, "organisation_staff_viewer", organisation)
    for name in names:
        assign_role(
            grantor,
            person,
            "cohort_viewer",
            CohortFactory(organisation=organisation, name=name),
        )
    CohortFactory(organisation=organisation, name="Late Addition Cohort")

    for viewport in (DESKTOP, TABLET):
        where = f"at {viewport['width']}x{viewport['height']}"
        page.set_viewport_size(viewport)
        page.goto(interface_url(live_server, organisation.slug, "staff"))
        page.locator("#main-content").get_by_role(
            "link", name="Edit roles for Pat Person", exact=True
        ).locator("visible=true").first.click()
        modal = page.locator("#app-modal")
        expect(modal.get_by_text("Cohort roles", exact=True)).to_be_visible()
        modal.get_by_role("button", name="Add cohort").click()
        modal.get_by_role("button", name="Late Addition Cohort").click()
        rows = modal.locator("[data-cohort-row]")
        expect(rows).to_have_count(len(names) + 1)

        geometry: list[dict[str, dict[str, float]]] = rows.evaluate_all(
            """rows => rows.map(row => {
                const rect = el => { const r = el.getBoundingClientRect();
                    return {x: r.x, mid: r.y + r.height / 2}; };
                return {
                    name: rect(row.querySelector("span")),
                    select: rect(row.querySelector("select")),
                    remove: rect([...row.querySelectorAll("button")]
                        .find(b => b.textContent.trim() === "Remove")),
                };
            })"""
        )
        lefts: dict[str, set[int]] = {"name": set(), "select": set(), "remove": set()}
        for index, parts in enumerate(geometry):
            label = f"row {index} {where}"
            for control in ("select", "remove"):
                assert abs(parts[control]["mid"] - parts["name"]["mid"]) <= 4, (
                    f"{control} not level with name, {label}"
                )
            assert parts["name"]["x"] < parts["select"]["x"] < parts["remove"]["x"], (
                f"order, {label}"
            )
            for column, box in parts.items():
                lefts[column].add(round(box["x"]))
        assert all(len(xs) == 1 for xs in lefts.values()), (
            f"columns are ragged {where}: {lefts}"
        )
        assert modal.locator("form, [role=dialog], dialog").first.evaluate(
            "el => el.scrollWidth <= el.clientWidth"
        ), f"a long name widens the dialog {where}"
        page.keyboard.press("Escape")

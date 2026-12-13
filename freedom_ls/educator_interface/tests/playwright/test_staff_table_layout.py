"""The educator Staff table in a real browser: it fits its card when a
staff member's cohort role names more cohorts than the Roles cell shows."""

from __future__ import annotations

import re
from itertools import pairwise

import pytest
from playwright.sync_api import Locator, Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_management.factories import (
    CohortFactory,
    LearnerFactory,
    StaffMemberFactory,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.reports.tests.helpers import requires_tailwind_bundle

from .helpers import interface_url

# transaction=True so the live server's own DB connection sees the seed
# this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

VIEWPORTS = ({"width": 1280, "height": 800}, {"width": 1920, "height": 1080})
MULTI_COHORT_NAMES = (
    "RPL Intake February 2027",
    "RPL Intake June 2026",
    "RPL Intake September 2027",
)
# A whole-organisation role that is not Organisation admin, so its holder is
# an ordinary staff member whose row offers Deactivate staff member.
WHOLE_ORG_ROLE = "organisation_staff_viewer"


def _seed_staff(educator_user: User) -> Organisation:
    """An organisation-admin educator; one staff member holding Cohort admin
    on three long-named cohorts, merged into one role reading "... +1 more",
    below a whole-organisation role; one staff member with only a
    whole-organisation role. Both are active staff, so their rows show
    Deactivate staff member. Names and emails, the educator's own included,
    are short or the 17-character demodev@email.com, so any ellipsis on them
    comes from the table being too wide."""
    organisation: Organisation = OrganisationFactory(name="Org A")
    educator_user.email = "demodev@email.com"
    educator_user.save(update_fields=["email"])
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)

    multi = UserFactory(first_name="Multi", last_name="Cohort", email="multi@x.test")
    StaffMemberFactory(user=multi, organisation=organisation)
    for name in MULTI_COHORT_NAMES:
        cohort = CohortFactory(organisation=organisation, name=name)
        assign_role(grantor, multi, "cohort_admin", cohort)
    assign_role(grantor, multi, WHOLE_ORG_ROLE, organisation)

    whole = UserFactory(first_name="Whole", last_name="Org", email="whole@x.test")
    StaffMemberFactory(user=whole, organisation=organisation)
    assign_role(grantor, whole, WHOLE_ORG_ROLE, organisation)
    return organisation


def _staff_table(page: Page) -> Locator:
    return page.locator("#main-content").get_by_role("table")


def _assert_table_fits(page: Page, where: str) -> None:
    table = _staff_table(page)
    overflow = table.evaluate("el => el.scrollWidth - el.parentElement.clientWidth")
    assert overflow <= 0, f"Staff table is {overflow}px wider than its card {where}"


def _assert_names_whole(page: Page, where: str) -> None:
    table = _staff_table(page)
    texts = table.locator("td:nth-child(1) span.truncate")
    rows = table.locator("tbody tr").count()
    assert texts.count() >= rows, (
        f"Found {texts.count()} name and email texts in {rows} Staff member "
        f"cells {where}"
    )
    clipped = texts.evaluate_all(
        """els => els.filter(s => s.scrollWidth - s.clientWidth > 1)
        .map(s => s.textContent.trim())"""
    )
    assert not clipped, f"Staff member text is cut off {where}: {clipped}"


def _assert_deactivate_inside(page: Page, where: str) -> None:
    table = _staff_table(page)
    card_right = table.evaluate("el => el.parentElement.getBoundingClientRect().right")
    buttons = page.get_by_role("button", name=re.compile(r"^Deactivate ")).filter(
        has_text="Deactivate staff member"
    )
    assert buttons.count() == 2, (
        f"Expected two Deactivate staff member controls {where}"
    )
    for index in range(buttons.count()):
        box = buttons.nth(index).bounding_box()
        assert box is not None, f"Deactivate staff member control hidden {where}"
        right = box["x"] + box["width"]
        assert right <= card_right, (
            f"Deactivate staff member control ends {right - card_right}px "
            f"past the card {where}"
        )


def _assert_count_under_cut_names(page: Page, where: str) -> None:
    """The two cohort names share one line, cut with an ellipsis, and the
    count of the rest shows whole on the line below."""
    scope = page.locator("table ul li span[title]")
    multi = [
        scope.nth(i)
        for i in range(scope.count())
        if all(
            name in (scope.nth(i).get_attribute("title") or "")
            for name in MULTI_COHORT_NAMES
        )
    ]
    assert len(multi) == 1, f"Expected one multi-cohort scope line {where}"
    names = multi[0].get_by_text(", ".join(MULTI_COHORT_NAMES[:2]), exact=True)
    count = multi[0].get_by_text("+1 more", exact=True)
    expect(count).to_be_visible()
    names_box, count_box = names.bounding_box(), count.bounding_box()
    assert names_box is not None, f"The scope's cohort names are hidden {where}"
    assert count_box is not None, f"The scope's count is hidden {where}"
    line_height = names.evaluate("el => parseFloat(getComputedStyle(el).lineHeight)")
    assert names_box["height"] <= line_height + 1, (
        f"The cohort names take {names_box['height']}px, more than one line {where}"
    )
    assert count_box["y"] >= names_box["y"] + names_box["height"] - 1, (
        f"The count does not sit under the cohort names {where}"
    )
    clipped = count.evaluate("el => el.scrollWidth - el.clientWidth")
    assert clipped <= 1, f"The count is cut off by {clipped}px {where}"


def _assert_role_buttons_stacked(page: Page, where: str) -> None:
    """A role's buttons sit one above the other, a role's line in Roles and
    in Role actions share one height, and a line holding two buttons is no
    taller than the buttons, the gap between them and its own padding."""
    rows = page.locator("table tbody tr")
    stacked = 0
    for index in range(rows.count()):
        row = rows.nth(index)
        measure = """els => els.map(el => el.getBoundingClientRect().height)"""
        role_heights = row.locator("td:nth-child(2) ul > li").evaluate_all(measure)
        action_heights = row.locator("td:nth-child(3) ul > li").evaluate_all(measure)
        for role_height, action_height in zip(
            role_heights, action_heights, strict=True
        ):
            assert abs(role_height - action_height) <= 1, (
                f"A role line is {role_height}px tall in Roles but "
                f"{action_height}px in Role actions {where}"
            )
        for item in row.locator("td:nth-child(3) ul > li").all():
            boxes = [
                box
                for button in item.get_by_role("button").all()
                if (box := button.bounding_box()) is not None
            ]
            if len(boxes) < 2:
                continue
            stacked += 1
            for upper, lower in pairwise(boxes):
                assert lower["y"] >= upper["y"] + upper["height"] - 1, (
                    f"A role's buttons sit side by side, not stacked {where}"
                )
            buttons_height = boxes[-1]["y"] + boxes[-1]["height"] - boxes[0]["y"]
            line_height, padding = item.evaluate(
                """el => [el.getBoundingClientRect().height,
                parseFloat(getComputedStyle(el).paddingTop)
                + parseFloat(getComputedStyle(el).paddingBottom)]"""
            )
            assert line_height - padding - buttons_height <= 1, (
                f"A role line is {line_height}px tall but its two buttons "
                f"and its padding need {buttons_height + padding}px {where}"
            )
    assert stacked, f"No role offered two buttons {where}"


def _assert_role_lines_level(page: Page, where: str) -> None:
    """Each role's line in Roles starts at the same height as its line in
    Role actions, so a role's buttons sit beside that role."""
    rows = page.locator("table tbody tr")
    for index in range(rows.count()):
        row = rows.nth(index)
        tops = "els => els.map(el => el.getBoundingClientRect().top)"
        roles = row.locator("td:nth-child(2) ul > li").evaluate_all(tops)
        actions = row.locator("td:nth-child(3) ul > li").evaluate_all(tops)
        assert len(roles) == len(actions), (
            f"Row {index} has {len(roles)} role lines but {len(actions)} "
            f"action lines {where}"
        )
        for role_top, action_top in zip(roles, actions, strict=True):
            assert abs(role_top - action_top) <= 1, (
                f"A role line starts {role_top}px down but its buttons start "
                f"{action_top}px down {where}"
            )


@requires_tailwind_bundle
def test_staff_table_fits_its_card(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    page = educator_logged_in_page
    organisation = _seed_staff(educator_user)
    for viewport in VIEWPORTS:
        where = f"at {viewport['width']}x{viewport['height']}"
        page.set_viewport_size(viewport)
        page.goto(interface_url(live_server, organisation.slug, "staff"))
        # A table, not cards, at both widths.
        expect(_staff_table(page)).to_be_visible()
        _assert_table_fits(page, where)
        _assert_names_whole(page, where)
        _assert_deactivate_inside(page, where)
        _assert_count_under_cut_names(page, where)
        _assert_role_lines_level(page, where)
        _assert_role_buttons_stacked(page, where)


FOUR_COHORT_NAMES = (
    "RPC (MR) Exam Revision November 2026",
    "Commercial Refresher Group 2026",
    "RPC (MR) Intake February 2027",
    "RPC (MR) Exam Preparation January 2027",
)


def _seed_eight_staff(educator_user: User) -> Organisation:
    """An organisation-admin educator and eight staff members: one cohort
    viewer on four long-named cohorts, one holding three cohort roles and a
    whole-organisation role, and six with one whole-organisation role each,
    so every row offers Deactivate staff member. Names and emails are short,
    so any ellipsis on them comes from the table being too wide."""
    organisation: Organisation = OrganisationFactory(name="Org B")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)

    ayesha = UserFactory(first_name="Ayesha", last_name="Patel", email="ayesha@x.test")
    StaffMemberFactory(user=ayesha, organisation=organisation)
    for name in FOUR_COHORT_NAMES:
        cohort = CohortFactory(organisation=organisation, name=name)
        assign_role(grantor, ayesha, "cohort_viewer", cohort)

    bianca = UserFactory(first_name="Bianca", last_name="Smit", email="bianca@x.test")
    StaffMemberFactory(user=bianca, organisation=organisation)
    viewer_cohort = CohortFactory(organisation=organisation, name="Viewer Cohort 2026")
    assign_role(grantor, bianca, "cohort_viewer", viewer_cohort)
    for name in ("Admin Cohort One 2026", "Admin Cohort Two 2027"):
        cohort = CohortFactory(organisation=organisation, name=name)
        assign_role(grantor, bianca, "cohort_admin", cohort)
    assign_role(grantor, bianca, WHOLE_ORG_ROLE, organisation)

    for first_name in ("Chidi", "Dana", "Efe", "Farah", "Gus", "Hana"):
        user = UserFactory(
            first_name=first_name,
            last_name="Okoye",
            email=f"{first_name.lower()}@x.test",
        )
        StaffMemberFactory(user=user, organisation=organisation)
        assign_role(grantor, user, WHOLE_ORG_ROLE, organisation)
    return organisation


def _assert_fits(page: Page, where: str) -> None:
    scroll_region = _staff_table(page).evaluate(
        "el => [el.scrollWidth, el.parentElement.clientWidth]"
    )
    assert scroll_region[0] <= scroll_region[1], (
        f"Staff table is {scroll_region[0] - scroll_region[1]}px wider than "
        f"its scroll region {where}"
    )


def _assert_people_whole(page: Page, rows: int, where: str) -> None:
    texts = _staff_table(page).locator("td:nth-child(1) span.truncate")
    assert texts.count() >= rows, (
        f"Found {texts.count()} name and email texts in {rows} Staff member "
        f"cells {where}"
    )
    clipped = texts.evaluate_all(
        """els => els.filter(s => s.scrollWidth - s.clientWidth > 1)
        .map(s => s.textContent.trim())"""
    )
    assert not clipped, f"Staff member text is cut off {where}: {clipped}"


def _assert_staff_buttons_inside(
    page: Page, add_role_rows: int, deactivate_rows: int, where: str
) -> None:
    """The educator's own row offers Add role but no Deactivate staff member,
    so the two counts differ when it is listed."""
    table = _staff_table(page)
    card_right = table.evaluate("el => el.parentElement.getBoundingClientRect().right")
    for label, expected in (
        ("Add role", add_role_rows),
        ("Deactivate staff member", deactivate_rows),
    ):
        buttons = table.get_by_role("button").filter(has_text=label)
        assert buttons.count() == expected, (
            f"Expected {expected} {label} buttons, found {buttons.count()} {where}"
        )
        for index in range(expected):
            box = buttons.nth(index).bounding_box()
            assert box is not None, f"{label} button {index} hidden {where}"
            right = box["x"] + box["width"]
            assert right <= card_right, (
                f"{label} button {index} ends {right - card_right}px past "
                f"the card {where}"
            )


@requires_tailwind_bundle
def test_staff_table_fits_its_card_with_eight_staff_and_a_four_cohort_viewer(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    page = educator_logged_in_page
    organisation = _seed_eight_staff(educator_user)
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(interface_url(live_server, organisation.slug, "staff"))
    expect(_staff_table(page)).to_be_visible()

    rows = _staff_table(page).locator("tbody tr").count()
    assert rows == 9, f"Expected the educator and eight staff, found {rows} rows"
    where = "unfiltered at 1280x800"
    _assert_fits(page, where)
    _assert_people_whole(page, rows, where)
    _assert_staff_buttons_inside(page, rows, rows - 1, where)

    page.locator("#main-content").get_by_role("searchbox").fill("Ayesha")
    expect(_staff_table(page).locator("tbody tr")).to_have_count(1)
    where = "searched to the four-cohort member at 1280x800"
    _assert_fits(page, where)
    _assert_people_whole(page, 1, where)
    _assert_staff_buttons_inside(page, 1, 1, where)

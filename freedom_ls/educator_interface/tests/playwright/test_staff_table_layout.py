"""The educator Staff table in a real browser: it fits its card, and a long
cohort list opens and closes in place without widening it."""

from __future__ import annotations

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
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_names_whole,
    assert_no_horizontal_overflow,
)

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
    on three long-named cohorts and a whole-organisation role; one staff
    member with only a whole-organisation role. Both are active staff, so their rows show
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


def _assert_buttons_inside(page: Page, label: str, expected: int, where: str) -> None:
    table = _staff_table(page)
    card_right = table.evaluate("el => el.parentElement.getBoundingClientRect().right")
    buttons = table.get_by_role("link").filter(has_text=label)
    assert buttons.count() == expected, (
        f"Expected {expected} {label} buttons, found {buttons.count()} {where}"
    )
    for index in range(expected):
        box = buttons.nth(index).bounding_box()
        assert box is not None, f"{label} button {index} hidden {where}"
        right = box["x"] + box["width"]
        assert right <= card_right, (
            f"{label} button {index} ends {right - card_right}px past the card {where}"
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
        assert_names_whole(_staff_table(page), 1, "Staff member", where)
        _assert_buttons_inside(page, "Deactivate staff member", 2, where)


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
    so every row offers Deactivate staff member. Names and emails, the
    educator's own included, are short, so any ellipsis on them comes from the
    table being too wide. The educator's email is pinned because the factory's
    numbered address grows longer as the run's counter climbs."""
    organisation: Organisation = OrganisationFactory(name="Org B")
    educator_user.email = "demodev@email.com"
    educator_user.save(update_fields=["email"])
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
    _assert_table_fits(page, where)
    assert_names_whole(_staff_table(page), 1, "Staff member", where)
    # The educator's own row offers Edit roles but no Deactivate staff member.
    _assert_buttons_inside(page, "Edit roles", rows, where)
    _assert_buttons_inside(page, "Deactivate staff member", rows - 1, where)

    # The interface font differs per machine. Spaced letters stand in for a wide one.
    wide_font = page.add_style_tag(content="table * { letter-spacing: 0.6px; }")
    where = "unfiltered in a wide font at 1280x800"
    _assert_table_fits(page, where)
    assert_names_whole(_staff_table(page), 1, "Staff member", where)
    wide_font.evaluate("el => el.remove()")

    page.locator("#main-content").get_by_role("searchbox").fill("Ayesha")
    expect(_staff_table(page).locator("tbody tr")).to_have_count(1)
    where = "searched to the four-cohort member at 1280x800"
    _assert_table_fits(page, where)
    assert_names_whole(_staff_table(page), 1, "Staff member", where)
    _assert_buttons_inside(page, "Edit roles", 1, where)
    _assert_buttons_inside(page, "Deactivate staff member", 1, where)


@requires_tailwind_bundle
def test_a_long_cohort_list_opens_and_closes_without_overflow(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    page = educator_logged_in_page
    organisation = _seed_eight_staff(educator_user)
    viewports = (VIEWPORTS[0], QA_VIEWPORTS[0])
    for viewport in viewports:
        where = f"at {viewport['width']}x{viewport['height']}"
        page.set_viewport_size(viewport)
        page.goto(interface_url(live_server, organisation.slug, "staff"))
        opener = (
            page.locator("#main-content")
            .get_by_role("button", name="Show all 4 cohorts for Ayesha Patel")
            .locator("visible=true")
        )
        folded_id = opener.get_attribute("aria-controls")
        # The button's name changes once it is open, so find it by what it controls.
        show_all = page.locator(
            f"#main-content button[aria-controls='{folded_id}']"
        ).locator("visible=true")
        folded = page.locator(f"#{folded_id}")

        expect(folded, f"folded lines shown before opening {where}").to_be_hidden()
        show_all.click()
        expect(folded, f"folded lines hidden after opening {where}").to_be_visible()
        expect(show_all).to_have_attribute("aria-expanded", "true")
        expect(show_all).to_have_text("Show fewer")
        assert_no_horizontal_overflow(page)

        show_all.click()
        expect(folded, f"folded lines shown after closing {where}").to_be_hidden()
        expect(show_all).to_have_attribute("aria-expanded", "false")
        assert_no_horizontal_overflow(page)


def _seed_five_cohort_member(educator_user: User) -> Organisation:
    """An organisation-admin educator and one staff member with a role on five
    cohorts, the first named "Bonded Warehouse Cohort"."""
    organisation: Organisation = OrganisationFactory(name="Org C")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    member = UserFactory(first_name="Five", last_name="Cohorts", email="five@x.test")
    StaffMemberFactory(user=member, organisation=organisation)
    for name in (
        "Bonded Warehouse Cohort",
        "Cohort Two",
        "Cohort Three",
        "Cohort Four",
        "Cohort Five",
    ):
        cohort = CohortFactory(organisation=organisation, name=name)
        assign_role(grantor, member, "cohort_admin", cohort)
    return organisation


@requires_tailwind_bundle
def test_cohort_entries_stack_name_over_role_and_sit_tightly_at_wide_widths(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    """Each entry is two unwrapped lines, the cohort name over the role. List
    padding and margin once set the entries far apart, with the "Show all"
    button indented from them."""
    page = educator_logged_in_page
    organisation = _seed_five_cohort_member(educator_user)
    page.set_viewport_size(VIEWPORTS[1])
    page.goto(interface_url(live_server, organisation.slug, "staff"))
    row = _staff_table(page).locator("tbody tr").filter(has_text="Five Cohorts")
    entries = row.locator("li:visible")
    assert entries.count() == 3
    boxes: list[dict[str, float]] = []
    for index in range(3):
        parts = entries.nth(index).locator("span")
        assert parts.count() == 2
        for part in (parts.first, parts.last):
            one_line = part.evaluate(
                "el => el.offsetHeight <= "
                "parseFloat(getComputedStyle(el).lineHeight) * 1.2"
            )
            assert one_line, f"Entry {index} wraps or is padded"
        box = entries.nth(index).bounding_box()
        assert box is not None
        boxes.append(box)
    for index in range(2):
        gap = boxes[index + 1]["y"] - (boxes[index]["y"] + boxes[index]["height"])
        assert gap <= 6, f"Cohort entries sit {gap}px apart"
    toggle_box = row.get_by_role("button", name="Show all 5 cohorts").bounding_box()
    assert toggle_box is not None
    offset = toggle_box["x"] - boxes[0]["x"]
    assert abs(offset) <= 1, f"Toggle starts {offset}px from the entries' left edge"


@requires_tailwind_bundle
def test_roles_show_as_two_columns_on_desktop_and_two_card_groups_on_a_phone(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    page = educator_logged_in_page
    organisation = _seed_staff(educator_user)
    headings = ("Organisation roles", "Cohort roles")

    page.set_viewport_size(VIEWPORTS[0])
    page.goto(interface_url(live_server, organisation.slug, "staff"))
    for name in headings:
        expect(
            _staff_table(page).get_by_role("columnheader", name=name)
        ).to_be_visible()
    _assert_table_fits(page, "at 1280x800")

    page.set_viewport_size(QA_VIEWPORTS[0])
    expect(_staff_table(page)).to_be_hidden()
    card = (
        page.locator("#main-content li")
        .filter(has=page.get_by_role("group", name="Cohort roles"))
        .filter(has_text="Multi Cohort")
        .locator("visible=true")
    )
    for name in headings:
        expect(card.get_by_role("heading", name=name)).to_be_visible()
        expect(card.get_by_role("group", name=name)).to_be_visible()
    assert_no_horizontal_overflow(page)


@requires_tailwind_bundle
def test_show_all_cohorts_text_starts_level_with_the_cohort_lines(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    """The "Show all" link button kept its side padding, so its text sat 8px in
    from the cohort lines above it, in the table and on the phone card."""
    page = educator_logged_in_page
    organisation = _seed_five_cohort_member(educator_user)
    for viewport in (VIEWPORTS[0], QA_VIEWPORTS[0]):
        where = f"at {viewport['width']}x{viewport['height']}"
        page.set_viewport_size(viewport)
        page.goto(interface_url(live_server, organisation.slug, "staff"))
        cell = page.locator("#main-content [data-name='Five Cohorts']").locator(
            "visible=true"
        )
        toggle = cell.get_by_role("button")
        # The span holds the text, so its edge leaves out the button's padding.
        label = toggle.locator("span[x-text]")
        for state in ("Show all 5 cohorts", "Show fewer"):
            expect(label).to_have_text(state)
            line_box = cell.locator("li").first.bounding_box()
            label_box = label.bounding_box()
            assert line_box is not None
            assert label_box is not None
            offset = label_box["x"] - line_box["x"]
            assert abs(offset) <= 1, (
                f'"{state}" starts {offset}px in from the cohort lines {where}'
            )
            # From the keyboard: a pointer left on the button would scale it.
            toggle.press("Enter")

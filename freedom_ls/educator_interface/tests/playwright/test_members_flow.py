"""The Staff list in a real browser, as an organisation admin: reading it at
every width, adding staff and editing their roles.

The refusals, headers and outcomes are covered by test_actions.py. What only a
browser shows is the layout, the Alpine cohort checklist and role chooser, the
dialog steps replacing one another inside the open modal, and the list behind it
refreshing after each change.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import FloatRect, Locator, Page, Response, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_management.factories import (
    CohortFactory,
    LearnerFactory,
    StaffMemberFactory,
)
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_names_whole,
    assert_no_horizontal_overflow,
)

from .helpers import (
    TOUCH_HEIGHT,
    assert_no_overflow_at_every_viewport,
    interface_url,
    named_failures,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

PHONE = {"width": 375, "height": 812}
TABLET = {"width": 768, "height": 1024}
DESKTOP = {"width": 1280, "height": 800}
WIDE = {"width": 1920, "height": 1080}
ALIGN_TOLERANCE = 1.5

# A whole-organisation role that is not Organisation admin, so its holder is
# an ordinary staff member whose row offers Deactivate staff member.
_WHOLE_ORG_ROLE = "organisation_staff_viewer"

_FOUR_COHORT_NAMES = (
    "RPC (MR) Exam Revision November 2026",
    "Commercial Refresher Group 2026",
    "RPC (MR) Intake February 2027",
    "RPC (MR) Exam Preparation January 2027",
)
_FIVE_COHORT_NAMES = (
    "Bonded Warehouse Cohort",
    "Cohort Two",
    "Cohort Three",
    "Cohort Four",
    "Cohort Five",
)
# Short names, names that wrap and one unbroken word, for the Edit roles rows.
_PAT_COHORT_NAMES = (
    "Agri Cohort",
    "Agri Logistics Cohort",
    "Bonded Warehouse Cohort",
    "Cross Border Freight Forwarding Operations And Customs Clearance Cohort",
    "Cross Border Freight Forwarding Operations Cohort",
    "Dispatch Planning Cohort",
    "Supercalifragilisticexpialidocious" * 3,
)
_UNHELD_LONG_NAME = (
    "Cross Border Freight Forwarding And Customs Clearance Operations Cohort"
)
_MARKUP_NAME = "<img src=x onerror=alert(1)>"


def _organisation_of(educator_user: User) -> tuple[Organisation, User]:
    """An organisation the educator administers, and the user who grants the
    other roles in it."""
    organisation: Organisation = OrganisationFactory(name="Org A")
    grantor: User = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    return organisation, grantor


def _cohort_role(
    grantor: User, user: User, role: str, organisation: Organisation, name: str
) -> Cohort:
    cohort: Cohort = CohortFactory(organisation=organisation, name=name)
    assign_role(grantor, user, role, cohort)
    return cohort


def _staff_member(
    organisation: Organisation, first_name: str, last_name: str, email: str
) -> User:
    user: User = UserFactory(first_name=first_name, last_name=last_name, email=email)
    StaffMemberFactory(user=user, organisation=organisation)
    return user


def _seed_ten_staff(educator_user: User) -> tuple[Organisation, User]:
    """The educator and nine staff members: one cohort viewer on four long-named
    cohorts, one holding three cohort roles and a whole-organisation role, one
    admin of five cohorts, and six with one whole-organisation role each, so
    every row but the educator's offers Deactivate staff member. Names and
    emails, the educator's own included, are short, so any ellipsis on them
    comes from the table being too wide. The educator's email is pinned because
    the factory's numbered address grows longer as the run's counter climbs."""
    educator_user.email = "demodev@email.com"
    educator_user.save(update_fields=["email"])
    organisation, grantor = _organisation_of(educator_user)

    ayesha = _staff_member(organisation, "Ayesha", "Patel", "ayesha@x.test")
    for name in _FOUR_COHORT_NAMES:
        _cohort_role(grantor, ayesha, "cohort_viewer", organisation, name)

    bianca = _staff_member(organisation, "Bianca", "Smit", "bianca@x.test")
    _cohort_role(grantor, bianca, "cohort_viewer", organisation, "Viewer Cohort 2026")
    for name in ("Admin Cohort One 2026", "Admin Cohort Two 2027"):
        _cohort_role(grantor, bianca, "cohort_admin", organisation, name)
    assign_role(grantor, bianca, _WHOLE_ORG_ROLE, organisation)

    five = _staff_member(organisation, "Five", "Cohorts", "five@x.test")
    for name in _FIVE_COHORT_NAMES:
        _cohort_role(grantor, five, "cohort_admin", organisation, name)

    for first_name in ("Chidi", "Dana", "Efe", "Farah", "Gus", "Hana"):
        user = _staff_member(
            organisation, first_name, "Okoye", f"{first_name.lower()}@x.test"
        )
        assign_role(grantor, user, _WHOLE_ORG_ROLE, organisation)
    return organisation, grantor


def _staff_table(page: Page) -> Locator:
    return page.locator("#main-content").get_by_role("table")


def _box(locator: Locator) -> FloatRect:
    box = locator.bounding_box()
    assert box is not None, f"{locator} has no box"
    return box


def _wait_for_dialog_to_settle(page: Page) -> None:
    """The dialog scales up as it opens, which would skew what is measured."""
    page.wait_for_function(
        """() => document.querySelector("#app-modal")
            .getAnimations({subtree: true})
            .every((animation) => animation.playState !== "running")"""
    )


def _close_dialog(page: Page) -> None:
    page.keyboard.press("Escape")
    expect(page.locator("#app-modal"), "Escape left the dialog open").to_be_hidden()


def _open_edit_roles(page: Page, name: str) -> Locator:
    page.locator("#main-content").get_by_role(
        "link", name=f"Edit roles for {name}", exact=True
    ).locator("visible=true").first.click()
    modal = page.locator("#app-modal")
    expect(
        modal.get_by_role("heading", name=f"Edit roles for {name}"),
        f"Edit roles dialog for {name} did not open",
    ).to_be_visible()
    _wait_for_dialog_to_settle(page)
    return modal


def _assert_table_fits(page: Page, where: str) -> None:
    overflow = _staff_table(page).evaluate(
        "el => el.scrollWidth - el.parentElement.clientWidth"
    )
    assert overflow <= 0, f"Staff table is {overflow}px wider than its card {where}"


def _assert_buttons_inside(page: Page, label: str, expected: int, where: str) -> None:
    buttons = _staff_table(page).get_by_role("link").filter(has_text=label)
    expect(buttons, f"{label} buttons {where}").to_have_count(expected)
    past_the_card: list[float] = buttons.evaluate_all(
        """buttons => buttons.map((button) => {
            const card = button.closest("table").parentElement;
            const box = button.getBoundingClientRect();
            return box.width === 0 ? Infinity
                : box.right - card.getBoundingClientRect().right;
        })"""
    )
    assert all(by <= 0 for by in past_the_card), (
        f"{label} buttons end past the card or are hidden {where}: {past_the_card}"
    )


def _assert_table_holds_its_rows(
    page: Page, rows: int, deactivatable: int, where: str
) -> None:
    expect(_staff_table(page).locator("tbody tr"), f"rows {where}").to_have_count(rows)
    _assert_table_fits(page, where)
    assert_names_whole(_staff_table(page), 1, "Staff member", where)
    _assert_buttons_inside(page, "Edit roles", rows, where)
    _assert_buttons_inside(page, "Deactivate staff member", deactivatable, where)


def _check_the_table_fits_its_card(page: Page) -> None:
    for viewport in (DESKTOP, WIDE):
        where = f"at {viewport['width']}x{viewport['height']}"
        page.set_viewport_size(viewport)
        expect(_staff_table(page), f"no table {where}").to_be_visible()
        # The educator's own row offers Edit roles but no Deactivate staff member.
        _assert_table_holds_its_rows(page, 10, 9, f"unfiltered {where}")


def _check_the_table_fits_searched_to_the_four_cohort_member(page: Page) -> None:
    page.set_viewport_size(DESKTOP)
    search = page.locator("#main-content").get_by_role("searchbox")
    search.fill("Ayesha")
    _assert_table_holds_its_rows(page, 1, 1, "searched to the four-cohort member")
    search.fill("")
    expect(
        _staff_table(page).locator("tbody tr"), "emptied search kept its filter"
    ).to_have_count(10)


def _check_roles_show_as_columns_then_card_groups(page: Page) -> None:
    headings = ("Organisation roles", "Cohort roles")
    page.set_viewport_size(DESKTOP)
    for name in headings:
        expect(
            _staff_table(page).get_by_role("columnheader", name=name),
            f"no {name} column on a desktop",
        ).to_be_visible()
    _assert_table_fits(page, "with both role columns at 1280x800")

    page.set_viewport_size(PHONE)
    expect(_staff_table(page), "table shown on a phone").to_be_hidden()
    card = (
        page.locator("#main-content li")
        .filter(has=page.get_by_role("group", name="Cohort roles"))
        .filter(has_text="Bianca Smit")
        .locator("visible=true")
    )
    for name in headings:
        expect(
            card.get_by_role("heading", name=name), f"no {name} heading on the card"
        ).to_be_visible()
        expect(
            card.get_by_role("group", name=name), f"no {name} group on the card"
        ).to_be_visible()
    with named_failures("role card groups at 375"):
        assert_no_horizontal_overflow(page)


def _check_a_long_cohort_list_opens_and_closes(page: Page) -> None:
    for viewport in (DESKTOP, PHONE):
        where = f"at {viewport['width']}x{viewport['height']}"
        page.set_viewport_size(viewport)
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
        expect(show_all, f"not expanded {where}").to_have_attribute(
            "aria-expanded", "true"
        )
        expect(show_all, f"label when open {where}").to_have_text("Show fewer")
        with named_failures(f"open cohort list {where}"):
            assert_no_horizontal_overflow(page)

        show_all.click()
        expect(folded, f"folded lines shown after closing {where}").to_be_hidden()
        expect(show_all, f"still expanded {where}").to_have_attribute(
            "aria-expanded", "false"
        )
        with named_failures(f"closed cohort list {where}"):
            assert_no_horizontal_overflow(page)


def _check_cohort_entries_stack_and_sit_tightly(page: Page) -> None:
    """Each entry is two unwrapped lines, the cohort name over the role. List
    padding and margin once set the entries far apart, with the "Show all"
    button indented from them."""
    page.set_viewport_size(WIDE)
    row = _staff_table(page).locator("tbody tr").filter(has_text="Five Cohorts")
    entries = row.locator("li:visible")
    expect(entries, "cohort entries before Show all").to_have_count(3)
    for index in range(3):
        parts = entries.nth(index).locator("span")
        expect(parts, f"lines of entry {index}").to_have_count(2)
        for part in (parts.first, parts.last):
            one_line = part.evaluate(
                "el => el.offsetHeight <= "
                "parseFloat(getComputedStyle(el).lineHeight) * 1.2"
            )
            assert one_line, f"Cohort entry {index} wraps or is padded"
    expect(
        row.get_by_role("button", name="Show all 5 cohorts"), "no Show all button"
    ).to_be_visible()
    measured: dict[str, list[float]] = row.evaluate(
        """row => {
            const boxes = [...row.querySelectorAll("li")]
                .map((li) => li.getBoundingClientRect())
                .filter((box) => box.height > 0);
            const toggle = [...row.querySelectorAll("button")]
                .filter((button) => button.textContent.includes("Show all"))
                .map((button) => button.getBoundingClientRect())
                .find((box) => box.height > 0);
            return {
                gaps: boxes.slice(1).map((box, i) => box.top - boxes[i].bottom),
                toggleOffset: [toggle.left - boxes[0].left],
            };
        }"""
    )
    assert all(gap <= 6 for gap in measured["gaps"]), (
        f"Cohort entries sit apart: {measured['gaps']}"
    )
    assert abs(measured["toggleOffset"][0]) <= 1, (
        f"Toggle starts {measured['toggleOffset'][0]}px from the entries' left edge"
    )


def _check_show_all_text_starts_level_with_the_cohort_lines(page: Page) -> None:
    """The "Show all" link button kept its side padding, so its text sat 8px in
    from the cohort lines above it, in the table and on the phone card."""
    for viewport in (DESKTOP, PHONE):
        where = f"at {viewport['width']}x{viewport['height']}"
        page.set_viewport_size(viewport)
        # A pointer resting on the button would scale it.
        page.mouse.move(0, 0)
        cell = page.locator("#main-content [data-name='Five Cohorts']").locator(
            "visible=true"
        )
        toggle = cell.get_by_role("button")
        # The span holds the text, so its edge leaves out the button's padding.
        label = toggle.locator("span[x-text]")
        for state in ("Show all 5 cohorts", "Show fewer"):
            expect(label, f"toggle label {where}").to_have_text(state)
            offset = cell.evaluate(
                """cell => cell.querySelector("button span[x-text]")
                    .getBoundingClientRect().left
                    - cell.querySelector("li").getBoundingClientRect().left"""
            )
            assert abs(offset) <= 1, (
                f'"{state}" starts {offset}px in from the cohort lines {where}'
            )
            # From the keyboard, for the same reason.
            toggle.press("Enter")


def _staff_buttons_outside_the_viewport(page: Page) -> list[str]:
    """The labels of the Staff list's visible buttons that are cut off by, or
    sit beyond, either side of the viewport."""
    labels: list[str] = page.evaluate(
        """() => [...document.querySelectorAll('[data-table-region] .btn')]
            .filter((button) => button.offsetParent !== null)
            .filter((button) => {
                const box = button.getBoundingClientRect();
                return box.left < 0 || box.right > window.innerWidth;
            })
            .map((button) => button.textContent.trim())"""
    )
    return labels


def _check_cards_replace_the_table_when_narrow(page: Page) -> None:
    """A table at 1280, cards beside the quick view and at 768, with no button
    cut off by the viewport edge."""
    main = page.locator("#main-content")
    table = _staff_table(page)
    card = main.locator("[data-card-primary-line]").first

    page.set_viewport_size(DESKTOP)
    expect(table, "table hidden at 1280px").to_be_visible()
    expect(card, "cards shown at 1280px without the quick view").to_be_hidden()
    main.get_by_role("row").filter(has_text="Chidi Okoye").locator(
        "[hx-get*='__quick-view']"
    ).click()
    expect(page.get_by_text("Quick view", exact=True)).to_be_visible()
    expect(card, "cards hidden beside the quick view").to_be_visible()
    expect(table, "table shown beside the quick view").to_be_hidden()
    assert _staff_buttons_outside_the_viewport(page) == [], (
        "button cut off beside the quick view at 1280px"
    )
    with named_failures("beside the quick view at 1280"):
        assert_no_horizontal_overflow(page)
    page.locator("#quick-view").get_by_role("button", name="Close").click()
    expect(table, "table hidden after closing the quick view").to_be_visible()

    page.set_viewport_size(TABLET)
    expect(card, "cards hidden at 768px").to_be_visible()
    expect(table, "table shown at 768px").to_be_hidden()
    assert _staff_buttons_outside_the_viewport(page) == [], "button cut off at 768px"
    with named_failures("cards at 768"):
        assert_no_horizontal_overflow(page)


def _check_phone_controls_meet_the_touch_target(page: Page) -> None:
    page.set_viewport_size(PHONE)
    main = page.locator("#main-content")
    member_card = main.locator("li").filter(has_text="Chidi Okoye")
    expect(member_card, "no card for Chidi Okoye at 375px").to_be_visible()
    for control in (
        member_card.get_by_role("link", name="Deactivate Chidi Okoye", exact=True),
        main.get_by_role("button", name="Filter"),
        main.get_by_role("button", name="Sort"),
    ):
        height = control.evaluate(TOUCH_HEIGHT)
        assert round(height) >= 44, f"{control} is {height}px high to the touch"


def _add_nameless_members(organisation: Organisation, grantor: User) -> list[User]:
    """An organisation admin and a cohort viewer known only by long emails."""
    nameless_admin: User = UserFactory(
        email="nameless.lower.educator.with.a.very.long.address@example.com",
        first_name="",
        last_name="",
    )
    assign_role(grantor, nameless_admin, "organisation_admin", organisation)
    nameless_viewer: User = UserFactory(
        email="nameless.cohort.viewer.with.a.very.long.address@example.com",
        first_name="",
        last_name="",
    )
    _cohort_role(
        grantor,
        nameless_viewer,
        "cohort_viewer",
        organisation,
        "A Cohort With A Rather Long Name Indeed",
    )
    return [nameless_admin, nameless_viewer]


def _check_a_long_email_does_not_scroll_a_phone(page: Page, email: str) -> None:
    """A nameless member is shown by their email, which used to run past the
    card edge."""
    page.set_viewport_size({"width": 390, "height": 844})
    expect(
        page.locator("#main-content").get_by_text(email).locator("visible=true").first,
        "long nameless email not visible at 390px",
    ).to_be_visible()
    with named_failures("long nameless email at 390"):
        assert_no_horizontal_overflow(page)


def _check_a_dialog_titled_with_an_email_stays_on_a_phone(
    page: Page, email: str
) -> None:
    """The dialog title wraps and the host clips, so nothing pushes the dialog
    off the left edge or scrolls the page sideways."""
    page.set_viewport_size(PHONE)
    modal = _open_edit_roles(page, email)
    with named_failures("Edit roles for a long email at 375"):
        assert_no_horizontal_overflow(page)
    box = _box(modal)
    assert box["x"] >= 0, "Edit roles dialog off the left edge at 375px"
    assert box["x"] + box["width"] <= 375, (
        "Edit roles dialog past the right edge at 375px"
    )
    assert modal.evaluate("el => el.scrollWidth <= el.clientWidth"), (
        "Edit roles dialog scrolls sideways at 375px"
    )
    _close_dialog(page)


def _check_clear_filters_empties_the_search_box(page: Page) -> None:
    """The search box survives the region swap, so the server's empty value has
    to reach it; otherwise the box contradicts the restored list."""
    page.set_viewport_size(DESKTOP)
    main = page.locator("#main-content")
    search = main.locator("#staff-q")
    search.fill("zzz")
    # The empty state renders once for the table and once for the card list.
    expect(
        main.get_by_text("No staff members match these filters.").first,
        "no empty state for a search matching nobody",
    ).to_be_visible()
    main.get_by_role("link", name="Clear filters", exact=True).first.click()
    expect(
        main.get_by_text("No staff members match these filters."),
        "Clear filters left the empty state",
    ).to_have_count(0)
    expect(search, "search box not emptied by Clear filters").to_have_value("")


def test_an_admin_reads_the_staff_list_at_every_width(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    page = educator_logged_in_page
    organisation, grantor = _seed_ten_staff(educator_user)
    staff_url = interface_url(live_server, organisation.slug, "staff")
    page.set_viewport_size(DESKTOP)
    page.goto(staff_url)

    _check_the_table_fits_its_card(page)
    _check_the_table_fits_searched_to_the_four_cohort_member(page)
    _check_roles_show_as_columns_then_card_groups(page)
    _check_a_long_cohort_list_opens_and_closes(page)
    _check_cohort_entries_stack_and_sit_tightly(page)
    _check_show_all_text_starts_level_with_the_cohort_lines(page)
    _check_cards_replace_the_table_when_narrow(page)
    _check_phone_controls_meet_the_touch_target(page)

    # Added only now: their cut-off emails would fail the whole-name checks.
    nameless_admin, nameless_viewer = _add_nameless_members(organisation, grantor)
    page.reload()

    _check_a_long_email_does_not_scroll_a_phone(page, nameless_admin.email)
    _check_a_dialog_titled_with_an_email_stays_on_a_phone(page, nameless_viewer.email)
    _check_clear_filters_empties_the_search_box(page)


def _open_add_staff(page: Page) -> Locator:
    page.locator("#main-content").get_by_role(
        "link", name="Add staff member", exact=True
    ).first.click()
    return page.locator("#app-modal")


def _check_search_results_line_up_with_the_email_field(page: Page) -> None:
    """The results listbox used to sit indented from the input it drops down
    from."""
    for viewport in (DESKTOP, PHONE):
        width = viewport["width"]
        page.set_viewport_size(viewport)
        modal = _open_add_staff(page)
        modal.get_by_label("Email address").fill("existing")
        expect(
            modal.locator("#staff-search-listbox"),
            f"search results hidden at {width}px",
        ).to_be_visible()
        _wait_for_dialog_to_settle(page)
        left, wider = modal.evaluate(
            """modal => {
                const input = modal.querySelector("#staff-search-input")
                    .getBoundingClientRect();
                const list = modal.querySelector("#staff-search-listbox")
                    .getBoundingClientRect();
                return [list.left - input.left, list.width - input.width];
            }"""
        )
        assert abs(left) <= 1, (
            f"results listbox left edge differs from the input at {width}px"
        )
        assert abs(wider) <= 1, (
            f"results listbox width differs from the input at {width}px"
        )
        # A reload drops the typed address, which closing the dialog would
        # ask about.
        page.reload()


def _check_review_stays_in_view_on_the_phone_role_screen(page: Page) -> None:
    page.set_viewport_size(PHONE)
    modal = _open_add_staff(page)
    modal.get_by_label("Email address").fill("existing@example.com")
    # Clicking Next while the as-you-type search is still pending loses the click
    # on a loaded machine, so wait for the search to swap in its results first.
    expect(modal.locator("#staff-search-results")).not_to_have_attribute(
        "data-state", "prompt"
    )
    modal.get_by_role("button", name="Next", exact=True).click()
    expect(
        modal.get_by_role("button", name="Review changes", exact=True),
        "Review changes button out of view on the role screen at 375px",
    ).to_be_in_viewport(ratio=1)
    page.reload()


def _add_a_cohort_admin_on_two_cohorts(page: Page) -> None:
    main = page.locator("#main-content")
    modal = _open_add_staff(page)
    combobox = modal.get_by_role("combobox", name="Email address")
    combobox.press_sequentially("eri")
    expect(modal.get_by_role("option"), "search results for eri").to_have_count(1)
    expect(modal.get_by_role("option")).to_contain_text("Erin Existing")
    combobox.press("ArrowDown")
    expect(combobox).to_have_attribute("aria-expanded", "true")
    combobox.press("Escape")
    expect(combobox, "Escape left the results open").to_have_attribute(
        "aria-expanded", "false"
    )
    expect(modal, "Escape on the results closed the dialog").to_be_visible()
    combobox.press("ArrowDown")
    combobox.press("Enter")
    expect(modal.get_by_text("Erin Existing"), "Erin not chosen").to_be_visible()

    for cohort_name in ("Alpha Cohort", "Beta Cohort"):
        modal.get_by_role("button", name="Add cohort").click()
        modal.get_by_role("button", name=cohort_name, exact=True).click()
        modal.get_by_label(f"Role on {cohort_name}").select_option("cohort_admin")
    modal.get_by_role("button", name="Review changes", exact=True).click()

    for cohort_name in ("Alpha Cohort", "Beta Cohort"):
        expect(
            modal.get_by_text(f"{cohort_name}, Cohort admin"),
            f"review leaves out {cohort_name}",
        ).to_be_visible()
    modal.get_by_role("button", name="Save changes", exact=True).click()

    expect(modal, "dialog open after adding Erin").to_be_hidden()
    row = main.get_by_role("row").filter(has_text="Erin Existing")
    for cohort_name in ("Alpha Cohort", "Beta Cohort"):
        expect(
            row.get_by_role("listitem").filter(has_text=cohort_name),
            f"Erin's row lacks {cohort_name}",
        ).to_have_text(f"{cohort_name} Cohort admin")


def _add_a_person_with_no_roles(page: Page) -> None:
    modal = _open_add_staff(page)
    combobox = modal.get_by_role("combobox", name="Email address")
    # Alpine copies the typed address into the submitted email field, so wait
    # until it has bound the combobox before typing.
    expect(combobox).to_have_attribute("aria-expanded", "false")
    combobox.fill("second@example.com")
    expect(modal.locator("input[name='email']")).to_have_value("second@example.com")
    # The typed address also fires the debounced as-you-type search, whose
    # swap replaces the hint under the field and moves the Next button. Wait
    # for that swap so the click does not land on the button mid-shift.
    expect(modal.locator("#staff-search-results")).to_have_attribute(
        "data-state", "empty"
    )
    modal.get_by_role("button", name="Next", exact=True).click()
    modal.get_by_role("button", name="Review changes", exact=True).click()
    expect(
        modal.get_by_text("Sam Second will join the staff with no roles."),
        "review does not say Sam joins with no roles",
    ).to_be_visible()
    modal.get_by_role("button", name="Save changes", exact=True).click()
    expect(modal, "dialog open after adding Sam").to_be_hidden()
    row = page.locator("#main-content").get_by_role("row").filter(has_text="Sam Second")
    expect(
        row.get_by_text("No roles yet"), "Sam's row is missing from the list"
    ).to_be_visible()


def test_an_admin_adds_staff_members(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    page = educator_logged_in_page
    organisation, _grantor = _organisation_of(educator_user)
    for name in ["Alpha Cohort", "Beta Cohort"] + [
        f"Cohort {number:02d}" for number in range(28)
    ]:
        CohortFactory(organisation=organisation, name=name)
    LearnerFactory(
        organisation=organisation,
        user__email="existing@example.com",
        user__first_name="Erin",
        user__last_name="Existing",
    )
    UserFactory(email="second@example.com", first_name="Sam", last_name="Second")
    page.goto(interface_url(live_server, organisation.slug, "staff"))

    _check_search_results_line_up_with_the_email_field(page)
    _check_review_stays_in_view_on_the_phone_role_screen(page)

    failed: list[str] = []

    def record_failure(response: Response) -> None:
        if response.status >= 400:
            failed.append(f"{response.status} {response.url}")

    page.set_viewport_size(DESKTOP)
    page.on("response", record_failure)
    _add_a_cohort_admin_on_two_cohorts(page)
    _add_a_person_with_no_roles(page)
    page.remove_listener("response", record_failure)
    assert failed == [], f"requests failed while adding staff: {failed}"

    assert_no_overflow_at_every_viewport(page, "list after adding staff")
    page.set_viewport_size(QA_VIEWPORTS[0])
    expect(
        page.locator("#main-content [data-card-primary-line]").first,
        "no cards on a phone after adding staff",
    ).to_be_visible()


def _check_no_cohort_roles_shows(page: Page) -> None:
    modal = _open_edit_roles(page, "Eddie Roles")
    expect(
        modal.get_by_text("No cohort roles"), "no 'No cohort roles' line"
    ).to_be_visible()


def _check_organisation_admin_shows_what_it_includes(page: Page) -> None:
    modal = page.locator("#app-modal")
    included = modal.get_by_text("Included in Organisation admin")
    reaches = modal.get_by_text("Organisation admin already reaches every cohort.")
    expect(included, "included lines before ticking").to_have_count(0)
    modal.locator("input[value=organisation_admin]").check()
    expect(included.first, "no included line once ticked").to_be_visible()
    expect(reaches, "no reaches-every-cohort line once ticked").to_be_visible()
    modal.locator("input[value=organisation_admin]").uncheck()
    expect(reaches, "reaches line stayed after unticking").to_be_hidden()
    expect(included.first, "included line stayed after unticking").to_be_hidden()


def _add_a_cohort_by_keyboard(page: Page) -> None:
    """Choosing a result removes the pressed button with the search, which used
    to drop the focus to the page body; it moves to the new row's role choice.

    Runs first in the dialog: Enter pressed within a frame of a click elsewhere,
    faster than a person can, leaves the focus behind."""
    modal = page.locator("#app-modal")
    modal.get_by_role("button", name="Add cohort").press("Enter")
    expect(modal.get_by_label("Search cohorts"), "search not focused").to_be_focused()
    page.keyboard.type("beta")
    expect(
        modal.get_by_role("button", name="Alpha Cohort", exact=True),
        "search for beta still lists Alpha",
    ).to_have_count(0)
    page.keyboard.press("Tab")
    expect(
        modal.get_by_role("button", name="Beta Cohort", exact=True),
        "Tab did not reach the Beta result",
    ).to_be_focused()
    page.keyboard.press("Enter")

    role = modal.get_by_label("Role on Beta Cohort")
    expect(role, "added row's role").to_have_value("cohort_viewer")
    expect(role, "focus not on the added row's role").to_be_focused()
    expect(
        modal.get_by_text("No cohort roles"),
        "'No cohort roles' stayed after adding a cohort",
    ).to_be_hidden()


def _check_a_name_holding_markup_shows_as_text(page: Page) -> None:
    modal = page.locator("#app-modal")
    modal.get_by_role("button", name="Add cohort").click()
    result = modal.get_by_role("button", name=_MARKUP_NAME, exact=True)
    expect(result, "markup name not shown as text in the results").to_be_visible()
    result.click()
    role = modal.get_by_label(f"Role on {_MARKUP_NAME}")
    expect(role, "markup name not shown as text in the row").to_be_visible()
    assert modal.locator("img").count() == 0, "a cohort name became an element"
    role.select_option(label="No role")

    modal.get_by_role("button", name="Add cohort").click()
    modal.get_by_role("button", name="Alpha Cohort", exact=True).click()
    expect(modal.get_by_label("Role on Alpha Cohort"), "Alpha's role").to_have_value(
        "cohort_viewer"
    )


def _check_review_goes_back_and_saves_on_enter(page: Page) -> None:
    """Each step that replaces another puts the focus on its title, Back
    returns to the role screen as it was left, and Enter in the reason field
    saves."""
    modal = page.locator("#app-modal")
    moderator = modal.locator("[data-org-role][value='mark_moderator']")
    moderator.uncheck()
    modal.get_by_role("button", name="Review changes").click()
    expect(
        modal.get_by_role("heading", name="Review changes for Eddie Roles"),
        "review title not focused",
    ).to_be_focused()

    modal.get_by_role("button", name="Back").click()
    expect(
        modal.get_by_role("heading", name="Edit roles for Eddie Roles"),
        "role screen title not focused after Back",
    ).to_be_focused()
    expect(moderator, "Back lost the unticked role").not_to_be_checked()

    modal.get_by_role("button", name="Review changes").click()
    modal.get_by_role("textbox", name="Reason").fill("Moved teams")
    modal.get_by_role("textbox", name="Reason").press("Enter")

    expect(modal, "Enter in the reason did not save").to_be_hidden()
    row = (
        page.locator("#main-content").get_by_role("row").filter(has_text="Eddie Roles")
    )
    expect(row, "Eddie's row is missing").to_be_visible()
    expect(row.get_by_text("Mark moderator"), "role not removed").to_have_count(0)


def _check_add_cohort_leaves_out_a_listed_cohort(page: Page) -> None:
    modal = _open_edit_roles(page, "Eddie Roles")
    modal.get_by_role("button", name="Add cohort").click()
    expect(
        modal.get_by_role("button", name="Late Addition Cohort", exact=True),
        "an unheld cohort is not offered",
    ).to_be_visible()
    expect(
        modal.get_by_role("button", name="Alpha Cohort", exact=True),
        "a listed cohort is offered",
    ).to_have_count(0)
    _close_dialog(page)


def _change_remove_and_tick_roles(page: Page) -> None:
    row = (
        page.locator("#main-content").get_by_role("row").filter(has_text="Eddie Roles")
    )
    expect(row.get_by_text("Beta Cohort"), "Beta not saved").to_be_visible()
    modal = _open_edit_roles(page, "Eddie Roles")
    modal.get_by_label("Role on Alpha Cohort").select_option("cohort_admin")
    modal.get_by_label("Role on Beta Cohort").select_option(label="No role")
    modal.get_by_label("Mark moderator").check()
    modal.get_by_role("button", name="Review changes").click()

    expect(modal.get_by_text("Alpha Cohort, Cohort admin")).to_be_visible()
    expect(modal.get_by_text("Beta Cohort, Cohort viewer")).to_be_visible()
    modal.get_by_role("button", name="Save changes").click()

    expect(modal, "dialog open after saving").to_be_hidden()
    expect(row.get_by_text("Mark moderator"), "role not added").to_be_visible()
    expect(
        row.get_by_role("listitem").filter(has_text="Alpha Cohort"),
        "Alpha's role not changed",
    ).to_have_text("Alpha Cohort Cohort admin")
    expect(row.get_by_text("Beta Cohort"), "Beta not removed").to_have_count(0)


def _check_the_cohort_limited_dialog_has_no_extra_gap(page: Page) -> None:
    """The gap that parts Cohort roles from Organisation roles also showed when
    Cohort roles was the only group in the dialog."""
    _open_edit_roles(page, "Eddie Roles")
    group = page.locator("#app-modal fieldset")
    expect(group, "groups in the cohort's dialog").to_have_count(1)
    assert group.evaluate("el => getComputedStyle(el).marginTop") == "0px", (
        "the only group carries the gap above it"
    )
    _close_dialog(page)


def _text_left(locator: Locator) -> float:
    """Left edge of the text inside a control, past its own padding."""
    left: float = locator.evaluate(
        """el => el.getBoundingClientRect().left
            + parseFloat(getComputedStyle(el).paddingLeft)
            + parseFloat(getComputedStyle(el).borderLeftWidth)"""
    )
    return left


def _check_role_groups_are_plain_and_rows_sit_on_one_line(page: Page) -> None:
    """The role groups used to be bordered boxes, the select stretched to the
    dialog's full width so each cohort row stacked on three lines, the select
    could clip its option text, and Add cohort sat 24px right of the content
    above it."""
    for viewport in (DESKTOP, TABLET):
        where = f"at {viewport['width']}x{viewport['height']}"
        page.set_viewport_size(viewport)
        modal = _open_edit_roles(page, "Pat Person")
        expect(modal.get_by_text("Cohort roles", exact=True)).to_be_visible()

        for fieldset in modal.locator("fieldset").all():
            style = fieldset.evaluate(
                """el => { const s = getComputedStyle(el);
                    return [s.borderTopWidth, s.paddingTop, s.paddingLeft]; }"""
            )
            assert style == ["0px", "0px", "0px"], f"role group is a box {where}"

        row = modal.locator("[data-cohort-row]").first
        select = row.locator("select")
        name_box, select_box = _box(row.locator("span").first), _box(select)
        centres = [b["y"] + b["height"] / 2 for b in (name_box, select_box)]
        assert max(centres) - min(centres) <= 4, f"cohort row wraps {where}: {centres}"
        assert name_box["x"] < select_box["x"], f"order {where}"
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
        assert abs(_text_left(add) - _box(add)["x"]) <= ALIGN_TOLERANCE, (
            f"Add cohort carries left padding {where}"
        )

        gap = modal.evaluate(
            """modal => {
                const heading = [...modal.querySelectorAll("legend")]
                    .find((el) => el.textContent.trim() === "Cohort roles");
                const last = [...modal.querySelectorAll("[data-org-role]")].at(-1);
                return heading.getBoundingClientRect().top
                    - last.getBoundingClientRect().bottom;
            }"""
        )
        assert gap >= 16, f"only {gap}px before the Cohort roles heading {where}"
        expect(
            modal.get_by_text("Organisation roles", exact=True),
            f"no Organisation roles heading {where}",
        ).to_be_visible()
        _close_dialog(page)


def _add_the_late_cohort(modal: Locator) -> Locator:
    """Adds a cohort in the browser and returns every cohort row."""
    modal.get_by_role("button", name="Add cohort").click()
    modal.get_by_role("button", name="Late Addition Cohort").click()
    rows = modal.locator("[data-cohort-row]")
    expect(rows, "cohort rows with the added one").to_have_count(
        len(_PAT_COHORT_NAMES) + 1
    )
    return rows


def _check_cohort_rows_form_columns_from_a_tablet_up(page: Page) -> None:
    """From 640px up each cohort row was its own wrapping flex row, so a name
    too long for the space beside the select took the whole line and dropped
    the select and Remove to a second line at the left, out of line with the
    other rows. Names and selects now each share one column down the list, a
    long name wraps inside its column, and each select sits level with its
    name, a row added in the browser included."""
    for viewport in (DESKTOP, TABLET):
        where = f"at {viewport['width']}x{viewport['height']}"
        page.set_viewport_size(viewport)
        modal = _open_edit_roles(page, "Pat Person")
        rows = _add_the_late_cohort(modal)

        geometry: list[dict[str, dict[str, float]]] = rows.evaluate_all(
            """rows => rows.map(row => {
                const rect = el => { const r = el.getBoundingClientRect();
                    return {x: r.x, mid: r.y + r.height / 2}; };
                return {
                    name: rect(row.querySelector("span")),
                    select: rect(row.querySelector("select")),
                };
            })"""
        )
        lefts: dict[str, set[int]] = {"name": set(), "select": set()}
        for index, parts in enumerate(geometry):
            label = f"row {index} {where}"
            assert abs(parts["select"]["mid"] - parts["name"]["mid"]) <= 4, (
                f"select not level with name, {label}"
            )
            assert parts["name"]["x"] < parts["select"]["x"], f"order, {label}"
            for column, box in parts.items():
                lefts[column].add(round(box["x"]))
        assert all(len(xs) == 1 for xs in lefts.values()), (
            f"columns are ragged {where}: {lefts}"
        )
        assert modal.locator("form, [role=dialog], dialog").first.evaluate(
            "el => el.scrollWidth <= el.clientWidth"
        ), f"a long name widens the dialog {where}"
        # A reload drops the added row, which closing the dialog would ask about.
        page.reload()


def _check_cohort_rows_share_one_two_line_layout_on_a_phone(page: Page) -> None:
    """On a phone the cohort rows wrapped by the length of the name: a short
    name kept the select beside it and dropped Remove alone onto a second line,
    a long name sat alone with the select and Remove below. Every row, a row
    added in the browser included, now has the name on the first line and the
    select across the full width below it."""
    page.set_viewport_size(PHONE)
    modal = _open_edit_roles(page, "Pat Person")
    rows = _add_the_late_cohort(modal)

    geometry: list[list[float]] = rows.evaluate_all(
        """rows => rows.map(row => {
            const name = row.querySelector("span").getBoundingClientRect();
            const select = row.querySelector("select").getBoundingClientRect();
            return [name.x, select.x, select.width, select.y - name.bottom];
        })"""
    )
    for index, (*_, below_by) in enumerate(geometry):
        assert below_by >= -1, f"name is not above the select, row {index} on a phone"
    arrangements = {tuple(round(value) for value in row[:3]) for row in geometry}
    assert len(arrangements) == 1, f"rows are laid out differently: {arrangements}"
    assert modal.evaluate("el => el.scrollHeight <= el.clientHeight + 1"), (
        "the dialog itself can scroll, which moves its header out of view"
    )
    page.reload()


def _check_add_cohort_results_line_up_with_the_search_field(page: Page) -> None:
    """The names in the Add cohort list sat 24px right of Add cohort, and a
    name that wrapped was centred."""
    page.set_viewport_size(PHONE)
    modal = _open_edit_roles(page, "Pat Person")
    modal.get_by_role("button", name="Add cohort").click()
    result = modal.get_by_role("button", name=_UNHELD_LONG_NAME)
    expect(result, "the long name is not offered").to_be_visible()
    field_left, line_lefts = result.evaluate(
        """el => {
            const range = document.createRange();
            range.selectNodeContents(el.querySelector("span"));
            const field = el.closest("fieldset").querySelector("input[type=search]");
            return [field.getBoundingClientRect().left,
                    [...range.getClientRects()].map(r => r.left)]; }"""
    )
    assert len(line_lefts) > 1, "the name has to wrap for this check to mean anything"
    assert all(abs(x - field_left) <= ALIGN_TOLERANCE for x in line_lefts), (
        f"result lines start at {line_lefts}, the search field at {field_left}"
    )


def test_an_admin_edits_a_persons_roles(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    page = educator_logged_in_page
    organisation, grantor = _organisation_of(educator_user)
    alpha = CohortFactory(organisation=organisation, name="Alpha Cohort")
    for name in ("Beta Cohort", _MARKUP_NAME, "Late Addition Cohort"):
        CohortFactory(organisation=organisation, name=name)
    CohortFactory(organisation=organisation, name=_UNHELD_LONG_NAME)
    eddie = UserFactory(
        email="edit.roles@example.com", first_name="Eddie", last_name="Roles"
    )
    assign_role(grantor, eddie, "mark_moderator", organisation)
    pat = UserFactory(first_name="Pat", last_name="Person", email="pat@x.test")
    assign_role(grantor, pat, "organisation_staff_viewer", organisation)
    for name in _PAT_COHORT_NAMES:
        _cohort_role(grantor, pat, "cohort_viewer", organisation, name)
    staff_url = interface_url(live_server, organisation.slug, "staff")
    page.goto(staff_url)

    _check_no_cohort_roles_shows(page)
    _add_a_cohort_by_keyboard(page)
    _check_organisation_admin_shows_what_it_includes(page)
    _check_a_name_holding_markup_shows_as_text(page)
    _check_review_goes_back_and_saves_on_enter(page)
    _check_add_cohort_leaves_out_a_listed_cohort(page)
    _change_remove_and_tick_roles(page)

    page.set_viewport_size(DESKTOP)
    page.goto(
        interface_url(
            live_server, organisation.slug, f"cohorts/{alpha.pk}/__tabs/settings"
        )
    )
    _check_the_cohort_limited_dialog_has_no_extra_gap(page)

    page.goto(staff_url)
    _check_role_groups_are_plain_and_rows_sit_on_one_line(page)
    _check_cohort_rows_form_columns_from_a_tablet_up(page)
    _check_cohort_rows_share_one_two_line_layout_on_a_phone(page)
    _check_add_cohort_results_line_up_with_the_search_field(page)

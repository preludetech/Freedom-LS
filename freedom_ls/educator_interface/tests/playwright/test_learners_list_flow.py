"""E2E Playwright flows for the educator's Learners list, and the other tables
with a Learner column.

The server tests cover what each action does and which columns each table has.
These flows cover what only a browser shows: the dialog that stays open between
additions, a selection that carries between the table and the cards, the bulk
dialog with and without scripting and with a run in the background, and the
tables at every width.
"""

from __future__ import annotations

import re

import pytest
from panel_framework.config import config
from playwright.sync_api import (
    Browser,
    Locator,
    Page,
    Response,
    Route,
    ViewportSize,
    expect,
)
from pytest_django.fixtures import SettingsWrapper
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.panels.learner.data_tables import LearnerDataTable
from freedom_ls.educator_interface.tests.helpers import register_with_spent_quiz
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort, CohortMembership, Learner
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_names_whole,
    assert_no_horizontal_overflow,
)

from .helpers import (
    assert_no_overflow_at_every_viewport,
    interface_url,
    named_failures,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

PHONE: ViewportSize = {"width": 375, "height": 812}
TABLET: ViewportSize = {"width": 768, "height": 1024}
LAPTOP: ViewportSize = {"width": 1280, "height": 800}
DESKTOP: ViewportSize = {"width": 1920, "height": 1080}
# The widths at which the table shows with room to spare, beside the QA ones.
TABLE_VIEWPORTS: tuple[ViewportSize, ...] = ({"width": 1024, "height": 800}, LAPTOP)
LEARNER_NAMES = (
    ("Thabo", "Mokoena"),
    ("Naledi", "Khumalo"),
    ("Riaan", "Botha"),
    ("Priya", "Naidoo"),
    ("Sipho", "Ndlovu"),
    ("Aisha", "Patel"),
)
# "2026.06.01" is as wide a word as a real cohort name holds, so the Cohorts
# column cannot shrink below it.
COHORT_NAMES = ("RPL Intake Feb 2027", "Cohort 2026.06.01")
COURSE_TITLES = (
    "Introduction to Workplace Safety and Compliance Practice",
    "Advanced Logistics Operations and Supply Chain Management",
)


def _organisation_administered_by(educator_user: AbstractBaseUser) -> Organisation:
    organisation: Organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    return organisation


def test_add_learners_reports_each_address_and_refreshes_the_list(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    UserFactory(email="existing@example.com")
    inactive_learner = LearnerFactory(organisation=organisation, is_active=False)
    failed: list[str] = []

    def record_failure(response: Response) -> None:
        if response.status >= 400:
            failed.append(f"{response.status} {response.url}")

    page.goto(interface_url(live_server, organisation.slug, "learners"))
    page.on("response", record_failure)
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")

    main.get_by_role("link", name="Add learner", exact=True).first.click()
    modal.get_by_label("Email address").fill("existing@example.com")
    modal.get_by_role("button", name="Add and add another", exact=True).click()
    status = modal.locator("[data-status-message]")
    expect(status).to_contain_text("Joined the organisation")
    expect(modal.get_by_label("Email address")).to_have_value("")

    modal.get_by_label("Email address").fill(inactive_learner.user.email)
    modal.get_by_role("button", name="Add and add another", exact=True).click()
    expect(status).to_contain_text("Reactivated")

    modal.get_by_label("Email address").fill("brand.new@example.com")
    modal.get_by_label("First name").fill("Bea")
    modal.get_by_label("Last name").fill("Newman")
    modal.get_by_role("button", name="Add", exact=True).click()

    result = modal.get_by_test_id("add-learner-result")
    expect(result.get_by_text("Account created and setup email sent")).to_be_visible()
    expect(modal.get_by_role("link", name="Add another", exact=True)).to_be_visible()

    modal.get_by_text("Close", exact=True).click()

    expect(modal).to_be_hidden()
    expect(main.get_by_text("Bea Newman").first).to_be_visible()
    expect(main.get_by_text("Pending").first).to_be_visible()
    assert failed == []

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)


def _wait_two_frames(page: Page) -> None:
    """Lets a resize or a scroll the page has just had reach layout and its
    event listeners."""
    page.evaluate(
        "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
    )


def _resize(page: Page, viewport: ViewportSize) -> None:
    page.set_viewport_size(viewport)
    _wait_two_frames(page)


def _check_ticked_rows_stay_ticked_in_the_cards(page: Page, url: str) -> None:
    """Two learners ticked on a wide screen are two ticked cards on a phone,
    and the selection bar still counts them."""
    page.set_viewport_size(LAPTOP)
    page.goto(url)
    boxes = page.locator("#learners-table tbody input[name='keys']")
    boxes.nth(0).check()
    boxes.nth(1).check()
    expect(page.locator("#learners-table").get_by_role("status")).to_have_text(
        "2 selected"
    )

    page.set_viewport_size(PHONE)
    cards = page.locator("#learners-table ul input[data-key]")
    expect(cards.nth(0)).to_be_checked()
    expect(cards.nth(1)).to_be_checked()
    expect(cards.nth(2)).not_to_be_checked()
    expect(page.locator("[data-total-count]").get_by_text("2 selected")).to_be_visible()


def _check_selection_bar_covers_nothing_on_a_phone(page: Page) -> None:
    """The bar once sat fixed over the last cards, so their checkboxes and the
    Next link could not be tapped once a row was ticked. The page is already at
    phone width with a row ticked."""
    topmost = """el => {
        const box = el.getBoundingClientRect();
        const hit = document.elementFromPoint(
            box.x + box.width / 2, box.y + box.height / 2);
        return hit === el;
    }"""
    checkboxes = page.locator("ul input[data-key]")
    checkboxes.last.scroll_into_view_if_needed()
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    assert checkboxes.last.evaluate(topmost), (
        "selection bar covers the last card checkbox"
    )
    next_link = page.get_by_role("link", name="Next", exact=True)
    assert next_link.evaluate(topmost), "selection bar covers the Next link"


def _check_more_actions_menu_stays_open_until_a_scroll(page: Page, url: str) -> None:
    """One click opens the menu and keeps it open, including when the page
    scrolled just before the click registered: that scroll's event arrives
    after the menu has opened, and any scroll closes a dropdown. A later
    scroll that moves the page does close it."""
    page.set_viewport_size({"width": 1440, "height": 900})
    # Loaded again to drop the ticked rows and the scroll position.
    page.goto(url)
    main = page.locator("#main-content")
    main.locator("#learners-table input[name='keys']").first.check()
    trigger = main.get_by_role("button", name="More actions")
    last_item = main.get_by_role("menuitem").last

    trigger.click()
    _wait_two_frames(page)
    expect(trigger, "More actions menu closed after one click").to_have_attribute(
        "aria-expanded", "true"
    )
    expect(last_item).to_be_visible()

    # The second click lands while the panel is still fading out.
    trigger.dblclick()
    _wait_two_frames(page)
    expect(
        trigger, "a click on the button of a closing menu did not open it again"
    ).to_have_attribute("aria-expanded", "true")

    trigger.click()
    expect(trigger, "a second click left the menu open").to_have_attribute(
        "aria-expanded", "false"
    )
    expect(last_item).to_be_hidden()
    # Scroll and click in one task, so the scroll event is still undelivered
    # when the menu opens. detail 1 makes it a pointer click.
    trigger.evaluate(
        """el => {
            window.scrollBy(0, 40);
            el.dispatchEvent(new MouseEvent("click", { bubbles: true, detail: 1 }));
        }"""
    )
    _wait_two_frames(page)
    expect(
        trigger, "More actions menu closed by the scroll before its click"
    ).to_have_attribute("aria-expanded", "true")
    expect(last_item).to_be_visible()

    page.mouse.wheel(0, 300)
    expect(trigger, "More actions menu stayed open on scroll").to_have_attribute(
        "aria-expanded", "false"
    )


def _check_cleared_picker_returns_to_no_choice(modal: Locator, matching: int) -> None:
    """Setting the cohort picker back to no choice after a preview used to keep
    the previous target's title. The field shows its own error only once the
    dialog is submitted with nothing chosen."""
    modal.get_by_label("Cohort").select_option(label="Evening group")
    expect(
        modal.get_by_text(f"Add {matching} learners to Evening group?")
    ).to_be_visible()
    modal.get_by_label("Cohort").select_option(index=0)

    expect(modal.get_by_text("Add to cohort?", exact=True)).to_be_visible()
    expect(modal.get_by_text("Choose a cohort first.")).to_have_count(0)
    expect(modal.get_by_text("This field is required.")).to_have_count(0)
    confirm = modal.get_by_role("button", name="Add to cohort", exact=True)
    expect(confirm).to_be_enabled()
    confirm.click()
    expect(modal.get_by_text("This field is required.")).to_be_visible()


def _check_add_then_remove_a_cohort_for_every_matching_learner(
    page: Page, url: str, cohort: Cohort, matching: int
) -> None:
    page.set_viewport_size({"width": 1280, "height": 720})
    page.goto(f"{url}?learners-q=Pickme")
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")
    table = page.locator("#learners-table")

    table.locator("tbody input[name='keys']").first.check()
    main.get_by_role("button", name=f"Select all {matching}").click()
    main.get_by_role("button", name="Add to cohort", exact=True).click()
    # A picker refresh that fails ran nothing: the dialog says the preview
    # failed, not that a run may be half done.
    page.route(
        "**/__actions/**",
        lambda route: route.fulfill(status=500, body="server error"),
    )
    modal.get_by_label("Cohort").select_option(label="Evening group")
    expect(modal.get_by_role("alert")).to_have_text(
        "Could not show what changes. Try again."
    )
    page.unroute("**/__actions/**")
    # Clearing the choice refreshes the dialog, which drops the message.
    with page.expect_response("**/__actions/**"):
        modal.get_by_label("Cohort").select_option(value="")
    expect(modal.get_by_role("alert")).to_have_count(0)
    _check_cleared_picker_returns_to_no_choice(modal, matching)
    modal.get_by_label("Cohort").select_option(label="Evening group")
    expect(
        modal.get_by_text(f"Add {matching} learners to Evening group?")
    ).to_be_visible()
    modal.get_by_role("button", name="Add to cohort", exact=True).click()

    expect(
        modal.locator("#app-modal-body").get_by_text(f"{matching} learners changed.")
    ).to_be_visible()
    expect(page.locator("#app-modal-status")).to_have_text(
        f"{matching} learners changed."
    )
    assert CohortMembership.objects.filter(cohort=cohort).count() == matching

    # The table refreshes behind the summary; selecting again must wait for it.
    expect(table.locator("tbody td", has_text="Evening group").first).to_be_visible()
    modal.get_by_text("Close", exact=True).click()
    expect(modal).to_be_hidden()
    # The refresh leaves the selection empty, so a row is ticked again.
    table.locator("tbody input[name='keys']").first.check()
    main.get_by_role("button", name=f"Select all {matching}").click()
    main.get_by_role("button", name="More actions").click()
    main.get_by_role("menuitem", name="Remove from cohort", exact=True).click()
    modal.get_by_label("Cohort").select_option(label="Evening group")
    expect(
        modal.get_by_text(f"Remove {matching} learners from Evening group?")
    ).to_be_visible()
    modal.get_by_role("button", name="Remove from cohort", exact=True).click()

    expect(
        modal.locator("#app-modal-body").get_by_text(f"{matching} learners changed.")
    ).to_be_visible()
    assert not CohortMembership.objects.filter(cohort=cohort).exists()

    expect(table.locator("tbody td", has_text="Evening group")).to_have_count(0)
    modal.get_by_text("Close", exact=True).click()
    table.locator("tbody input[name='keys']").first.check()
    main.get_by_role("button", name="More actions").click()
    expect(
        main.get_by_role("menuitem", name="Resend setup email", exact=True)
    ).to_be_visible()
    assert_no_overflow_at_every_viewport(page, "after adding and removing a cohort")


def test_an_admin_selects_learners_and_adds_and_removes_a_cohort(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = _organisation_administered_by(educator_user)
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    matching = 13
    for _ in range(matching):
        LearnerFactory(organisation=organisation, user__first_name="Pickme")
    # More than one page of learners, and tall enough to scroll on a phone.
    for _ in range(max(30, LearnerDataTable.get_page_size() + 1) - matching):
        LearnerFactory(organisation=organisation, user__first_name="Other")
    url = interface_url(live_server, organisation.slug, "learners")

    with named_failures("ticked rows carry over to the cards"):
        _check_ticked_rows_stay_ticked_in_the_cards(page, url)
    with named_failures("selection bar on a phone"):
        _check_selection_bar_covers_nothing_on_a_phone(page)
    with named_failures("More actions menu"):
        _check_more_actions_menu_stays_open_until_a_scroll(page, url)
    with named_failures("add and remove a cohort in bulk"):
        _check_add_then_remove_a_cohort_for_every_matching_learner(
            page, url, cohort, matching
        )


def _check_background_run_keeps_the_reader_on_the_table(
    page: Page,
    learners_url: str,
    organisation: Organisation,
    learners: list[Learner],
) -> None:
    # Tasks run inline under test, so the run is over before the first poll.
    # Holding the poll at 204 is what shows the in-progress state.
    finished = False

    def status(route: Route) -> None:
        if finished:
            route.continue_()
        else:
            route.fulfill(status=204)

    page.route("**/learners/__runs/*", status)
    # The CSP build of Alpine reports an unsupported directive expression
    # only as a page error.
    page_errors: list[str] = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.goto(learners_url)
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")
    table = page.locator("#learners-table")

    table.locator("thead").get_by_label("Select all on this page").check()
    main.get_by_role("button", name="Deactivate", exact=True).click()
    expect(
        modal.get_by_text("You'll get a notification when it finishes.")
    ).to_be_visible()
    modal.get_by_role("button", name="Deactivate", exact=True).click()

    expect(modal).to_be_hidden()
    expect(page).to_have_url(learners_url)
    bar = main.locator("[data-total-count]")
    expect(bar.get_by_text("Deactivate is running…").first).to_be_visible()
    expect(main.get_by_role("button", name="More actions")).to_be_hidden()
    expect(main.get_by_role("button", name="Add to cohort", exact=True)).to_be_hidden()
    expect(bar.locator("svg.animate-spin")).to_be_visible()
    page.set_viewport_size(PHONE)
    bar_height = main.locator("[data-total-count]").evaluate(
        "el => el.getBoundingClientRect().height"
    )
    assert bar_height < 150
    checkboxes = table.locator("input[data-key], input[data-select-all]")
    # A header, a mobile and a bar "select all", and a table and a card box per row.
    expect(checkboxes).to_have_count(3 + 2 * len(learners))
    for checkbox in checkboxes.all():
        expect(checkbox).to_be_disabled()
    select_all = bar.get_by_role("button", name=re.compile("^(Select|Deselect) all"))
    clear = bar.get_by_role("button", name="Clear", exact=True)
    expect(select_all).to_be_disabled()
    expect(clear).to_be_disabled()

    finished = True

    expect(
        modal.locator("#app-modal-body").get_by_text("2 learners changed.")
    ).to_be_visible()
    # The default Status filter hides inactive learners, so the refreshed
    # table has no rows left to select.
    expect(table.locator("input[name='keys']")).to_have_count(0)
    modal.get_by_text("Close", exact=True).click()
    expect(modal).to_be_hidden()
    expect(bar).to_be_hidden()
    for checkbox in checkboxes.all():
        expect(checkbox).to_be_enabled()
    # The bar is hidden again, so its buttons are found past the role filter.
    for name in (re.compile("^(Select|Deselect) all"), "Clear"):
        expect(
            bar.get_by_role("button", name=name, include_hidden=True)
        ).to_be_enabled()
    assert not Learner.objects.filter(
        pk__in=[learner.pk for learner in learners], is_active=True
    ).exists()
    assert page_errors == []
    # A fresh active learner gives the table a row to tick with the full
    # action set showing in the bar at phone width.
    LearnerFactory(organisation=organisation)
    page.set_viewport_size(PHONE)
    page.goto(learners_url)
    table.locator("input[data-key]:visible").first.check()
    expect(bar).to_be_visible()
    expect(bar.get_by_role("button", name="Clear", exact=True)).to_be_visible()
    assert_no_horizontal_overflow(page)
    assert_no_overflow_at_every_viewport(page, "with a row ticked")


def _check_bulk_actions_without_javascript(
    browser: Browser,
    live_server: LiveServer,
    educator_user: AbstractBaseUser,
    organisation: Organisation,
    cohort: Cohort,
) -> None:
    """With scripting off, bulk deactivate returns to the list with the
    "2 learners changed." flash, and bulk add to cohort asks for the cohort
    first, then shows what changes, then reports "1 learner changed."
    """
    deactivated = [LearnerFactory(organisation=organisation) for _ in range(2)]
    remaining = LearnerFactory(organisation=organisation)
    context = browser.new_context(java_script_enabled=False)
    page = context.new_page()
    list_url = interface_url(live_server, organisation.slug, "learners")

    try:
        sign_in(page, live_server, educator_user)

        # Bulk deactivate.
        page.goto(list_url)
        rows = page.locator("#learners-table tbody input[name='keys']")
        for learner in deactivated:
            rows.and_(page.locator(f"[value='{learner.pk}']")).check()
        page.get_by_role("button", name="Deactivate", exact=True).first.click()
        page.get_by_role("button", name="Deactivate", exact=True).last.click()

        expect(page).to_have_url(list_url)
        expect(page.get_by_text("2 learners changed.")).to_be_visible()

        # Add to cohort. The default Status filter now hides the two
        # deactivated learners.
        page.goto(list_url)
        rows.and_(page.locator(f"[value='{remaining.pk}']")).check()
        page.get_by_role("button", name="Add to cohort", exact=True).first.click()
        page.get_by_label("Cohort", exact=True).select_option(label="Evening group")
        page.get_by_role("button", name="Show what changes").click()
        page.get_by_role("button", name="Add to cohort", exact=True).last.click()

        expect(page.get_by_text("1 learner changed.")).to_be_visible()
    finally:
        context.close()

    assert not any(
        learner.is_active
        for learner in Learner.objects.filter(
            pk__in=[learner.pk for learner in deactivated]
        )
    ), "bulk deactivate left a learner active"
    assert CohortMembership.objects.filter(cohort=cohort, learner=remaining).exists(), (
        "bulk add did not add the learner to the cohort"
    )


def test_an_admin_deactivates_learners_in_bulk_with_and_without_a_background_run(
    browser: Browser,
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
    settings: SettingsWrapper,
) -> None:
    page = educator_logged_in_page
    organisation = _organisation_administered_by(educator_user)
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    learners = [LearnerFactory(organisation=organisation) for _ in range(2)]
    url = interface_url(live_server, organisation.slug, "learners")

    default_threshold = config.BULK_BACKGROUND_THRESHOLD
    settings.BULK_BACKGROUND_THRESHOLD = 1
    with named_failures("deactivate in a background run"):
        _check_background_run_keeps_the_reader_on_the_table(
            page, url, organisation, learners
        )
    # Above the threshold the run would leave the no-script form for the
    # background, with no "changed" flash to show.
    settings.BULK_BACKGROUND_THRESHOLD = default_threshold
    with named_failures("bulk actions with scripting off"):
        _check_bulk_actions_without_javascript(
            browser, live_server, educator_user, organisation, cohort
        )


def _seed_learners(
    organisation: Organisation,
) -> tuple[list[Learner], list[Cohort], list[Course]]:
    """Six learners with ordinary two-word names and 30-character emails, each
    in two cohorts and registered for two courses with long titles, so the
    Cohorts and Courses cells are wide."""
    cohorts: list[Cohort] = [
        CohortFactory(organisation=organisation, name=n) for n in COHORT_NAMES
    ]
    courses: list[Course] = [CourseFactory(title=title) for title in COURSE_TITLES]
    learners: list[Learner] = []
    for first_name, last_name in LEARNER_NAMES:
        user: User = UserFactory(
            first_name=first_name,
            last_name=last_name,
            email=f"{first_name.lower()}.{last_name.lower()}@mylearners.co.za",
        )
        learner = LearnerFactory(user=user, organisation=organisation)
        for cohort in cohorts:
            CohortMembershipFactory(learner=learner, cohort=cohort)
        for course in courses:
            LearnerCourseRegistrationFactory(learner=learner, course=course)
        learners.append(learner)
    return learners, cohorts, courses


def _check_learners_whole(page: Page, where_on: str) -> None:
    """On every viewport, the open page does not scroll sideways and no
    ordinary learner name or email is cut off, in the table or in the cards."""
    main = page.locator("#main-content")
    expected_rows = len(LEARNER_NAMES)
    for viewport in (*TABLE_VIEWPORTS, *QA_VIEWPORTS):
        where = f"{where_on} at {viewport['width']}x{viewport['height']}"
        _resize(page, viewport)
        with named_failures(where):
            assert_no_horizontal_overflow(page)
            table = main.get_by_role("table").filter(
                has=page.get_by_role("columnheader", name="Learner")
            )
            if table.is_visible():
                expect(table.locator("tbody tr")).to_have_count(expected_rows)
                column = table.locator("th").evaluate_all(
                    "ths => ths.findIndex(t => t.textContent.includes('Learner')) + 1"
                )
                assert column, f"No Learner column {where}"
                assert_names_whole(table, column, "Learner", where)
                continue
            # A phone card spends its width on the checkbox, the open-page icon
            # and the quick-view trigger, so a 30-character email cannot fit
            # and keeps its ellipsis there. The name must still show whole.
            names = main.locator("li span.truncate:visible").filter(
                has_text=re.compile(
                    "|".join(f"^{first} {last}$" for first, last in LEARNER_NAMES)
                )
            )
            expect(names.first, f"neither a table nor cards {where}").to_be_visible()
            assert names.count() == expected_rows, f"Learner cards missing {where}"
            clipped = names.evaluate_all(
                """els => els.filter(s => s.scrollWidth - s.clientWidth > 1)
                .map(s => s.textContent.trim())"""
            )
            assert not clipped, f"Learner name is cut off {where}: {clipped}"


def _check_table_fits_its_scroll_container(page: Page) -> None:
    """At 1280x800 the Learner table is no wider than the box that scrolls it,
    and its last column, with any row actions, ends inside the card's border."""
    _resize(page, LAPTOP)
    table = page.locator("#main-content").get_by_role("table")
    expect(table).to_be_visible()
    overflow = table.evaluate(
        """t => {
            const box = t.closest('.overflow-x-auto');
            return box.scrollWidth - box.clientWidth;
        }"""
    )
    assert overflow <= 0, f"Table is {overflow}px wider than its scroll container"
    past_card_edge = table.evaluate(
        """t => {
            const card = t.closest('.panel-surface');
            const inner = card.getBoundingClientRect().right
                - parseFloat(getComputedStyle(card).borderRightWidth);
            const last = t.querySelector('thead th:last-child');
            return last.getBoundingClientRect().right - inner;
        }"""
    )
    assert past_card_edge <= 0, (
        f"The last column runs {past_card_edge:.2f}px past the card's edge"
    )


def _check_names_whole_beside_two_cohorts(page: Page) -> None:
    """Two cohorts in one cell used to wrap it over three lines and squeeze the
    Learner column until a short name was cut off. The page is at 1280x800."""
    table = page.locator("#main-content").get_by_role("table")
    overflow = table.evaluate("el => el.scrollWidth - el.parentElement.clientWidth")
    assert overflow <= 0, f"Learners table is {overflow}px wider than its card"
    for first_name, last_name in LEARNER_NAMES:
        name = table.locator("td a span.truncate").get_by_text(
            f"{first_name} {last_name}", exact=True
        )
        expect(name).to_be_visible()
        hidden = name.evaluate("el => el.scrollWidth - el.clientWidth")
        assert hidden <= 1, (
            f"{first_name} {last_name} is cut off: {hidden}px of the name is hidden"
        )


def _check_toolbar_is_one_row(page: Page) -> None:
    """The search, Add filter and Export CSV share one row (at 768 they used
    to take two)."""
    controls = [
        page.get_by_role("searchbox"),
        page.get_by_text("Add filter"),
        page.get_by_role("link", name="Export CSV"),
    ]
    for viewport in QA_VIEWPORTS[1:]:
        _resize(page, viewport)
        for control in controls:
            expect(control).to_be_visible()
        middles = page.evaluate(
            """els => els.map(el => {
                const box = el.getBoundingClientRect();
                return box.y + box.height / 2;
            })""",
            [control.element_handle() for control in controls],
        )
        assert max(middles) - min(middles) < 8, f"toolbar wraps at {viewport}"


def _check_cards_with_a_sort_menu_until_the_table_fits(page: Page) -> None:
    """The table is cards, with a Sort menu and no column headers, wherever its
    own container is narrow (it used to squeeze each name to a few letters at
    768), and a table with column headers and no Sort menu at 1920."""
    main = page.locator("#main-content")
    table = main.get_by_role("table")
    card = main.locator("[data-card-primary-line]").first
    sort = main.get_by_role("button", name="Sort", exact=True)

    _resize(page, TABLET)
    expect(card, "cards not shown at 768px").to_be_visible()
    expect(table, "table shown at 768px").to_be_hidden()
    expect(main.locator("ul").get_by_text("Thabo Mokoena").first).to_be_visible()
    assert_no_horizontal_overflow(page)
    expect(main.get_by_role("columnheader").first).to_be_hidden()
    expect(sort, "Sort menu missing at 768px").to_be_visible()

    # Resizing the open page, without a reload, brings the column headers back.
    _resize(page, DESKTOP)
    expect(table, "table not shown at 1920px").to_be_visible()
    expect(card, "cards shown at 1920px").to_be_hidden()
    expect(main.get_by_role("columnheader").first).to_be_visible()
    expect(sort, "Sort menu shown at 1920px").to_be_hidden()


def _check_cohort_table_is_cards_with_its_buttons_in_view_on_a_tablet(
    page: Page,
) -> None:
    """On a tablet the cohort's learners table once stayed a table, with a
    clipped name and its Remove and Move buttons behind a sideways scroll."""
    main = page.locator("#main-content")
    _resize(page, TABLET)
    expect(main.get_by_role("table")).to_be_hidden()
    expect(main.locator("ul").get_by_text("Thabo Mokoena").first).to_be_visible()
    for name in ("Remove", "Move"):
        button = main.locator("ul").get_by_role("link", name=re.compile(name)).first
        expect(button).to_be_visible()
        box = button.bounding_box()
        assert box is not None
        assert box["x"] + box["width"] <= TABLET["width"], f"{name} is off screen"
    assert_no_horizontal_overflow(page)


def _check_at_risk_badge_shows_at_every_width(
    page: Page, last_name: str, badge: str
) -> None:
    """The course's at-risk badge shows on the learner's visible row or card."""
    entry = page.locator("#main-content").locator("tr:visible, li:visible")
    for viewport in QA_VIEWPORTS:
        _resize(page, viewport)
        expect(
            entry.filter(has_text=last_name).get_by_text(badge, exact=True).first,
            f"{badge!r} badge missing at {viewport}",
        ).to_be_visible()
        assert_no_horizontal_overflow(page)


def _check_sidebar_stays_below_the_header_at_the_bottom(page: Page) -> None:
    """Scrolled to the bottom of a long page, the footer once pushed the docked
    sidebar up under the sticky header."""
    _resize(page, LAPTOP)
    sidebar = page.locator("dialog[data-shell-navigation]")
    expect(sidebar).to_be_visible()
    assert page.evaluate("document.documentElement.scrollHeight") > 1000, (
        "the page is too short to scroll its footer into view"
    )

    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    _wait_two_frames(page)

    gap = sidebar.evaluate(
        """el => el.getBoundingClientRect().top
            - document.querySelector('header.header').getBoundingClientRect().bottom"""
    )
    assert gap >= -0.5, f"sidebar top is {-gap}px under the header's bottom"


def test_an_admin_reads_the_learner_tables_at_every_width(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = _organisation_administered_by(educator_user)
    learners, cohorts, courses = _seed_learners(organisation)
    learners_url = interface_url(live_server, organisation.slug, "learners")

    page.goto(learners_url)
    with named_failures("Learners page"):
        _check_learners_whole(page, "Learners page")
        _check_table_fits_its_scroll_container(page)
        _check_names_whole_beside_two_cohorts(page)
        _check_toolbar_is_one_row(page)
        _check_cards_with_a_sort_menu_until_the_table_fits(page)

    page.goto(
        interface_url(
            live_server, organisation.slug, f"cohorts/{cohorts[0].pk}/__tabs/learners"
        )
    )
    with named_failures("cohort Learners tab"):
        _check_learners_whole(page, "cohort Learners tab")
        _check_table_fits_its_scroll_container(page)
        _check_cohort_table_is_cards_with_its_buttons_in_view_on_a_tablet(page)

    page.goto(interface_url(live_server, organisation.slug, f"courses/{courses[0].pk}"))
    with named_failures("course registrations"):
        _check_learners_whole(page, "course registrations")

    # A spent quiz widens the Courses cell, so it comes after the width checks.
    register_with_spent_quiz(learners[3], "Spent course")
    page.goto(learners_url)
    with named_failures("at-risk badge"):
        _check_at_risk_badge_shows_at_every_width(
            page, "Naidoo", "No attempts left: Spent course quiz"
        )

    for index in range(30):
        extra = LearnerFactory(
            user=UserFactory(first_name="Extra", last_name=f"Learner{index:02d}"),
            organisation=organisation,
        )
        CohortMembershipFactory(learner=extra, cohort=cohorts[0])
    page.goto(learners_url)
    with named_failures("sidebar on a long page"):
        _check_sidebar_stays_below_the_header_at_the_bottom(page)

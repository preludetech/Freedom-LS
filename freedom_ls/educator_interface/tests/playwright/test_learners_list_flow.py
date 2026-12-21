"""E2E Playwright flow for the Learners list: Add learner through the native
#app-modal. The outcomes and headers are covered by test_actions.py; what only
a browser shows is that "Add and add another" keeps the dialog on an empty
form with the outcome above it, that the result replaces the form after Add,
and that the list behind it refreshes to show the new learner.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Browser, Page, Response, Route, expect
from pytest_django.fixtures import SettingsWrapper
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.educator_interface.panels.learner.data_tables import LearnerDataTable
from freedom_ls.educator_interface.tests.helpers import register_with_spent_quiz
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import CohortMembership, Learner
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.reports.tests.helpers import requires_tailwind_bundle
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

from .helpers import interface_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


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
    page.wait_for_load_state("networkidle")
    assert failed == []

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)


def test_bulk_add_then_remove_cohort_for_every_matching_learner(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    matching = 13
    for _ in range(matching):
        LearnerFactory(organisation=organisation, user__first_name="Pickme")
    for _ in range(3):
        LearnerFactory(organisation=organisation, user__first_name="Other")
    page.goto(
        f"{interface_url(live_server, organisation.slug, 'learners')}?learners-q=Pickme"
    )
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
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)


def test_a_background_bulk_run_keeps_the_reader_on_the_table_until_it_finishes(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
    settings: SettingsWrapper,
) -> None:
    settings.BULK_BACKGROUND_THRESHOLD = 1
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    learners = [LearnerFactory(organisation=organisation) for _ in range(2)]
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
    learners_url = interface_url(live_server, organisation.slug, "learners")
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
    page.set_viewport_size({"width": 375, "height": 812})
    bar_height = main.locator("[data-total-count]").evaluate(
        "el => el.getBoundingClientRect().height"
    )
    assert bar_height < 120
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
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(learners_url)
    table.locator("input[data-key]:visible").first.check()
    expect(bar).to_be_visible()
    expect(bar.get_by_role("button", name="Clear", exact=True)).to_be_visible()
    assert_no_horizontal_overflow(page)
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)


def test_the_cohort_learners_table_is_cards_with_its_buttons_in_view_on_a_tablet(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """On a tablet the cohort's learners table stayed a table with a clipped
    name and its Remove and Move buttons behind a sideways scroll."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    cohort = CohortFactory(organisation=organisation, name="Alpha Cohort")
    CohortFactory(organisation=organisation, name="Beta Cohort")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Aaron",
        user__last_name="Abercrombie",
    )
    CohortMembership.objects.create(cohort=cohort, learner=learner)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    main = page.locator("#main-content")
    url = interface_url(
        live_server, organisation.slug, f"cohorts/{cohort.pk}/__tabs/learners"
    )

    page.set_viewport_size({"width": 768, "height": 1024})
    page.goto(url)
    expect(main.get_by_role("table")).to_be_hidden()
    expect(main.locator("ul").get_by_text("Aaron Abercrombie").first).to_be_visible()
    for name in ("Remove", "Move"):
        button = main.locator("ul").get_by_role("link", name=re.compile(name)).first
        expect(button).to_be_visible()
        box = button.bounding_box()
        assert box is not None
        assert box["x"] + box["width"] <= 768
    assert_no_horizontal_overflow(page)


def test_learners_list_without_javascript_flow(
    browser: Browser,
    live_server: LiveServer,
    educator_user: AbstractBaseUser,
) -> None:
    """With scripting off, bulk deactivate returns to the list with the
    "2 learners changed." flash, and bulk add to cohort asks for the cohort
    first, then shows what changes, then reports "1 learner changed."
    """
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    cohort = CohortFactory(organisation=organisation, name="Evening group")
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
        # deactivated learners, leaving one row.
        page.goto(list_url)
        page.locator("#learners-table tbody input[name='keys']").first.check()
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


def test_learners_list_layout_flow(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """At 768, 1440 and 1920 the search, Add filter and Export CSV share one
    row (at 768 they used to take two). The table is cards, with a Sort menu
    and no column headers, wherever its own container is narrow (it used to
    squeeze each name to a few letters at 768), and a table with column
    headers and no Sort menu at 1920. Setting the cohort picker back to no
    choice returns the dialog to "Add to cohort?" with confirm disabled (it
    used to keep the previous target's title and enabled confirm)."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    LearnerFactory(
        organisation=organisation,
        user__first_name="Aaron",
        user__last_name="Abercrombie",
    )
    spent = LearnerFactory(
        organisation=organisation,
        user__first_name="Zelda",
        user__last_name="Spentquiz",
    )
    register_with_spent_quiz(spent, "Spent course")
    # Add filter shows only while a hidden filter has a choice to offer.
    CohortFactory(organisation=organisation, name="Evening group")
    url = interface_url(live_server, organisation.slug, "learners")
    main = page.locator("#main-content")
    table = main.get_by_role("table")
    card = main.locator("[data-card-primary-line]").first

    # Toolbar.
    for viewport in QA_VIEWPORTS[1:]:
        page.set_viewport_size(viewport)
        page.goto(url)
        controls = [
            page.get_by_role("searchbox"),
            page.get_by_text("Add filter"),
            page.get_by_role("link", name="Export CSV"),
        ]
        middles = []
        for control in controls:
            box = control.bounding_box()
            assert box is not None
            middles.append(box["y"] + box["height"] / 2)
        assert max(middles) - min(middles) < 8, f"toolbar wraps at {viewport}"

    # Cards and sort menu at 768.
    page.set_viewport_size({"width": 768, "height": 1024})
    page.goto(url)
    expect(card, "cards not shown at 768px").to_be_visible()
    expect(table, "table shown at 768px").to_be_hidden()
    expect(main.locator("ul").get_by_text("Aaron Abercrombie").first).to_be_visible()
    assert_no_horizontal_overflow(page)
    expect(main.get_by_role("columnheader").first).to_be_hidden()
    expect(
        main.get_by_role("button", name="Sort", exact=True),
        "Sort menu missing at 768px",
    ).to_be_visible()

    # Table at 1920: resizing the open page, without a reload, brings the
    # column headers back and hides the Sort menu.
    page.set_viewport_size({"width": 1920, "height": 1080})
    expect(table, "table not shown at 1920px").to_be_visible()
    expect(card, "cards shown at 1920px").to_be_hidden()
    expect(main.get_by_role("columnheader").first).to_be_visible()
    expect(
        main.get_by_role("button", name="Sort", exact=True),
        "Sort menu shown at 1920px",
    ).to_be_hidden()

    # The course's at-risk badge shows on the learner's visible row or card.
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        page.goto(url)
        learner_entry = main.locator("tr:visible, li:visible").filter(
            has_text="Spentquiz"
        )
        expect(
            learner_entry.get_by_text(
                "No attempts left: Spent course quiz", exact=True
            ).first,
            f"No attempts left badge missing at {viewport}",
        ).to_be_visible()
        assert_no_horizontal_overflow(page)

    # Cleared picker. It opens a dialog, so it runs last.
    modal = page.locator("#app-modal")
    page.locator("#learners-table tbody input[name='keys']").first.check()
    main.get_by_role("button", name="Add to cohort", exact=True).click()
    modal.get_by_label("Cohort").select_option(label="Evening group")
    expect(modal.get_by_text("Add 1 learner to Evening group?")).to_be_visible()
    modal.get_by_label("Cohort").select_option(index=0)

    expect(modal.get_by_text("Add to cohort?", exact=True)).to_be_visible()
    # No prompt and no error until the dialog is submitted with nothing chosen;
    # then the field shows its own error.
    expect(modal.get_by_text("Choose a cohort first.")).to_have_count(0)
    expect(modal.get_by_text("This field is required.")).to_have_count(0)
    confirm = modal.get_by_role("button", name="Add to cohort", exact=True)
    expect(confirm).to_be_enabled()
    confirm.click()
    expect(modal.get_by_text("This field is required.")).to_be_visible()


def test_learners_list_selection_flow(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """On a phone the selection bar does not cover the last card checkbox or
    the Next link (it once sat fixed over the last cards, so they could not
    be tapped once a row was ticked). On a desktop one click on "More actions"
    opens the menu and keeps it open (opening scrolled the page and any scroll
    closes a dropdown), and a scroll then closes it."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    for _ in range(max(30, LearnerDataTable.get_page_size() + 1)):
        LearnerFactory(organisation=organisation)
    url = interface_url(live_server, organisation.slug, "learners")
    topmost = """el => {
        const box = el.getBoundingClientRect();
        const hit = document.elementFromPoint(
            box.x + box.width / 2, box.y + box.height / 2);
        return hit === el;
    }"""

    # Selection bar on a phone.
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(url)
    checkboxes = page.locator("ul input[data-key]")
    checkboxes.first.check()
    checkboxes.last.scroll_into_view_if_needed()
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    assert checkboxes.last.evaluate(topmost), (
        "selection bar covers the last card checkbox"
    )
    next_link = page.get_by_role("link", name="Next", exact=True)
    assert next_link.evaluate(topmost), "selection bar covers the Next link"

    # More actions menu on a desktop.
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(url)
    main = page.locator("#main-content")
    main.locator("#learners-table input[name='keys']").first.check()
    trigger = main.get_by_role("button", name="More actions")
    trigger.click()
    page.wait_for_timeout(500)

    expect(trigger, "More actions menu closed after one click").to_have_attribute(
        "aria-expanded", "true"
    )
    expect(main.get_by_role("menuitem").last).to_be_visible()

    page.mouse.wheel(0, 300)
    expect(trigger, "More actions menu stayed open on scroll").to_have_attribute(
        "aria-expanded", "false"
    )


def test_learners_ticked_in_the_table_stay_ticked_in_the_cards(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """Two learners ticked on a wide screen are two ticked cards on a phone,
    and the selection bar still counts them."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    for _ in range(3):
        LearnerFactory(organisation=organisation)

    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(interface_url(live_server, organisation.slug, "learners"))
    boxes = page.locator("#learners-table tbody input[name='keys']")
    boxes.nth(0).check()
    boxes.nth(1).check()
    expect(page.locator("#learners-table").get_by_role("status")).to_have_text(
        "2 selected"
    )

    page.set_viewport_size({"width": 375, "height": 812})
    cards = page.locator("#learners-table ul input[data-key]")
    expect(cards.nth(0)).to_be_checked()
    expect(cards.nth(1)).to_be_checked()
    expect(cards.nth(2)).not_to_be_checked()
    expect(page.locator("[data-total-count]").get_by_text("2 selected")).to_be_visible()


@requires_tailwind_bundle
def test_learners_table_keeps_short_names_whole_when_a_learner_is_in_two_cohorts(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """A learner in two long-named cohorts used to wrap the Cohorts cell over
    three lines and squeeze the Learner column, cutting a short name to
    "Liam Br...". Each name shows whole and the table fits its card. The email
    under a name may end in an ellipsis: the Learner column gives way first
    when the platform's font is wide, so only the name is held to fitting."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    cohorts = [
        CohortFactory(organisation=organisation, name=name)
        for name in ("Intake January 2028", "QA Retire Cohort")
    ]
    course = CourseFactory(title="Commercial Law Refresher Course")
    names = (("Liam", "Brennan"), ("Fatima", "Patel"))
    for first_name, last_name in names:
        learner = LearnerFactory(
            organisation=organisation,
            user__first_name=first_name,
            user__last_name=last_name,
            user__email=f"{first_name.lower()}@example.test",
        )
        for cohort in cohorts:
            CohortMembershipFactory(learner=learner, cohort=cohort)
        LearnerCourseRegistrationFactory(learner=learner, course=course)

    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(interface_url(live_server, organisation.slug, "learners"))
    table = page.locator("#main-content").get_by_role("table")
    expect(table).to_be_visible()

    overflow = table.evaluate("el => el.scrollWidth - el.parentElement.clientWidth")
    assert overflow <= 0, f"Learners table is {overflow}px wider than its card"
    for first_name, last_name in names:
        name = table.locator("td a span.truncate").get_by_text(
            f"{first_name} {last_name}", exact=True
        )
        expect(name).to_be_visible()
        hidden = name.evaluate("el => el.scrollWidth - el.clientWidth")
        assert hidden <= 1, (
            f"{first_name} {last_name} is cut off: {hidden}px of the name is hidden"
        )

"""Browser flow for finding your way around the educator interface: on a phone,
across the sidebar breakpoint and with scripting off.

Below ``lg`` the sidebar is a modal ``<dialog>`` opened with ``showModal()``;
from ``lg`` up it docks as a column. The Django test client never runs the
sheet controller, and ``<dialog>`` modality, focus and session history are
browser state.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Browser, Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    LearnerFactory,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
    assert_short_page_footer_at_viewport_bottom,
)

from .helpers import interface_url, named_failures

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_PHONE = QA_VIEWPORTS[0]
# Wide enough that the sidebar docks as a desktop column.
_DESKTOP = {"width": 1442, "height": 900}

_NAVIGATION = "dialog[aria-label='Navigation']"
_MODAL_NAVIGATION = f"{_NAVIGATION}:modal"

_DOCKED_BESIDE_CONTENT = """() => {
    const sidebar = document.querySelector("dialog[aria-label='Navigation']");
    const main = document.getElementById("interface-main");
    const s = sidebar.getBoundingClientRect();
    const m = main.getBoundingClientRect();
    return s.width > 0 && s.width < window.innerWidth / 2 && m.x >= s.x + s.width - 1;
}"""

_SHEET_AT_REST = """() => document
    .querySelector("dialog[aria-label='Navigation']")
    .getAnimations({subtree: true}).length === 0"""


def _assert_docked_beside_content(page: Page, step: str) -> None:
    with named_failures(f"{step}: sidebar not docked beside the content"):
        page.wait_for_function(_DOCKED_BESIDE_CONTENT)


def _assert_sheet_is_its_own_dialog_and_closes_on_escape(page: Page) -> None:
    """The sidebar and the table's filter sheet are two nested sidePanel
    components; the nav button must open its own dialog, not the nearer one."""
    sheet = page.locator(_NAVIGATION)
    filter_sheet = page.locator("dialog[aria-label='Filter']")
    toggle = page.get_by_role("button", name="Open navigation panel")
    expect(sheet, "phone load: navigation sheet open").to_be_hidden()
    expect(filter_sheet, "phone load: filter sheet open").to_be_hidden()
    toggle.click()
    expect(sheet, "open: no navigation sheet").to_be_visible()
    expect(filter_sheet, "open: the filter sheet opened too").to_be_hidden()
    expect(sheet.locator("#sidebar-nav"), "open: no links").to_be_visible()

    body = sheet.locator(".side-panel-body")
    expect(body, "open: top left not rounded").to_have_css(
        "border-top-left-radius", "16px"
    )
    expect(body, "open: top right not rounded").to_have_css(
        "border-top-right-radius", "16px"
    )

    # The sheet has no close control; Esc closes it and returns focus to the
    # toggle that opened it.
    expect(
        sheet.get_by_role("button", name="Close navigation"),
        "open: the sheet has a close control",
    ).to_have_count(0)
    page.keyboard.press("Escape")
    expect(sheet, "Esc: sheet still open").to_be_hidden()
    expect(toggle, "Esc: focus not returned to the toggle").to_be_focused()


def _assert_reduced_motion_drops_the_slide(page: Page) -> None:
    """The slide is a CSS transition that reduced motion switches off. Leaves
    the sheet open."""
    sheet = page.locator(_NAVIGATION)
    page.emulate_media(reduced_motion="reduce")
    page.get_by_role("button", name="Open navigation panel").click()
    expect(sheet, "reduced motion: sheet not open").to_be_visible()
    expect(sheet, "reduced motion: the sheet still slides").to_have_css(
        "transition-duration", "0s"
    )


def _assert_section_link_loads_without_a_reload(
    page: Page, learners_url: str, cohorts_url: str
) -> None:
    """A section link loads over htmx (a surviving window marker proves no
    document load), dismisses the sheet and moves focus into the content: the
    toggle was swapped out with the content it sat in."""
    sheet = page.locator(_NAVIGATION)
    page.evaluate("window.__noReloadMarker = true")
    sheet.get_by_role("link", name="Cohorts").click()
    expect(page, "section link: wrong address").to_have_url(cohorts_url)
    expect(
        page.get_by_role("link", name="Alpha Cohort", exact=True),
        "section link: no cohort list",
    ).to_be_visible()
    expect(sheet, "section link: sheet still open").to_be_hidden()
    expect(
        page.locator("#main-content"), "section link: focus not in the content"
    ).to_be_focused()
    assert page.evaluate("window.__noReloadMarker === true"), (
        "section link: the document was reloaded"
    )
    page.go_back()
    expect(page, "section link: Back did not return").to_have_url(learners_url)


def _assert_switching_organisation_closes_the_sheet(
    page: Page, cohorts_url: str, other_cohorts_url: str
) -> None:
    """Back restores the organisation switched away from with its content, not
    a mismatch."""
    sheet = page.locator(_NAVIGATION)
    page.goto(cohorts_url)
    page.get_by_role("button", name="Open navigation panel").click()
    expect(sheet, "switch: sheet not open").to_be_visible()
    page.get_by_role("button", name="Switch organisation").click()
    page.get_by_role("menuitemradio", name="Org B").click()
    expect(page, "switch: wrong address").to_have_url(other_cohorts_url)
    expect(sheet, "switch: sheet still open").to_be_hidden()
    expect(
        page.get_by_role("link", name="Beta Cohort", exact=True),
        "switch: no cohort of the new organisation",
    ).to_be_visible()
    page.go_back()
    expect(page, "switch Back: wrong address").to_have_url(cohorts_url)
    expect(sheet, "switch Back: sheet open").to_be_hidden()
    expect(
        page.locator("#scope-switcher"), "switch Back: switcher names another"
    ).to_contain_text("Org A")
    expect(
        page.get_by_role("link", name="Alpha Cohort", exact=True),
        "switch Back: content of another organisation",
    ).to_be_visible()


def _assert_widening_docks_the_open_sheet(page: Page) -> None:
    sheet = page.locator(_NAVIGATION)
    page.get_by_role("button", name="Open navigation panel").click()
    expect(sheet, "widen: sheet not open").to_be_visible()
    expect(page.locator(_MODAL_NAVIGATION), "widen: sheet not modal").to_have_count(1)
    page.set_viewport_size(_DESKTOP)
    # Docking closes the modal and re-shows the dialog without modality, so
    # the sheet is briefly hidden in between: settle on non-modal first.
    expect(page.locator(_MODAL_NAVIGATION), "widen: still modal").to_have_count(0)
    expect(sheet, "widen: sidebar gone").to_be_visible()
    # The docked column and the content settle over a few frames, so the
    # geometry is waited for rather than read once: a sidebar at least 200px
    # wide with the content, at least 800px wide, laid out to its right.
    with named_failures("widen: sidebar and content not laid out side by side"):
        page.wait_for_function(
            """() => {
                const sidebar = document.querySelector("dialog[aria-label='Navigation']");
                const main = document.getElementById("main-content");
                if (!sidebar || !main) return false;
                const s = sidebar.getBoundingClientRect();
                const m = main.getBoundingClientRect();
                return s.width >= 200 && m.width >= 800 && m.x >= s.x + s.width;
            }"""
        )


def _assert_create_cohort_sheet_fits_and_reopens_empty(
    page: Page, cohorts_url: str
) -> None:
    """The create-cohort bottom sheet shows its field and both buttons without
    scrolling. It slides out over its closing transition, so its form stays
    until the next open replaces it rather than sending an empty sheet down
    the screen. Leaves the sheet open."""
    page.set_viewport_size(_PHONE)
    page.goto(cohorts_url)
    expect(page.locator(_NAVIGATION), "create: navigation open").to_be_hidden()
    dialog = page.locator("#app-modal")
    create_trigger = page.get_by_role("link", name="Create cohort")
    create_trigger.click()
    expect(dialog, "create: no dialog").to_be_visible()
    name_field = dialog.get_by_label("Name")
    cancel = dialog.get_by_role("button", name="Cancel")
    expect(name_field, "create: field off screen").to_be_in_viewport()
    expect(cancel, "create: Cancel off screen").to_be_in_viewport()
    expect(
        dialog.get_by_role("button", name="Add", exact=True), "create: Add off screen"
    ).to_be_in_viewport()

    name_field.fill("Half-typed cohort")
    cancel.click()
    expect(
        page.locator("#app-modal-body form"), "Cancel: form removed while closing"
    ).to_have_count(1)
    expect(dialog, "Cancel: dialog still open").to_be_hidden()
    create_trigger.click()
    expect(dialog, "reopen: no dialog").to_be_visible()
    expect(name_field, "reopen: draft kept").to_have_value("")


def _assert_escape_reaches_the_dialog_over_a_docked_sidebar(page: Page) -> None:
    dialog = page.locator("#app-modal")
    page.set_viewport_size(_DESKTOP)
    expect(dialog, "widen: dialog closed").to_be_visible()
    page.keyboard.press("Escape")
    expect(dialog, "widen then Esc: dialog still open").to_be_hidden()
    expect(page.locator(_NAVIGATION), "widen then Esc: no sidebar").to_be_visible()


def _assert_dirty_dialog_asks_before_discarding(page: Page, cohorts_url: str) -> None:
    page.set_viewport_size(_PHONE)
    page.goto(cohorts_url)
    expect(page.locator(_NAVIGATION), "discard: navigation open").to_be_hidden()
    page.get_by_role("link", name="Create cohort").click()
    dialog = page.locator("#app-modal")
    expect(dialog, "discard: no dialog").to_be_visible()
    name_field = dialog.get_by_label("Name")
    name_field.fill("Half-typed cohort")
    page.set_viewport_size(_DESKTOP)
    expect(dialog, "discard: dialog closed on widening").to_be_visible()
    name_field.focus()
    page.keyboard.press("Escape")
    discard = page.get_by_role("dialog", name="Discard changes?")
    expect(discard, "discard: not asked").to_be_visible()
    discard.get_by_role("button", name="Discard").click()
    expect(dialog, "discard: dialog still open").to_be_hidden()


def _assert_first_tab_reaches_the_header(page: Page, cohorts_url: str) -> None:
    page.goto(cohorts_url)
    expect(page.locator(_NAVIGATION), "first Tab: no sidebar").to_be_visible()
    assert page.evaluate("document.activeElement === document.body"), (
        "first Tab: something already holds focus"
    )
    page.keyboard.press("Tab")
    assert page.evaluate(
        "document.querySelector('header.header').contains(document.activeElement)"
    ), "first Tab: focus not in the site header"


def _assert_short_page_footer_and_docked_sidebar(page: Page, cohorts_url: str) -> None:
    """A short page ends with the footer at the viewport's bottom. The shell
    wrapper used to be a full viewport tall below the header, which pushed the
    footer just below the fold so the page scrolled."""
    page.set_viewport_size(QA_VIEWPORTS[2])
    page.goto(cohorts_url)
    expect(page.locator(_NAVIGATION), "1920 load: no sidebar").to_be_visible()
    expect(page.locator("body > footer"), "short page: no footer").to_be_visible()
    with named_failures("short page footer"):
        assert_short_page_footer_at_viewport_bottom(page)
    _assert_docked_beside_content(page, "1920 load")


def _assert_a_reshown_sidebar_is_a_column(page: Page) -> None:
    """The grid's columns follow the dialog's own open state, so a sidebar
    re-shown directly, without the controller, is still a column."""
    page.evaluate("document.querySelector(\"dialog[aria-label='Navigation']\").close()")
    with named_failures("closed sidebar: content did not take its column"):
        page.wait_for_function(
            "() => document.getElementById('interface-main').getBoundingClientRect().x === 0"
        )
    page.evaluate("document.querySelector(\"dialog[aria-label='Navigation']\").show()")
    _assert_docked_beside_content(page, "re-shown sidebar")


def _assert_widening_during_the_close_docks(page: Page) -> None:
    """The sheet stays in the top layer until its closing transition ends, and
    a dock attempted before then is refused by the browser. Needs the slide
    animation on."""
    sheet = page.locator(_NAVIGATION)
    page.set_viewport_size(_PHONE)
    expect(sheet, "closing: sidebar open on a phone").to_be_hidden()
    page.get_by_role("button", name="Open navigation panel").click()
    expect(page.locator(_MODAL_NAVIGATION), "closing: not modal").to_have_count(1)
    page.set_viewport_size(QA_VIEWPORTS[2])
    expect(page.locator(_MODAL_NAVIGATION), "closing: still modal").to_have_count(0)
    expect(sheet, "closing: sidebar gone").to_be_visible()
    _assert_docked_beside_content(page, "closing")


def _assert_switcher_popover_opens_under_its_trigger(
    page: Page, cohorts_url: str
) -> None:
    page.set_viewport_size({"width": 1024, "height": 768})
    page.goto(cohorts_url)
    trigger = page.get_by_role("button", name="Switch organisation")
    trigger.click()
    expect(
        page.get_by_role("menuitemradio").first, "switcher at 1024px: no options"
    ).to_be_visible()
    trigger_box = trigger.bounding_box()
    options_box = page.get_by_role("menu", name="Switch organisation").bounding_box()
    assert trigger_box is not None
    assert options_box is not None
    assert abs(options_box["y"] - (trigger_box["y"] + trigger_box["height"])) < 16, (
        "switcher popover not directly under its trigger at 1024px"
    )
    assert options_box["x"] >= trigger_box["x"] - 1, (
        "switcher popover starts left of its trigger at 1024px"
    )
    assert options_box["x"] < trigger_box["x"] + trigger_box["width"], (
        "switcher popover starts right of its trigger at 1024px"
    )


def _assert_a_sortable_table_keeps_the_sidebar(page: Page, course_url: str) -> None:
    """A table with sort options and no filters renders no filter sheet. Its
    toolbar must not run a side panel of its own: one that did adopted the
    navigation dialog, closed it when the viewport widened past the sidebar
    breakpoint and, being mobile-only, never docked it again."""
    sidebar = page.locator(_NAVIGATION)
    page.set_viewport_size(_PHONE)
    page.goto(course_url)
    expect(
        page.get_by_role("button", name="Sort"), "course page: no Sort button"
    ).to_be_visible()
    expect(sidebar, "course page: navigation open").to_be_hidden()
    page.get_by_role("button", name="Open navigation panel").click()
    expect(page.locator(_MODAL_NAVIGATION), "course page: not modal").to_have_count(1)
    # Let the sheet's opening transition finish, as a reader's would have.
    with named_failures("course page: the sheet never came to rest"):
        page.wait_for_function(_SHEET_AT_REST)
    page.set_viewport_size(QA_VIEWPORTS[2])
    expect(page.locator(_MODAL_NAVIGATION), "course page: still modal").to_have_count(0)
    expect(sidebar, "course page: sidebar gone").to_be_visible()
    _assert_docked_beside_content(page, "course page")


def _assert_navigation_without_javascript(
    browser: Browser,
    live_server: LiveServer,
    page: Page,
    user: AbstractBaseUser,
    url: str,
) -> None:
    """With scripting off nothing opens the navigation dialog, so it is laid
    out statically: at 1920 it docks as the left column, in the same place and
    width as with scripting on; on a phone it collapses behind a closed Menu
    disclosure, so the content comes first, and opening the Menu shows it in
    flow above the content."""
    page.set_viewport_size(QA_VIEWPORTS[2])
    page.goto(url)
    expect(page.locator(_NAVIGATION), "scripted 1920: no sidebar").to_be_visible()
    with_script = page.locator(_NAVIGATION).bounding_box()

    context = browser.new_context(java_script_enabled=False)
    try:
        plain = context.new_page()
        sign_in(plain, live_server, user)
        nav = plain.locator(_NAVIGATION)
        open_navigation = plain.get_by_role("button", name="Open navigation panel")

        plain.set_viewport_size(QA_VIEWPORTS[2])
        plain.goto(url)
        expect(
            nav.get_by_role("link", name="Cohorts"), "no JS 1920: no Cohorts link"
        ).to_be_visible()
        expect(
            nav.get_by_role("link", name="Learners"), "no JS 1920: no Learners link"
        ).to_be_visible()
        expect(nav.get_by_title("Org A"), "no JS 1920: no organisation").to_be_visible()
        expect(open_navigation, "no JS 1920: open button shown").to_be_hidden()
        without_script = nav.bounding_box()
        content = plain.locator("#interface-main").bounding_box()
        assert without_script is not None
        assert content is not None
        assert with_script is not None
        assert without_script["x"] == with_script["x"], (
            "scriptless navigation not in the scripted column's place at 1920px"
        )
        assert without_script["width"] == with_script["width"], (
            "scriptless navigation not the scripted column's width at 1920px"
        )
        assert content["x"] >= without_script["x"] + without_script["width"], (
            "content overlaps the scriptless navigation column at 1920px"
        )
        with named_failures("no JS 1920"):
            assert_no_horizontal_overflow(plain)

        plain.set_viewport_size(_PHONE)
        plain.goto(url)
        menu = plain.locator("details.side-panel-menu")
        expect(menu, "no JS phone: no Menu").to_be_visible()
        expect(menu, "no JS phone: Menu starts open").not_to_have_attribute("open", "")
        expect(menu.locator("summary"), "no JS phone: Menu label").to_have_text("Menu")
        expect(
            nav.get_by_role("link", name="Cohorts"), "no JS phone: links shown"
        ).to_be_hidden()
        expect(open_navigation, "no JS phone: open button shown").to_be_hidden()
        with named_failures("no JS phone, Menu closed"):
            assert_no_horizontal_overflow(plain)

        menu.locator("summary").click()
        expect(
            nav.get_by_role("link", name="Cohorts"), "no JS phone: Menu opens nothing"
        ).to_be_visible()
        expect(
            nav.get_by_title("Org A"), "no JS phone: no organisation"
        ).to_be_visible()
        expect(open_navigation, "no JS phone: open button shown").to_be_hidden()
        box = nav.bounding_box()
        content = plain.locator("#interface-main").bounding_box()
        assert box is not None
        assert content is not None
        assert box["y"] + box["height"] <= content["y"] + 1, (
            "scriptless navigation not above the content at 375px"
        )
        with named_failures("no JS phone, Menu open"):
            assert_no_horizontal_overflow(plain)
    finally:
        context.close()


def test_mobile_navigation_flow(
    browser: Browser,
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation_a = OrganisationFactory(name="Org A")
    organisation_b = OrganisationFactory(name="Org B")
    alpha = CohortFactory(organisation=organisation_a, name="Alpha Cohort")
    CohortFactory(organisation=organisation_b, name="Beta Cohort")
    course = CourseFactory(title="Algebra")
    CohortCourseRegistrationFactory(cohort=alpha, course=course)
    assign_object_role(educator_user, organisation_a, "organisation_admin")
    assign_object_role(educator_user, organisation_b, "organisation_admin")
    LearnerFactory(user=UserFactory(), organisation=organisation_a)
    learners_url = interface_url(live_server, organisation_a.slug, "learners")
    cohorts_url = interface_url(live_server, organisation_a.slug, "cohorts")
    other_cohorts_url = interface_url(live_server, organisation_b.slug, "cohorts")
    course_url = interface_url(live_server, organisation_a.slug, f"courses/{course.pk}")

    page.set_viewport_size(_PHONE)
    page.goto(learners_url)
    _assert_sheet_is_its_own_dialog_and_closes_on_escape(page)
    _assert_reduced_motion_drops_the_slide(page)
    _assert_section_link_loads_without_a_reload(page, learners_url, cohorts_url)
    _assert_switching_organisation_closes_the_sheet(
        page, cohorts_url, other_cohorts_url
    )
    _assert_widening_docks_the_open_sheet(page)
    _assert_create_cohort_sheet_fits_and_reopens_empty(page, cohorts_url)
    _assert_escape_reaches_the_dialog_over_a_docked_sidebar(page)
    _assert_dirty_dialog_asks_before_discarding(page, cohorts_url)
    _assert_first_tab_reaches_the_header(page, cohorts_url)
    page.emulate_media(reduced_motion="no-preference")
    _assert_short_page_footer_and_docked_sidebar(page, cohorts_url)
    _assert_a_reshown_sidebar_is_a_column(page)
    _assert_widening_during_the_close_docks(page)
    _assert_switcher_popover_opens_under_its_trigger(page, cohorts_url)
    _assert_a_sortable_table_keeps_the_sidebar(page, course_url)
    _assert_navigation_without_javascript(
        browser, live_server, page, educator_user, learners_url
    )

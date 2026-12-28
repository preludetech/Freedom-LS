"""Browser flows for managing cohorts and learners as an educator.

The Django test client coverage of the organisation switcher, the cohort
create and delete actions, the denial fragment and the learner quick view
lives in the sibling ``tests/`` modules. What only a browser shows is covered
here: keyboard operation, focus, the native ``#app-modal`` and ``#quick-view``
layers, htmx swaps replacing open dialogs, and layout at real widths.
"""

from __future__ import annotations

import re
from datetime import date

import pytest
from guardian.shortcuts import assign_perm
from playwright.sync_api import FloatRect, Locator, Page, Request, Response, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.learner_progress.utils import ensure_course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import (
    assign_object_role,
    deactivate_object_role,
)
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

from .helpers import BUTTON_HEIGHT, SMALLEST_CONTROL, interface_url, tab_to

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_LONG_NAME = "Balasubramaniamnathan" * 3
# Widths from 1280px up, where the quick view docks beside the page.
_DOCKED_WIDTHS = (1920, 1442, 1280)
_DESKTOP = {"width": 1440, "height": 900}
_PHONE = QA_VIEWPORTS[0]


def _box(locator: Locator) -> FloatRect:
    box = locator.bounding_box()
    assert box is not None
    return box


def _quick_view_trigger_edge(page: Page, name: str) -> float:
    box = _box(page.get_by_role("link", name=f"Quick view: {name}", exact=True))
    return box["x"] + box["width"]


def _assert_quick_view_triggers_line_up(page: Page) -> None:
    """Names of different lengths put every row's trigger at the same edge."""
    assert (
        abs(
            _quick_view_trigger_edge(page, "Al Lovelace")
            - _quick_view_trigger_edge(page, "Christopher Lovelace")
        )
        < 1
    )


def _open_drawer(page: Page, trigger: Locator) -> Locator:
    """Open the quick view from its trigger and wait for it to stop sliding in."""
    trigger.click()
    drawer = page.locator("#quick-view")
    expect(drawer).to_be_visible()
    # The slide-in transform transitions over 200ms; measuring before it
    # settles races the animation.
    expect(drawer).to_have_css("transform", "none")
    return drawer


def _broken_words(text: Locator) -> list[str]:
    """The words of ``text`` that the browser draws over more than one line."""
    broken: list[str] = text.evaluate(
        """element => {
            const node = [...element.childNodes].find(
                child => child.nodeType === Node.TEXT_NODE && child.data.trim()
            );
            return [...node.data.matchAll(/\\S+/g)].filter(word => {
                const range = document.createRange();
                range.setStart(node, word.index);
                range.setEnd(node, word.index + word[0].length);
                return range.getClientRects().length > 1;
            }).map(word => word[0]);
        }"""
    )
    return broken


def _create_learner(
    organisation: Organisation, first_name: str, last_name: str
) -> Learner:
    learner: Learner = LearnerFactory(
        organisation=organisation,
        user=UserFactory(first_name=first_name, last_name=last_name),
    )
    return learner


def _assert_organisation_switch_is_announced(
    page: Page, live_server: LiveServer, slug_a: str, slug_b: str
) -> None:
    """From A's cohorts list to its learners, then to B's from the keyboard."""
    # The live region sits outside #main-content, so an ordinary swap leaves
    # that very element in place for assistive technology to keep watching.
    announcer = page.locator("#scope-announcer")
    expect(announcer).to_have_count(1)
    page.locator('a[href$="/learners"]').click()
    expect(page).to_have_url(interface_url(live_server, slug_a, "learners"))
    expect(announcer).to_have_count(1)

    # Opening the switcher from the keyboard puts focus on the checked option.
    page.get_by_role("button", name="Switch organisation").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("menuitemradio", name="Org A")).to_be_focused()
    page.keyboard.press("Tab")
    org_b_option = page.get_by_role("menuitemradio", name="Org B")
    expect(org_b_option).to_be_focused()
    # A keyboard-focused option carries an outline, not only a background tint.
    outline = org_b_option.evaluate(
        "el => { const s = getComputedStyle(el);"
        " return {style: s.outlineStyle, width: parseFloat(s.outlineWidth)}; }"
    )
    assert outline["style"] != "none", "Org B option has no outline when focused"
    assert outline["width"] >= 2, "Org B option outline narrower than 2px"
    page.keyboard.press("Enter")
    expect(page).to_have_url(interface_url(live_server, slug_b, "learners"))
    # The same element, now carrying the new text: announced in place.
    expect(announcer).to_have_count(1)
    expect(announcer).to_have_text("Now viewing Org B")


def _create_cohort_from_the_dialog(page: Page, name: str) -> Cohort:
    page.get_by_role("link", name="Create cohort").click()
    modal = page.locator("#app-modal")
    modal.get_by_label("Name").fill(name)
    modal.get_by_role("button", name="Add", exact=True).click()
    expect(modal).to_be_hidden()
    cohort: Cohort = Cohort.objects.get(name=name)
    return cohort


def _assert_quick_view_takes_and_returns_keyboard_focus(page: Page) -> None:
    """Keyboard users must land inside the drawer and get back to where they were."""
    kai_trigger = page.locator("#learners-table").get_by_role(
        "link", name="Quick view: Kai Ngata"
    )
    expect(kai_trigger).to_be_visible()
    tab_to(page, kai_trigger)
    page.keyboard.press("Enter")
    drawer = page.locator("#quick-view")
    expect(drawer).to_be_visible()
    expect(
        drawer.locator(":focus"), "no focus inside the drawer opened by keyboard"
    ).to_have_count(1)
    page.keyboard.press("Escape")
    expect(drawer).to_be_hidden()
    expect(kai_trigger, "focus not returned to the trigger after Esc").to_be_focused()


def _assert_filter_controls_are_big_enough_to_touch(page: Page) -> None:
    """On the learners list at phone width. Leaves the filter dialog closed."""
    filter_button = page.get_by_role("button", name="Filter", exact=True)
    assert filter_button.evaluate(BUTTON_HEIGHT) < 40, (
        "375px: Filter button taller than its desktop look"
    )
    filter_button.click()
    dialog = page.get_by_role("dialog", name="Filter")
    expect(dialog, "375px: filter dialog did not open").to_be_visible()
    assert page.evaluate(SMALLEST_CONTROL) == [], (
        "375px: filter dialog has a small control"
    )
    page.keyboard.press("Escape")
    expect(dialog, "375px: filter dialog still open after Esc").to_be_hidden()


def _assert_phone_quick_view_leaves_the_page_usable(page: Page) -> None:
    """On a phone the quick view is a look, not a decision: it never blocks the
    page, so the list's search box takes a tap behind the sheet."""
    page.locator("#learners-table").get_by_role(
        "link", name="Quick view: Kai Ngata"
    ).click()
    drawer = page.locator("#quick-view")
    expect(drawer).to_be_visible()
    assert drawer.evaluate("dialog => dialog.matches(':modal')") is False, (
        "phone quick view is modal"
    )
    expect(page.locator("dialog:modal")).to_have_count(0)
    search = page.locator("#main-content input[type='search']").first
    search.click()
    expect(
        search, "search box did not take a tap behind the phone sheet"
    ).to_be_focused()
    expect(drawer).to_be_visible()
    drawer.get_by_role("button", name="Close").click()
    expect(drawer).to_be_hidden()


def _assert_quick_view_layers_under_menus(page: Page, ada_trigger: Locator) -> None:
    """Leaves the drawer closed."""
    drawer = _open_drawer(page, ada_trigger)
    expect(page.locator("#quick-view-subtitle")).to_have_text("ada@example.com")
    expect(page.locator("#quick-view-body")).to_contain_text("Year 9 Maths")
    expect(page.locator("#quick-view-body")).not_to_have_attribute("aria-busy", "true")
    title = page.locator("#quick-view-title")
    expect(title).to_have_text("Ada Lovelace")

    # The drawer's title is still the learner's name after a reopen.
    page.keyboard.press("Escape")
    expect(drawer).to_be_hidden()
    ada_trigger.click()
    expect(drawer).to_be_visible()
    expect(title).to_have_text("Ada Lovelace")

    # A dropdown opened over the drawer is its own layer: one Esc closes the
    # dropdown and leaves the drawer open, a second closes the drawer.
    switcher_button = page.get_by_role("button", name="Switch organisation")
    switcher_button.click()
    expect(switcher_button).to_have_attribute("aria-expanded", "true")
    page.keyboard.press("Escape")
    expect(switcher_button).to_have_attribute("aria-expanded", "false")
    # The close transition keeps the drawer on screen for a moment after
    # close() runs, so only the [open] attribute says whether it is still open.
    expect(drawer).to_have_attribute("open", "")
    page.keyboard.press("Escape")
    expect(drawer).not_to_have_attribute("open", "")


def _assert_only_the_shown_learners_event_refetches(
    page: Page, ada_trigger: Locator, ada_id: str
) -> None:
    """A learnerChanged event refetches the drawer only for the learner shown."""
    body = page.locator("#quick-view-body")
    ada_trigger.click()
    expect(page.locator("#quick-view")).to_have_attribute("open", "")
    expect(body).not_to_have_attribute("aria-busy", "true")
    fetched: list[str] = []

    def record_fetch(request: Request) -> None:
        if "__quick-view" in request.url:
            fetched.append(request.url)

    dispatch = (
        "(id) => document.body.dispatchEvent("
        "new CustomEvent('learnerChanged', {detail: {ids: [id]}}))"
    )
    page.on("request", record_fetch)
    page.evaluate(dispatch, "not-this-learner")
    # A refetch is in flight from the moment the event is handled, and htmx puts
    # its request class on <body> for it. Waiting that out matters: htmx holds
    # back a second request until the first has finished, so one for the other
    # learner would be counted as the one below.
    expect(page.locator("body")).not_to_have_class(re.compile(r"\bhtmx-request\b"))
    with page.expect_request(lambda request: "__quick-view" in request.url):
        page.evaluate(dispatch, ada_id)
    page.remove_listener("request", record_fetch)
    assert len(fetched) == 1, f"another learner's event refetched: {fetched}"


def _assert_course_names_stay_whole(
    page: Page, learners_url: str, ada_trigger: Locator, course_title: str
) -> None:
    """A course with a deadline keeps its name in whole words at every width."""
    for width in (375, 768, 1280):
        page.set_viewport_size({"width": width, "height": 900})
        page.goto(learners_url)
        row = _open_drawer(page, ada_trigger.first).get_by_test_id(
            "quick-view-registration"
        )
        expect(row.get_by_test_id("deadline-summary")).to_be_visible()
        broken = _broken_words(row.get_by_text(course_title, exact=True))
        assert broken == [], f"course name words broken at {width}px: {broken}"


def _assert_learners_list_fits_every_width(page: Page) -> None:
    """No horizontal scroll and aligned triggers, a long name included."""
    # The table and the card list both render the long name and one of them
    # is hidden at any width, so only the visible match counts; .first because
    # first and last name are the same string and a card shows it twice.
    long_name = (
        page.locator("#learners-table")
        .get_by_text(_LONG_NAME)
        .filter(visible=True)
        .first
    )
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        expect(long_name, f"{viewport['width']}px: long name not shown").to_be_visible()
        assert_no_horizontal_overflow(page)
        _assert_quick_view_triggers_line_up(page)


def _assert_cohorts_table_fits_a_tablet(page: Page) -> None:
    """The cohorts table fits its labelled region or the region scrolls, so no
    column is cut off."""
    page.set_viewport_size({"width": 768, "height": 1024})
    region = page.get_by_role("region", name="Cohorts")
    expect(region).to_be_visible()
    region_fits_or_scrolls = region.evaluate(
        "el => el.scrollWidth <= el.clientWidth ||"
        " getComputedStyle(el).overflowX === 'auto'"
    )
    assert region_fits_or_scrolls, "768px: the cohorts table is cut off"
    assert_no_horizontal_overflow(page)


def _assert_docked_quick_view_leaves_the_list_usable(page: Page) -> None:
    """Docked, the drawer starts below the header and the page makes room, so
    the list's actions and every table column stay reachable. The page's title
    and table do not move when the drawer opens or closes."""
    title = page.locator("#main-content h1")
    table = page.locator("#main-content table")
    for width in _DOCKED_WIDTHS:
        page.set_viewport_size({"width": width, "height": 900})
        at_rest = (_box(title)["x"], _box(table)["x"])

        drawer = _open_drawer(
            page, page.get_by_role("link", name="Quick view: Year 9 Maths")
        )
        expect(page.locator("dialog:modal")).to_have_count(0)
        drawer_box = _box(drawer)
        header_box = _box(page.locator("header.header"))
        create_button = page.get_by_role("link", name="Create cohort")
        create_box = _box(create_button)
        # The select-all checkbox widens the table past the room left of the
        # drawer, so the table scrolls inside its wrapper, which is what must
        # end before the drawer.
        table_box = _box(table.locator("xpath=.."))
        assert drawer_box["y"] >= header_box["y"] + header_box["height"] - 1, (
            f"{width}px: the drawer overlaps the header"
        )
        assert create_box["x"] + create_box["width"] <= drawer_box["x"], (
            f"{width}px: the drawer covers Create cohort"
        )
        assert table_box["x"] + table_box["width"] <= drawer_box["x"], (
            f"{width}px: the drawer covers the table"
        )
        assert (_box(title)["x"], _box(table)["x"]) == at_rest, (
            f"{width}px: the page moved when the drawer opened"
        )

        create_button.click()
        expect(page.locator("#app-modal")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#app-modal")).to_be_hidden()

        drawer.get_by_role("button", name="Close").click()
        expect(drawer).to_be_hidden()
        assert (_box(title)["x"], _box(table)["x"]) == at_rest, (
            f"{width}px: the page moved when the drawer closed"
        )


def _assert_drawer_follows_the_header_after_widening(
    page: Page, learners_url: str
) -> None:
    """The drawer's top offset must follow the header's height after the page
    widens from a phone without a reload, and the numbered pagination must wrap
    inside the narrowed card beside the docked drawer. Leaves it closed."""
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(learners_url)
    page.set_viewport_size({"width": 1400, "height": 900})
    drawer = _open_drawer(
        page, page.get_by_role("link", name=re.compile(r"^Quick view: Learner")).first
    )
    header_box = _box(page.locator("header.header"))
    assert _box(drawer)["y"] >= header_box["y"] + header_box["height"] - 1, (
        "widened from a phone: the drawer overlaps the header"
    )
    next_link = page.get_by_role("link", name="Next", exact=True)
    expect(next_link).to_be_visible()
    next_box = _box(next_link)
    assert next_box["x"] + next_box["width"] <= _box(drawer)["x"], (
        "widened from a phone: the drawer covers the Next link"
    )
    drawer.get_by_role("button", name="Close").click()
    expect(drawer).to_be_hidden()


def _assert_deleting_a_cohort_fails_no_request(
    page: Page, live_server: LiveServer, slug: str, cohort: Cohort
) -> None:
    """Delete from the settings tab: the page being left must not refetch panels
    for the cohort that no longer exists."""
    failed: list[str] = []

    def record_failure(response: Response) -> None:
        if response.status >= 400:
            failed.append(f"{response.status} {response.url}")

    page.goto(interface_url(live_server, slug, f"cohorts/{cohort.pk}/__tabs/settings"))
    page.on("response", record_failure)
    modal = page.locator("#app-modal")
    page.get_by_role("link", name="Delete", exact=True).click()
    # Scoped: the trigger with the same name sits behind the dialog.
    modal.get_by_role("button", name="Delete", exact=True).click()
    expect(modal).to_be_hidden()
    expect(page).to_have_url(interface_url(live_server, slug, "cohorts"))
    # The message waits for the page the delete leads to.
    expect(page.locator("#toast-region-polite [data-severity]")).to_have_count(1)
    expect(page.get_by_role("link", name="Year 9 Maths", exact=True)).to_be_visible()
    assert not Cohort.objects.filter(pk=cohort.pk).exists()
    page.remove_listener("response", record_failure)
    assert failed == [], "a request failed while deleting the cohort"


def _assert_a_lost_grant_refuses_the_create(
    page: Page,
    cohorts_url: str,
    educator_user: AbstractBaseUser,
    organisation: Organisation,
) -> None:
    """A grant deactivated while the create modal is open denies the submit."""
    modal = page.locator("#app-modal")
    page.goto(cohorts_url)
    page.get_by_role("link", name="Create cohort").click()
    modal.get_by_label("Name").fill("Should never exist")
    deactivate_object_role(educator_user, organisation, "organisation_admin")
    modal.get_by_role("button", name="Add", exact=True).click()
    heading = page.get_by_role(
        "heading", name="You can't use “Create cohort” here any more"
    )
    expect(heading).to_be_visible()
    expect(page.get_by_text("Your role doesn't allow it.")).to_be_visible()
    expect(modal.get_by_label("Name")).to_have_count(0)
    close_button = page.get_by_role("button", name="Close").last
    expect(close_button).to_be_visible()
    close_button.click()
    expect(heading).to_be_hidden()
    assert not Cohort.objects.filter(name="Should never exist").exists()


def _assert_a_cohort_leaving_scope_says_so(
    page: Page,
    settings_url: str,
    educator_user: AbstractBaseUser,
    organisation: Organisation,
    leaving: Cohort,
) -> None:
    """The delete dialog is open when the role that reaches the cohort goes."""
    page.goto(settings_url)
    page.get_by_role("link", name="Delete").first.click()
    dialog_delete = page.get_by_role("dialog").get_by_role("button", name="Delete")
    expect(dialog_delete).to_be_visible()
    deactivate_object_role(educator_user, organisation, "organisation_admin")
    dialog_delete.click()
    heading = page.get_by_role("heading", name="This is no longer available")
    expect(heading).to_be_visible()
    expect(page.get_by_text("Are you sure you want to delete")).to_be_hidden()
    close_button = page.get_by_role("button", name="Close").last
    expect(close_button).to_be_visible()
    close_button.click()
    expect(heading).to_be_hidden()
    assert Cohort.objects.filter(pk=leaving.pk).exists()


def test_educator_manages_cohorts_and_learners(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    page.set_viewport_size(_DESKTOP)
    organisation_a = OrganisationFactory(name="Org A")
    organisation_b = OrganisationFactory(name="Org B")
    CohortFactory(organisation=organisation_b, name="Org B Cohort")
    year_nine = CohortFactory(organisation=organisation_a, name="Year 9 Maths")
    assign_object_role(educator_user, organisation_a, "organisation_admin")
    assign_object_role(educator_user, organisation_b, "organisation_admin")
    ada = LearnerFactory(
        organisation=organisation_a,
        user=UserFactory(
            first_name="Ada", last_name="Lovelace", email="ada@example.com"
        ),
    )
    CohortMembershipFactory(learner=ada, cohort=year_nine)
    course = CourseFactory(title="Warehouse Safety Induction")
    ContentCollectionItemFactory(
        collection_object=course,
        child_object=TopicFactory(),
        due_date=date(2099, 3, 1),
    )
    registration = LearnerCourseRegistrationFactory(learner=ada, course=course)
    ensure_course_progress_record(ada, course, registration)
    for first_name in ("Al", "Christopher"):
        _create_learner(organisation_a, first_name, "Lovelace")
    _create_learner(organisation_a, "Kai", "Ngata")
    learners_url = interface_url(live_server, organisation_a.slug, "learners")
    cohorts_url = interface_url(live_server, organisation_a.slug, "cohorts")

    page.goto(cohorts_url)
    _assert_organisation_switch_is_announced(
        page, live_server, organisation_a.slug, organisation_b.slug
    )

    page.goto(cohorts_url)
    created = _create_cohort_from_the_dialog(page, "Old Name")
    assign_perm("freedom_ls_learner_management.change_cohort", educator_user, created)
    assign_perm("freedom_ls_learner_management.delete_cohort", educator_user, created)

    page.goto(learners_url)
    _assert_quick_view_triggers_line_up(page)
    _assert_quick_view_takes_and_returns_keyboard_focus(page)
    page.set_viewport_size(_PHONE)
    _assert_filter_controls_are_big_enough_to_touch(page)
    _assert_phone_quick_view_leaves_the_page_usable(page)
    page.set_viewport_size(_DESKTOP)

    page.goto(learners_url)
    ada_trigger = page.get_by_role("link", name="Quick view: Ada Lovelace", exact=True)
    _assert_quick_view_layers_under_menus(page, ada_trigger)
    _assert_only_the_shown_learners_event_refetches(page, ada_trigger, str(ada.pk))
    _assert_course_names_stay_whole(page, learners_url, ada_trigger, course.title)
    page.set_viewport_size(_DESKTOP)
    page.goto(learners_url)
    _open_drawer(page, ada_trigger)

    page.locator("#quick-view-open").click()
    expect(page).to_have_url(
        interface_url(live_server, organisation_a.slug, f"learners/{ada.pk}")
    )

    # A very long name and a second page of learners, made this late so that
    # Tab still reaches a learner's row within its limit in the steps above.
    _create_learner(organisation_a, _LONG_NAME, _LONG_NAME)
    LearnerFactory.create_batch(
        51, organisation=organisation_a, user__first_name="Learner"
    )
    page.goto(learners_url)
    _assert_learners_list_fits_every_width(page)
    page.goto(cohorts_url)
    _assert_cohorts_table_fits_a_tablet(page)
    _assert_docked_quick_view_leaves_the_list_usable(page)
    _assert_drawer_follows_the_header_after_widening(page, learners_url)
    page.set_viewport_size(_DESKTOP)

    _assert_deleting_a_cohort_fails_no_request(
        page, live_server, organisation_a.slug, created
    )

    # The cohort_viewer grant keeps the organisation reachable after the role goes.
    assign_object_role(educator_user, year_nine, "cohort_viewer")
    _assert_a_lost_grant_refuses_the_create(
        page, cohorts_url, educator_user, organisation_a
    )

    # This cohort carries no grant of its own, so it leaves with the role.
    assign_object_role(educator_user, organisation_a, "organisation_admin")
    leaving = CohortFactory(organisation=organisation_a, name="Leaving Scope")
    _assert_a_cohort_leaving_scope_says_so(
        page,
        interface_url(
            live_server, organisation_a.slug, f"cohorts/{leaving.pk}/__tabs/settings"
        ),
        educator_user,
        organisation_a,
        leaving,
    )

"""The organisation dashboard in a real browser, from no cohorts to learners
who need attention.

The figures load lazily and where things land is layout, neither of which the
Django test client runs.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Locator, Page, ViewportSize, expect
from pytest_django.fixtures import SettingsWrapper
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
)
from freedom_ls.learner_management.models import Cohort
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_no_horizontal_overflow,
)

from .helpers import interface_url, named_failures

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

# Every member of the cohort at the limit is flagged, which is enough rows for
# the Needs attention heading to be scrolled to. The other cohort is one over.
_REPORT_LIMIT = 8

#: How far apart two elements' vertical centres are. Both are read in one
#: layout, so a resize cannot land between the two readings.
_CENTRES_APART = """([first, second]) => {
    const middle = (el) => {
        const box = el.getBoundingClientRect();
        return box.top + box.height / 2;
    };
    return Math.abs(middle(first) - middle(second));
}"""

#: Whether the element is what a pointer lands on at its own centre, so nothing
#: sticky is drawn over it.
_IS_UNCOVERED = """(el) => {
    const box = el.getBoundingClientRect();
    const hit = document.elementFromPoint(box.left + box.width / 2, box.top + 2);
    return el === hit || el.contains(hit);
}"""


_HIT_AREA = """(link, icon) => {
    const box = link.getBoundingClientRect();
    const after = getComputedStyle(link, "::after");
    const height = after.content === "none" ? 0 : parseFloat(after.height) || 0;
    const x = box.left + box.width / 2;
    const centre = box.top + box.height / 2;
    // What a finger lands on 20px above and below the link's centre.
    const hit = (y) => document.elementFromPoint(x, y)?.closest("a") === link;
    return {
        height: Math.max(box.height, height),
        topHit: hit(centre - 20),
        bottomHit: hit(centre + 20),
        right: box.right,
        iconLeft: icon.getBoundingClientRect().left,
    };
}"""


def _assert_empty_dashboard(page: Page) -> None:
    expect(
        page.get_by_test_id("no-active-cohorts"),
        "empty dashboard: no message that there are no cohorts",
    ).to_be_visible()
    with named_failures("empty dashboard"):
        assert_canvas_holds_only_boxes(page)


def _create_the_first_cohort(
    page: Page, live_server: LiveServer, organisation: Organisation
) -> None:
    page.get_by_role("link", name="Create cohort").click()
    dialog = page.locator("#app-modal")
    dialog.get_by_label("Name").fill("First intake")
    dialog.get_by_role("button", name="Add", exact=True).click()

    expect(
        page.get_by_role("heading", level=1, name="First intake"),
        "first cohort: its page did not open",
    ).to_be_visible()
    cohort = Cohort.objects.get(organisation=organisation, name="First intake")
    expect(page, "first cohort: the address is not its page").to_have_url(
        interface_url(live_server, organisation.slug, f"cohorts/{cohort.pk}")
    )


def _flag_learners(organisation: Organisation) -> None:
    """A cohort at the report limit, every member of it needing attention, and
    a cohort one over the limit."""
    flagged = CohortFactory(organisation=organisation, name="Flagged Cohort")
    big = CohortFactory(organisation=organisation, name="Big Cohort")
    # A member is only flagged when the cohort gives them something to do.
    course = CourseFactory()
    course.items.create(child=TopicFactory(), order=0)
    for cohort in (flagged, big):
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
    CohortMembershipFactory(
        cohort=flagged,
        learner__user=UserFactory(first_name="Thandi", last_name="Mokoena"),
    )
    CohortMembershipFactory.create_batch(_REPORT_LIMIT - 1, cohort=flagged)
    CohortMembershipFactory.create_batch(_REPORT_LIMIT + 1, cohort=big)


def _assert_figures_load_without_overflow(page: Page, where: str) -> None:
    attention_tile = page.locator("dl", has_text="Learners needing attention")
    # The members of the cohort over the limit are not counted.
    expect(
        attention_tile.locator("dd").first,
        f"{where}: the attention tile's count",
    ).to_have_text(str(_REPORT_LIMIT))
    expect(
        page.get_by_role("link", name="Quick view: Thandi Mokoena", exact=True),
        f"{where}: no quick view for the flagged learner",
    ).to_be_visible()
    expect(
        page.get_by_role("link", name="Flagged Cohort").first,
        f"{where}: no link to the flagged cohort",
    ).to_be_visible()
    with named_failures(f"{where}: lazy figures"):
        assert_no_horizontal_overflow(page)


def _assert_over_limit_row_and_boxed_canvas(page: Page, where: str) -> None:
    """The over-limit cohort is a row of the progress list, its warning where
    the progress bar would be, and nothing sits on the canvas outside a box."""
    progress = page.get_by_role("region", name="Cohort progress")
    over_limit = progress.get_by_role("listitem").filter(has_text="Big Cohort")
    expect(over_limit, f"{where}: over-limit cohort's size").to_contain_text(
        f"{_REPORT_LIMIT + 1} learners"
    )
    expect(
        over_limit.locator("[data-over-limit]"),
        f"{where}: over-limit cohort has no warning",
    ).to_be_visible()
    expect(
        progress.get_by_text("Figures as of"),
        f"{where}: cohort progress has no figures date",
    ).to_be_visible()
    expect(
        page.get_by_role("region", name="Needs attention").get_by_text("Figures as of"),
        f"{where}: needs attention has no figures date",
    ).to_be_visible()
    with named_failures(f"{where}: canvas"):
        assert_canvas_holds_only_boxes(page)


def _centres_apart(first: Locator, second: Locator) -> float:
    apart: float = first.page.evaluate(
        _CENTRES_APART, [first.element_handle(), second.element_handle()]
    )
    return apart


def _flagged_learner_row(page: Page) -> Locator:
    link = page.get_by_role("link", name="Thandi Mokoena", exact=True)
    return page.locator("li", has=link).last


def _assert_avatar_and_quick_view_level_with_the_name(page: Page, where: str) -> None:
    """On a row with cohort detail under the name, the avatar and the quick
    view icon sit beside the name, not down the row or below its line."""
    attention = page.get_by_role("region", name="Needs attention")
    link = attention.get_by_role("link", name="Thandi Mokoena", exact=True)
    expect(link, f"{where}: no row for the flagged learner").to_be_visible()
    name = link.get_by_text("Thandi Mokoena", exact=True)
    avatar = _flagged_learner_row(page).locator("[class*='panel-avatar-']").first
    apart = _centres_apart(name, avatar)
    assert apart <= 6, f"{where}: avatar {apart}px off the name's line"
    icon = attention.get_by_label("Quick view: Thandi Mokoena")
    apart = _centres_apart(name, icon)
    assert apart <= 6, f"{where}: quick view icon {apart}px off the name's line"


def _assert_cohort_name_hit_area(page: Page) -> None:
    """On a phone a cohort name in a row is 44px to the touch, clear of its
    quick view icon. The course names beside it are inline text and exempt."""
    row = _flagged_learner_row(page)
    name_link = row.get_by_role("link", name="Flagged Cohort", exact=True)
    expect(name_link, "phone: no cohort name in the row").to_be_visible()
    # A hit test only answers for what is on screen.
    name_link.evaluate("el => el.scrollIntoView({block: 'center'})")
    icon = row.get_by_label("Quick view: Flagged Cohort")
    area = name_link.evaluate(_HIT_AREA, icon.element_handle())
    assert area["height"] >= 44, f"phone: cohort name too short to tap: {area}"
    assert area["topHit"], "phone: cohort name's hit area stops short above it"
    assert area["bottomHit"], "phone: cohort name's hit area stops short below it"
    assert area["right"] <= area["iconLeft"], (
        "phone: cohort name's hit area overlaps its quick view icon"
    )


def _assert_tile_leads_to_the_list(page: Page, viewport: ViewportSize) -> None:
    where = f"attention tile at {viewport['width']}px"
    page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
    page.get_by_role("link", name=f"{_REPORT_LIMIT} learners needing attention").click()
    heading = page.get_by_role("heading", name="Needs attention")
    expect(heading, f"{where}: the list was not scrolled to").to_be_in_viewport(ratio=1)
    assert heading.evaluate(_IS_UNCOVERED), f"{where}: the list's heading is covered"


def test_an_admin_reads_the_dashboard_from_empty_to_flagged_learners(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
    settings: SettingsWrapper,
) -> None:
    settings.REPORTS_MAX_LEARNERS = _REPORT_LIMIT
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Dashboard Org")
    assign_object_role(educator_user, organisation, "organisation_admin")
    dashboard_url = interface_url(live_server, organisation.slug, "dashboard")

    page.goto(dashboard_url)
    _assert_empty_dashboard(page)
    _create_the_first_cohort(page, live_server, organisation)

    _flag_learners(organisation)
    page.set_viewport_size(QA_VIEWPORTS[0])
    page.goto(dashboard_url)
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        where = f"{viewport['width']}px"
        _assert_figures_load_without_overflow(page, where)
        _assert_over_limit_row_and_boxed_canvas(page, where)
        _assert_avatar_and_quick_view_level_with_the_name(page, where)
        if viewport == QA_VIEWPORTS[0]:
            _assert_cohort_name_hit_area(page)

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        _assert_tile_leads_to_the_list(page, viewport)

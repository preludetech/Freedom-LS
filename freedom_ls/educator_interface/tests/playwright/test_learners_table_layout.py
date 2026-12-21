"""The educator tables with a Learner column in a real browser: a learner's
ordinary name and email show whole beside wide Cohorts and Courses cells, on
the Learners page, a cohort's Learners tab and a course's registrations."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, ViewportSize, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort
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

# The widths at which the table shows with room to spare, beside the QA ones.
TABLE_VIEWPORTS: tuple[ViewportSize, ...] = (
    {"width": 1024, "height": 800},
    {"width": 1280, "height": 800},
)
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


def _seed_learners(
    educator_user: User,
) -> tuple[Organisation, list[Cohort], list[Course]]:
    """An organisation-admin educator and six learners with ordinary two-word
    names and 30-character emails, each in two cohorts and registered for two
    courses with long titles, so the Cohorts and Courses cells are wide."""
    organisation: Organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    cohorts: list[Cohort] = [
        CohortFactory(organisation=organisation, name=n) for n in COHORT_NAMES
    ]
    courses: list[Course] = [CourseFactory(title=title) for title in COURSE_TITLES]
    for first_name, last_name in LEARNER_NAMES:
        user = UserFactory(
            first_name=first_name,
            last_name=last_name,
            email=f"{first_name.lower()}.{last_name.lower()}@mylearners.co.za",
        )
        learner = LearnerFactory(user=user, organisation=organisation)
        for cohort in cohorts:
            CohortMembershipFactory(learner=learner, cohort=cohort)
        for course in courses:
            LearnerCourseRegistrationFactory(learner=learner, course=course)
    return organisation, cohorts, courses


def _assert_learners_whole(
    page: Page, live_server: LiveServer, url: str, expected_rows: int
) -> None:
    """On every viewport, the page at `url` does not scroll sideways and no
    ordinary learner name or email is cut off, in the table or in the cards."""
    main = page.locator("#main-content")
    for viewport in (*QA_VIEWPORTS, *TABLE_VIEWPORTS):
        where = f"at {viewport['width']}x{viewport['height']}"
        page.set_viewport_size(viewport)
        page.goto(url)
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
        # A phone card spends its width on the checkbox, the open-page icon and
        # the quick-view trigger, so a 30-character email cannot fit and keeps
        # its ellipsis there. The name must still show whole.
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


@requires_tailwind_bundle
def test_learners_table_shows_every_name_and_email_whole(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    organisation, _cohorts, _courses = _seed_learners(educator_user)
    url = interface_url(live_server, organisation.slug, "learners")
    _assert_learners_whole(
        educator_logged_in_page, live_server, url, len(LEARNER_NAMES)
    )


@requires_tailwind_bundle
def test_cohort_learners_tab_shows_every_name_and_email_whole(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    organisation, cohorts, _courses = _seed_learners(educator_user)
    url = interface_url(
        live_server, organisation.slug, f"cohorts/{cohorts[0].pk}/__tabs/learners"
    )
    _assert_learners_whole(
        educator_logged_in_page, live_server, url, len(LEARNER_NAMES)
    )


@requires_tailwind_bundle
def test_course_registrations_show_every_name_and_email_whole(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    organisation, _cohorts, courses = _seed_learners(educator_user)
    url = interface_url(live_server, organisation.slug, f"courses/{courses[0].pk}")
    _assert_learners_whole(
        educator_logged_in_page, live_server, url, len(LEARNER_NAMES)
    )


def _assert_table_fits_its_scroll_container(page: Page, url: str) -> None:
    """At 1280x800 the Learner table is no wider than the box that scrolls it,
    and its last column ends inside the card's border."""
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(url)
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


@requires_tailwind_bundle
def test_learners_table_fits_its_scroll_container_at_1280(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    organisation, _cohorts, _courses = _seed_learners(educator_user)
    url = interface_url(live_server, organisation.slug, "learners")
    _assert_table_fits_its_scroll_container(educator_logged_in_page, url)


@requires_tailwind_bundle
def test_cohort_learners_table_fits_its_scroll_container_at_1280(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    """The Remove action of every row sits inside the card, not past its edge."""
    organisation, cohorts, _courses = _seed_learners(educator_user)
    url = interface_url(
        live_server, organisation.slug, f"cohorts/{cohorts[0].pk}/__tabs/learners"
    )
    _assert_table_fits_its_scroll_container(educator_logged_in_page, url)
    expect(
        educator_logged_in_page.get_by_role("columnheader", name="Cohorts")
    ).to_have_count(0)


@requires_tailwind_bundle
def test_the_sidebar_stays_below_the_header_at_the_bottom_of_a_long_page(
    live_server: LiveServer, educator_logged_in_page: Page, educator_user: User
) -> None:
    """Scrolled to the bottom of a long page, the footer pushed the docked
    sidebar up under the sticky header (its top at 35px against the header's
    77px bottom at 1280x800). It now keeps its top below the header."""
    organisation, cohorts, _courses = _seed_learners(educator_user)
    for index in range(30):
        learner = LearnerFactory(
            user=UserFactory(first_name="Extra", last_name=f"Learner{index:02d}"),
            organisation=organisation,
        )
        CohortMembershipFactory(learner=learner, cohort=cohorts[0])
    page = educator_logged_in_page
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(interface_url(live_server, organisation.slug, "learners"))
    sidebar = page.locator("dialog[data-shell-navigation]")
    expect(sidebar).to_be_visible()
    assert page.evaluate("document.documentElement.scrollHeight") > 1000, (
        "the page is too short to scroll its footer into view"
    )

    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    page.evaluate("() => new Promise(requestAnimationFrame)")

    header_box = page.locator("header.header").bounding_box()
    sidebar_box = sidebar.bounding_box()
    assert header_box is not None
    assert sidebar_box is not None
    header_bottom = header_box["y"] + header_box["height"]
    assert sidebar_box["y"] >= header_bottom - 0.5, (
        f"sidebar top {sidebar_box['y']}px is under the header's "
        f"{header_bottom}px bottom"
    )

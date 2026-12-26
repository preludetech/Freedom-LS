"""E2E Playwright flow for registering and deactivating from the Courses tabs
of a cohort and of a learner, and registering a cohort's first course from its
Overview.

The registration state changes and headers are covered by test_actions.py.
The flow proves what only a browser shows:

- a learner's tab row fades the edges that have tabs past them on a phone,
  and none on a desktop;
- the row appears and flips badge after the page navigates, the tab count
  follows, and the Register dialog offers the course again;
- a cohort's first course appears on its Overview with no full reload;
- reactivating from a learner's Courses tab leaves focus on the page.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.factories import (
    CohortFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import LearnerCourseRegistration
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.playwright_helpers import QA_VIEWPORTS

from .helpers import assert_tab_row_fades_its_edges, interface_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_DESKTOP = {"width": 1440, "height": 900}


def _assert_registering_and_deactivating_from_the_cohort_tab(
    page: Page, courses_url: str
) -> None:
    page.goto(courses_url)
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")

    main.get_by_role("link", name="Register for a course", exact=True).first.click()
    expect(modal.get_by_role("heading"), "cohort tab: wrong title").to_have_text(
        "Register Evening group for a course?"
    )
    modal.get_by_label("Course").select_option(label="Algebra")
    # Choosing a course re-renders the dialog so its title names the course.
    expect(
        modal.get_by_role("heading"), "cohort tab: title does not name the course"
    ).to_have_text("Register Evening group for Algebra?")
    modal.get_by_role("button", name="Register", exact=True).click()

    expect(modal, "cohort tab register: dialog still open").to_be_hidden()
    row = main.get_by_role("row").filter(has_text="Algebra")
    expect(
        row.get_by_text("Active", exact=True), "cohort tab register: no Active row"
    ).to_be_visible()
    expect(
        page.get_by_role("link", name="Courses 1", exact=True),
        "cohort tab register: tab count not 1",
    ).to_be_visible()

    row.get_by_role("link", name="Deactivate the Algebra registration").click()
    modal.get_by_role("button", name="Deactivate", exact=True).click()

    expect(modal, "cohort tab deactivate: dialog still open").to_be_hidden()
    expect(
        row.get_by_text("Inactive", exact=True),
        "cohort tab deactivate: no Inactive badge",
    ).to_be_visible()
    expect(
        page.get_by_role("link", name="Courses 0", exact=True),
        "cohort tab deactivate: tab count not 0",
    ).to_be_visible()
    main.get_by_role("link", name="Register for a course", exact=True).first.click()
    expect(
        modal.get_by_label("Course").locator("option", has_text="Algebra"),
        "cohort tab: deactivated course not offered again",
    ).to_have_count(1)


def _assert_registering_a_first_course_from_the_cohort_overview(
    page: Page, overview_url: str
) -> None:
    page.goto(overview_url)
    modal = page.locator("#app-modal")
    panel = page.locator("section[data-panel='completion']")
    page.evaluate("window.__noReload = true")

    panel.get_by_role("link", name="Register for a course").click()
    modal.get_by_label("Course").select_option(label="Algebra")
    modal.get_by_role("button", name="Register", exact=True).click()

    expect(modal, "first course: dialog still open").to_be_hidden()
    expect(
        panel.get_by_text("Algebra", exact=True), "first course: course not shown"
    ).to_be_visible()
    expect(
        panel.get_by_role("link", name="Register for a course"),
        "first course: empty state kept",
    ).to_have_count(0)
    assert page.evaluate("window.__noReload") is True, (
        "first course: the page reloaded in full"
    )


def _assert_deactivating_on_the_course_page(
    page: Page, courses_url: str, registration: LearnerCourseRegistration
) -> None:
    page.goto(courses_url)
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")

    main.get_by_role("row").filter(has_text="Algebra").get_by_role(
        "link", name="Algebra", exact=True
    ).click()
    panel = main.locator("section[data-panel='registration']")
    panel.get_by_role("link", name="Deactivate", exact=True).click()
    modal.get_by_role("button", name="Deactivate", exact=True).click()

    expect(modal, "course page deactivate: dialog still open").to_be_hidden()
    expect(
        panel.get_by_role("link", name="Reactivate", exact=True),
        "course page deactivate: Reactivate not offered",
    ).to_be_visible()
    expect(
        main.locator("section[data-panel='figures']").get_by_text(
            "Inactive", exact=True
        ),
        "course page deactivate: figures not marked Inactive",
    ).to_be_visible()
    registration.refresh_from_db()
    assert registration.is_active is False, "course page deactivate: still active"


def _focus_is_on_the_page(page: Page) -> bool:
    return bool(
        page.evaluate(
            "document.activeElement !== null && document.activeElement !== document.body"
        )
    )


def _assert_reactivating_from_the_learner_tab_keeps_focus(
    page: Page, courses_url: str, registration: LearnerCourseRegistration
) -> None:
    """The confirm fires two events and the Courses panel refreshes on both;
    the row re-renders its own triggers, so focus has to be recovered for that
    swap."""
    page.goto(courses_url)
    modal = page.locator("#app-modal")
    row = page.locator("#main-content").get_by_role("row").filter(has_text="Algebra")
    expect(
        row.get_by_text("Inactive", exact=True), "learner tab: row not Inactive"
    ).to_be_visible()

    row.get_by_role("link", name="Reactivate Algebra", exact=True).click()
    modal.get_by_role("button", name="Reactivate", exact=True).click()

    expect(modal, "learner tab reactivate: dialog still open").to_be_hidden()
    expect(
        row.get_by_text("Inactive", exact=True),
        "learner tab reactivate: row still Inactive",
    ).to_have_count(0)
    assert _focus_is_on_the_page(page), "focus dropped to <body> after reactivating"
    registration.refresh_from_db()
    assert registration.is_active is True, "learner tab reactivate: not active"


def test_staff_manage_registrations_from_the_courses_tabs(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    cohort_without_courses = CohortFactory(
        organisation=organisation, name="Morning group"
    )
    learner = LearnerFactory(organisation=organisation)
    registration = LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Algebra")
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)

    def url(path: str) -> str:
        return interface_url(live_server, organisation.slug, path)

    page.set_viewport_size(QA_VIEWPORTS[0])
    page.goto(url(f"learners/{learner.pk}"))
    assert_tab_row_fades_its_edges(page, ("History",))

    page.set_viewport_size(_DESKTOP)
    _assert_registering_and_deactivating_from_the_cohort_tab(
        page, url(f"cohorts/{cohort.pk}/__tabs/courses")
    )
    _assert_registering_a_first_course_from_the_cohort_overview(
        page, url(f"cohorts/{cohort_without_courses.pk}")
    )
    learner_courses_url = url(f"learners/{learner.pk}/__tabs/courses")
    _assert_deactivating_on_the_course_page(page, learner_courses_url, registration)
    _assert_reactivating_from_the_learner_tab_keeps_focus(
        page, learner_courses_url, registration
    )

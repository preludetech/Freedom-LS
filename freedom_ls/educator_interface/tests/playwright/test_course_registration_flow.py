"""E2E Playwright flow for registering and deactivating from a course's
Overview tab.

Which registrations change, and the headers and audit entries that follow,
are covered by tests/panels/course/test_actions.py. The flow proves what only
a browser shows:

- registering, deactivating and reactivating cohorts and learners updates the
  page in place, with no full reload;
- with JavaScript off the deactivate dialog still refuses a long reason,
  cancels and confirms back to the sorted table, and says when someone else
  has already deactivated the registration.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Browser, Page, StorageState, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.audit_log.models import REASON_LENGTH
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.factories import (
    CohortFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import LearnerCourseRegistration
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

from .helpers import interface_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def _assert_registering_a_cohort_adds_it(page: Page) -> None:
    modal = page.locator("#app-modal")
    panel = page.locator("section[data-panel='cohorts']")
    row = panel.get_by_role("row").filter(has_text="Cohort A")

    # The empty table offers the action too, under its message.
    panel.locator("[data-table-region]").get_by_role(
        "link", name="Register", exact=True
    ).click()
    modal.get_by_label("Cohort").select_option(label="Cohort A")
    modal.get_by_role("button", name="Register", exact=True).click()

    expect(modal, "register cohort: dialog still open").to_be_hidden()
    expect(
        row.get_by_role("link", name="Deactivate Cohort A"),
        "register cohort: no row to deactivate",
    ).to_be_visible()


def _assert_deactivating_the_cohort_marks_its_row(page: Page) -> None:
    modal = page.locator("#app-modal")
    panel = page.locator("section[data-panel='cohorts']")
    row = panel.get_by_role("row").filter(has_text="Cohort A")

    row.get_by_role("link", name="Deactivate Cohort A").click()
    modal.get_by_label("Reason").fill("Course retired")
    modal.get_by_role("button", name="Deactivate", exact=True).click()

    expect(modal, "deactivate cohort: dialog still open").to_be_hidden()
    expect(
        row.get_by_text("Inactive", exact=True), "deactivate cohort: no Inactive badge"
    ).to_be_visible()
    expect(
        row.get_by_role("link", name="Deactivate Cohort A"),
        "deactivate cohort: Deactivate still offered",
    ).to_have_count(0)


def _assert_registering_the_cohort_again_reuses_its_row(page: Page) -> None:
    modal = page.locator("#app-modal")
    panel = page.locator("section[data-panel='cohorts']")
    row = panel.get_by_role("row").filter(has_text="Cohort A")

    panel.get_by_role("link", name="Register", exact=True).first.click()
    modal.get_by_label("Cohort").select_option(label="Cohort A")
    modal.get_by_role("button", name="Register", exact=True).click()

    expect(modal, "register again: dialog still open").to_be_hidden()
    expect(row, "register again: not exactly one row").to_have_count(1)
    expect(
        row.get_by_role("link", name="Deactivate Cohort A"),
        "register again: Deactivate not back",
    ).to_be_visible()


def _assert_registering_a_learner_adds_them(page: Page, name: str) -> None:
    modal = page.locator("#app-modal")
    panel = page.locator("section[data-panel='learners']")
    row = panel.get_by_role("row").filter(has_text=name)

    panel.get_by_role("link", name="Register", exact=True).first.click()
    modal.get_by_label("Learner").select_option(label=name)
    modal.get_by_role("button", name="Register", exact=True).click()

    expect(modal, "register learner: dialog still open").to_be_hidden()
    expect(
        row.get_by_role("link", name=f"Deactivate {name}"),
        "register learner: no row to deactivate",
    ).to_be_visible()


def _assert_learner_deactivates_and_reactivates(page: Page, name: str) -> None:
    modal = page.locator("#app-modal")
    panel = page.locator("section[data-panel='learners']")
    row = panel.get_by_role("row").filter(has_text=name)

    row.get_by_role("link", name=f"Deactivate {name}").click()
    modal.get_by_label("Reason").fill("Left the programme")
    modal.get_by_role("button", name="Deactivate", exact=True).click()

    expect(modal, "deactivate learner: dialog still open").to_be_hidden()
    expect(
        row.get_by_role("link", name=f"Reactivate {name}"),
        "deactivate learner: Reactivate not offered",
    ).to_be_visible()
    expect(
        row.get_by_role("link", name=f"Deactivate {name}"),
        "deactivate learner: Deactivate still offered",
    ).to_have_count(0)

    row.get_by_role("link", name=f"Reactivate {name}").click()
    modal.get_by_role("button", name="Reactivate", exact=True).click()

    expect(modal, "reactivate learner: dialog still open").to_be_hidden()
    expect(
        row.get_by_role("link", name=f"Deactivate {name}"),
        "reactivate learner: Deactivate not back",
    ).to_be_visible()


def _assert_deactivating_works_with_javascript_off(
    browser: Browser,
    storage_state: StorageState,
    course_url: str,
    ada: LearnerCourseRegistration,
    bea: LearnerCourseRegistration,
) -> None:
    context = browser.new_context(
        java_script_enabled=False,
        storage_state=storage_state,
        viewport={"width": 1280, "height": 1400},
    )
    page = context.new_page()
    page.goto(course_url)
    learners = page.locator("section[data-panel='learners']")
    # Sorting puts the table's state in the URL, which the dialog's return
    # link must carry back.
    learners.get_by_role("link", name="Learner", exact=True).first.click()
    sorted_url = page.url
    assert "sort" in sorted_url, "no JavaScript: sorting left the URL unchanged"
    dialog = page.get_by_role(
        "dialog", name="Deactivate Ada Test's registration for Algebra?"
    )

    learners.get_by_role("link", name="Deactivate Ada Test").first.click()
    expect(dialog, "no JavaScript: dialog did not open").to_be_visible()
    dialog.get_by_label("Reason").evaluate(
        "(field, value) => { field.removeAttribute('maxlength'); field.value = value; }",
        "x" * (REASON_LENGTH + 1),
    )
    dialog.get_by_role("button", name="Deactivate", exact=True).click()

    expect(dialog, "no JavaScript: long reason closed the dialog").to_be_visible()
    expect(
        dialog.locator("[data-error-summary]"),
        "no JavaScript: long reason shows no error",
    ).to_be_visible()
    expect(
        learners.get_by_text("Ada Test").first,
        "no JavaScript: table gone behind the refused dialog",
    ).to_be_visible()
    dialog.get_by_role("link", name="Cancel").click()

    expect(dialog, "no JavaScript: Cancel left the dialog").to_have_count(0)
    assert page.url == sorted_url, "no JavaScript: Cancel lost the sort"
    ada.refresh_from_db()
    assert ada.is_active is True, "no JavaScript: Cancel deactivated Ada"

    learners.get_by_role("link", name="Deactivate Bea Test").first.click()
    page.get_by_role(
        "dialog", name="Deactivate Bea Test's registration for Algebra?"
    ).get_by_role("button", name="Deactivate", exact=True).click()

    expect(
        page.locator("#app-modal[open]"),
        "no JavaScript: dialog open after deactivating Bea",
    ).to_have_count(0)
    assert page.url == sorted_url, "no JavaScript: deactivating lost the sort"
    bea.refresh_from_db()
    assert bea.is_active is False, "no JavaScript: Bea still active"
    expect(
        learners.get_by_text("Inactive", exact=True).first,
        "no JavaScript: no Inactive badge for Bea",
    ).to_be_visible()

    # Another educator deactivates Ada's registration while this dialog is open.
    learners.get_by_role("link", name="Deactivate Ada Test").first.click()
    expect(dialog, "stale dialog: did not open").to_be_visible()
    LearnerCourseRegistration.objects.filter(pk=ada.pk).update(is_active=False)
    dialog.get_by_role("button", name="Deactivate", exact=True).click()

    refusal = page.get_by_role("dialog", name="Registration already deactivated")
    expect(refusal, "stale dialog: no refusal").to_be_visible()
    expect(refusal, "stale dialog: refusal does not say so").to_contain_text(
        "nothing was changed"
    )
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        expect(refusal, f"refusal not visible at {viewport['width']}px").to_be_visible()
        assert_no_horizontal_overflow(page)
    context.close()


def test_staff_manage_registrations_from_the_course_overview(
    live_server: LiveServer,
    browser: Browser,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    course = CourseFactory(title="Algebra")
    CohortFactory(organisation=organisation, name="Cohort A")
    ada = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Test"
    )
    bea_registration = LearnerCourseRegistrationFactory(
        course=course,
        learner=LearnerFactory(
            organisation=organisation,
            user__first_name="Bea",
            user__last_name="Test",
        ),
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    course_url = interface_url(live_server, organisation.slug, f"courses/{course.pk}")
    page.goto(course_url)
    page.evaluate("window.__noReload = true")

    _assert_registering_a_cohort_adds_it(page)
    _assert_deactivating_the_cohort_marks_its_row(page)
    _assert_registering_the_cohort_again_reuses_its_row(page)
    _assert_registering_a_learner_adds_them(page, ada.user.display_name)
    _assert_learner_deactivates_and_reactivates(page, ada.user.display_name)
    assert page.evaluate("window.__noReload") is True, "the page reloaded in full"

    _assert_deactivating_works_with_javascript_off(
        browser,
        page.context.storage_state(),
        course_url,
        LearnerCourseRegistration.objects.get(learner=ada, course=course),
        bea_registration,
    )

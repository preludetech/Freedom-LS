"""E2E Playwright test for registering a cohort for a course and deactivating
it again from the cohort's Courses tab.

The registration state changes and headers are covered by test_actions.py.
What only a browser shows is the row appearing and flipping badge after the
page navigates, the tab count following, and the Register dialog offering the
course again.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Browser, Page, expect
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


def test_registering_then_unregistering_a_cohort_from_the_courses_tab(
    live_server,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    CourseFactory(title="Algebra")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(
            live_server, organisation.slug, f"cohorts/{cohort.pk}/__tabs/courses"
        )
    )
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")

    main.get_by_role("link", name="Register for a course", exact=True).click()
    expect(modal.get_by_role("heading")).to_have_text(
        "Register Evening group for a course?"
    )
    modal.get_by_label("Course").select_option(label="Algebra")
    # Choosing a course re-renders the dialog so its title names the course.
    expect(modal.get_by_role("heading")).to_have_text(
        "Register Evening group for Algebra?"
    )
    modal.get_by_role("button", name="Register", exact=True).click()

    expect(modal).to_be_hidden()
    row = main.get_by_role("row").filter(has_text="Algebra")
    expect(row.get_by_text("Active", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="Courses 1", exact=True)).to_be_visible()

    row.get_by_role("link", name="Deactivate the Algebra registration").click()
    modal.get_by_role("button", name="Deactivate", exact=True).click()

    expect(modal).to_be_hidden()
    expect(row.get_by_text("Inactive", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="Courses 0", exact=True)).to_be_visible()
    main.get_by_role("link", name="Register for a course", exact=True).click()
    expect(
        modal.get_by_label("Course").locator("option", has_text="Algebra")
    ).to_have_count(1)


def test_deactivating_on_the_course_page_then_reactivating_from_the_courses_tab(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(organisation=organisation)
    registration = LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Algebra")
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.set_viewport_size({"width": 1440, "height": 900})
    courses_url = interface_url(
        live_server, organisation.slug, f"learners/{learner.pk}/__tabs/courses"
    )
    page.goto(courses_url)
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")
    row = main.get_by_role("row").filter(has_text="Algebra")

    row.get_by_role("link", name="Algebra", exact=True).click()
    panel = main.locator("section[data-panel='registration']")
    panel.get_by_role("link", name="Deactivate", exact=True).click()
    modal.get_by_role("button", name="Deactivate", exact=True).click()

    expect(modal).to_be_hidden()
    expect(panel.get_by_role("link", name="Reactivate", exact=True)).to_be_visible()
    expect(
        main.locator("section[data-panel='figures']").get_by_text(
            "Inactive", exact=True
        )
    ).to_be_visible()
    registration.refresh_from_db()
    assert registration.is_active is False

    page.goto(courses_url)
    expect(row.get_by_text("Inactive", exact=True)).to_be_visible()

    row.get_by_role("link", name="Reactivate Algebra", exact=True).click()
    modal.get_by_role("button", name="Reactivate", exact=True).click()

    expect(modal).to_be_hidden()
    expect(row.get_by_text("Inactive", exact=True)).to_have_count(0)
    registration.refresh_from_db()
    assert registration.is_active is True


def test_deactivating_a_learner_registration_with_javascript_off(
    live_server: LiveServer,
    browser: Browser,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    organisation = OrganisationFactory(name="Org A")
    course = CourseFactory(title="Algebra")
    first, second = (
        LearnerCourseRegistrationFactory(
            course=course,
            learner=LearnerFactory(
                organisation=organisation,
                user__first_name=name,
                user__last_name="Test",
            ),
        )
        for name in ("Ada", "Bea")
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    context = browser.new_context(
        java_script_enabled=False,
        storage_state=educator_logged_in_page.context.storage_state(),
        viewport={"width": 1280, "height": 1400},
    )
    page = context.new_page()
    page.goto(interface_url(live_server, organisation.slug, f"courses/{course.pk}"))
    learners = page.locator("section[data-panel='learners']")
    # Sorting puts the table's state in the URL, which the dialog's return
    # link must carry back.
    learners.get_by_role("link", name="Learner", exact=True).first.click()
    sorted_url = page.url
    assert "sort" in sorted_url
    dialog = page.get_by_role(
        "dialog", name="Deactivate Ada Test's registration for Algebra?"
    )
    row_link = learners.get_by_role("link", name="Deactivate Ada Test")

    row_link.first.click()
    expect(dialog).to_be_visible()
    dialog.get_by_label("Reason").evaluate(
        "(field, value) => { field.removeAttribute('maxlength'); field.value = value; }",
        "x" * (REASON_LENGTH + 1),
    )
    dialog.get_by_role("button", name="Deactivate", exact=True).click()

    expect(dialog).to_be_visible()
    expect(dialog.locator(".errorlist, [role='alert']").first).to_be_visible()
    expect(learners.get_by_text("Ada Test").first).to_be_visible()
    dialog.get_by_role("link", name="Cancel").click()

    expect(dialog).to_have_count(0)
    assert page.url == sorted_url
    first.refresh_from_db()
    assert first.is_active is True

    learners.get_by_role("link", name="Deactivate Bea Test").first.click()
    page.get_by_role(
        "dialog", name="Deactivate Bea Test's registration for Algebra?"
    ).get_by_role("button", name="Deactivate", exact=True).click()

    expect(page.locator("#app-modal[open]")).to_have_count(0)
    assert page.url == sorted_url
    second.refresh_from_db()
    assert second.is_active is False
    expect(learners.get_by_text("Inactive", exact=True).first).to_be_visible()

    # Another educator deactivates Ada's registration while this dialog is open.
    learners.get_by_role("link", name="Deactivate Ada Test").first.click()
    stale = page.get_by_role(
        "dialog", name="Deactivate Ada Test's registration for Algebra?"
    )
    expect(stale).to_be_visible()
    LearnerCourseRegistration.objects.filter(pk=first.pk).update(is_active=False)
    stale.get_by_role("button", name="Deactivate", exact=True).click()

    refusal = page.get_by_role("dialog", name="Registration already deactivated")
    expect(refusal).to_be_visible()
    expect(refusal).to_contain_text("nothing was changed")
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)
    context.close()

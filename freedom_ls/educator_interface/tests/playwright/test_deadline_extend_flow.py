"""Staff extend a learner's time limit from the learner course page and the new deadline
shows, with no horizontal overflow at any viewport with the dialog open. Extending from
the panel's header leaves focus on the header button once the panel has refreshed."""

from __future__ import annotations

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

from .helpers import interface_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def test_staff_extend_the_time_limit_by_five_days(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
    )
    course = CourseFactory(time_limit_days=30)
    LearnerCourseRegistrationFactory(learner=learner, course=course)
    EmailAddress.objects.create(
        user=learner.user, email=learner.user.email, verified=True, primary=True
    )
    record = CourseProgress.objects.get(learner=learner, course=course)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(live_server, organisation.slug, f"learner-courses/{record.pk}")
    )
    modal = page.locator("#app-modal")
    deadlines = page.locator("#learner_course_deadlines-table")
    due_before = deadlines.locator("tbody tr").first.locator("td").nth(1).inner_text()

    deadlines.get_by_role("link", name="Extend deadline for Time limit").click()
    expect(modal.get_by_role("heading", name="Extend deadline")).to_be_visible()
    modal.get_by_label("Days to add").fill("5")
    expect(modal.get_by_test_id("extend-preview")).to_contain_text("After:")
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)
    modal.get_by_role("button", name="Extend deadline").click()
    expect(modal).to_be_hidden()

    due_after = deadlines.locator("tbody tr").first.locator("td").nth(1)
    expect(due_after).not_to_have_text(due_before)
    expect(
        page.locator("#learner_course_extensions-table").get_by_role(
            "cell", name="5 days", exact=True
        )
    ).to_be_visible()

    header_trigger = page.locator(
        "#learner_course_deadlines-table-actions"
    ).get_by_role("link", name="Extend deadline")
    header_trigger.evaluate("(link) => link.setAttribute('data-before-refresh', '')")
    header_trigger.click()
    modal.get_by_label("Days to add").fill("2")
    modal.get_by_role("button", name="Extend deadline").click()
    expect(modal).to_be_hidden()
    expect(
        page.locator("[data-before-refresh]"), "the refresh replaces the header button"
    ).to_have_count(0)
    expect(header_trigger, "focus returns to the new header button").to_be_focused()

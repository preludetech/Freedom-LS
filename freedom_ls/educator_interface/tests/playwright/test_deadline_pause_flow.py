"""Staff pause a learner's course from the learner course page, the page then reads
"Paused since", and they resume it, with no horizontal overflow at any viewport with
the dialog open."""

from __future__ import annotations

from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser
from django.utils import timezone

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


def test_staff_pause_with_a_planned_resume_then_resume(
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
    course = CourseFactory()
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
    panel = page.locator("section[data-panel='pause']")
    expect(panel.get_by_text("This course is not paused.")).to_be_visible()

    panel.get_by_role("button", name="Pause course").click()
    expect(modal.get_by_role("heading", name="Pause course")).to_be_visible()
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)
    resume_on = timezone.now().date() + timedelta(days=7)
    modal.get_by_label("Resume on", exact=False).fill(resume_on.isoformat())
    modal.get_by_label("Reason").fill("Away on leave.")
    modal.get_by_role("button", name="Pause course").click()
    expect(modal).to_be_hidden()

    expect(panel.get_by_text("Paused since")).to_be_visible()
    expect(panel.get_by_text("Resumes")).to_be_visible()
    expect(panel.get_by_role("button", name="Pause course")).to_have_count(0)

    panel.get_by_role("button", name="Resume course").click()
    expect(modal.get_by_role("heading", name="Resume course")).to_be_visible()
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)
    modal.get_by_role("button", name="Resume course").click()
    expect(modal).to_be_hidden()

    expect(panel.get_by_text("This course is not paused.")).to_be_visible()

"""Staff extend a learner's time limit, then revoke the extension from the learner course
page. The row stays and is marked revoked, with no horizontal overflow at any viewport with
the dialog open."""

from __future__ import annotations

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.deadlines.actions import extend_deadline
from freedom_ls.deadlines.models import ExtensionTarget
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


def test_staff_revoke_an_extension_and_the_row_is_marked_revoked(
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
    extend_deadline(
        record,
        actor=None,
        target_kind=ExtensionTarget.TIME_LIMIT,
        days=5,
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(live_server, organisation.slug, f"learner-courses/{record.pk}")
    )
    modal = page.locator("#app-modal")
    extensions = page.locator("#learner_course_extensions-table")

    extensions.get_by_role(
        "button", name="Revoke 5 days extension on Time limit"
    ).first.click()
    expect(modal.get_by_test_id("revoke-preview")).to_contain_text("After:")
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)
    modal.get_by_role("button", name="Revoke", exact=True).click()
    expect(modal).to_be_hidden()

    expect(extensions.get_by_text("Revoked", exact=True).first).to_be_visible()
    expect(extensions.get_by_role("button", name="Revoke 5 days")).to_have_count(0)

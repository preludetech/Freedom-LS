"""Staff edit a cohort's deadlines. Each row shows only the inputs its option reads, what
was left in a hidden input does not stop the save, and there is no horizontal overflow at
any viewport with the dialog open."""

from __future__ import annotations

from datetime import date

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.deadlines.models import CohortDeadlineOverride, DeadlineKind
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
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


def test_staff_save_cohort_deadlines_after_changing_their_minds(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    cohort = CohortFactory(organisation=organisation)
    course = CourseFactory(title="Algebra", time_limit_days=30)
    for order, title in enumerate(["Lift", "Shift"]):
        ContentCollectionItemFactory(
            collection_object=course,
            child_object=TopicFactory(title=title),
            order=order,
            due_date=date(2026, 3, 20),
        )
    CohortCourseRegistrationFactory(cohort=cohort, course=course)
    CohortMembershipFactory(
        cohort=cohort, learner=LearnerFactory(organisation=organisation)
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(
            live_server, organisation.slug, f"cohorts/{cohort.pk}/__tabs/courses"
        )
    )
    modal = page.locator("#app-modal")
    page.get_by_role("link", name="Edit deadlines for the Algebra registration").click()
    rows = modal.get_by_test_id("cohort-deadline-row")
    lift = rows.filter(has_text="Lift")
    shift = rows.filter(has_text="Shift")
    lift_date = lift.locator("input[type=date]")
    lift_time = lift.locator("input[type=time]")
    lift_days = lift.get_by_role("spinbutton")
    shift_date = shift.locator("input[type=date]")
    shift_days = shift.get_by_role("spinbutton")
    for hidden in (lift_date, lift_time, lift_days, shift_date, shift_days):
        expect(hidden).to_be_hidden()

    lift.get_by_role("radio", name="Fixed date").check()
    expect(lift_date).to_be_visible()
    expect(lift_time).to_be_visible()
    expect(lift_days).to_be_hidden()
    expect(shift_date).to_be_hidden()
    lift_date.focus()
    lift_date.press("1")
    assert lift_date.evaluate("(input) => input.validity.badInput")

    shift.get_by_role("radio", name="Days after registration").check()
    expect(shift_days).to_be_visible()
    expect(shift_date).to_be_hidden()
    expect(lift_date).to_be_visible()
    shift_days.fill("-5")

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)

    lift.get_by_role("radio", name="No deadline").check()
    expect(lift_date).to_be_hidden()
    expect(lift_time).to_be_hidden()
    shift.get_by_role("radio", name="Inherit").check()
    expect(shift_days).to_be_hidden()
    modal.get_by_role("button", name="Save deadlines").click()

    expect(modal).to_be_hidden()
    assert [row.kind for row in CohortDeadlineOverride.objects.all()] == [
        DeadlineKind.NONE
    ]

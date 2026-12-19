"""Staff select two learners on the cohort Learners tab and extend their time limit by three
days through More actions, with no horizontal overflow at any viewport with the dialog open."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.deadlines.models import DeadlineExtension
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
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


def test_staff_extend_two_learners_from_the_cohort_learners_tab(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    page.set_viewport_size({"width": 1440, "height": 900})
    organisation = OrganisationFactory(name="Org A")
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    course = CourseFactory(title="Algebra", time_limit_days=30)
    for _ in range(2):
        learner = LearnerFactory(organisation=organisation)
        CohortMembershipFactory(cohort=cohort, learner=learner)
        LearnerCourseRegistrationFactory(learner=learner, course=course)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(
            live_server, organisation.slug, f"cohorts/{cohort.pk}/__tabs/learners"
        )
    )
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")

    main.locator("tbody input[name='keys']").first.check()
    main.locator("tbody input[name='keys']").nth(1).check()
    main.get_by_role("button", name="More actions").click()
    main.get_by_role("menuitem", name="Extend deadlines", exact=True).click()
    # Picking the course refreshes the preview with the days already entered.
    modal.get_by_label("Days to add").fill("3")
    modal.get_by_label("Course").select_option(label="Algebra")
    expect(
        modal.get_by_text("Extend Algebra deadlines by 3 days for 2 learners?")
    ).to_be_visible()
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)
    page.set_viewport_size({"width": 1440, "height": 900})
    modal.get_by_role("button", name="Extend deadlines", exact=True).click()

    expect(
        modal.locator("#app-modal-body").get_by_text("2 learners changed.")
    ).to_be_visible()
    assert DeadlineExtension.objects.filter(days=3).count() == 2

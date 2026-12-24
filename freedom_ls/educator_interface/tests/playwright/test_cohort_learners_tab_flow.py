"""Staff work on the learners of a cohort from its Learners tab.

The flow proves:

- two selected learners get their time limit extended through More actions, with
  no sideways scroll at any viewport while the dialog is open;
- removing a member updates the Learners tab count without a page reload;
- focus is not left on ``<body>``: the table refresh removes the trigger the
  closing dialog had just refocused.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, ViewportSize, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.accounts.factories import UserFactory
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

from .helpers import assert_no_overflow_at_every_viewport, interface_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_DESKTOP: ViewportSize = {"width": 1440, "height": 900}


def _assert_two_selected_learners_get_an_extension(page: Page) -> None:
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
        modal.get_by_text("Extend Algebra deadlines by 3 days for 2 learners?"),
        "extend: the preview does not name the course, days and learners",
    ).to_be_visible()
    assert_no_overflow_at_every_viewport(page, "bulk extend dialog")
    page.set_viewport_size(_DESKTOP)
    modal.get_by_role("button", name="Extend deadlines", exact=True).click()

    expect(
        modal.locator("#app-modal-body").get_by_text("2 learners changed."),
        "extend: no result for two learners",
    ).to_be_visible()
    assert DeadlineExtension.objects.filter(days=3).count() == 2, (
        "extend: two 3 day extensions were not saved"
    )
    modal.locator("[data-modal-footer]:visible").get_by_role(
        "button", name="Close"
    ).click()
    expect(modal, "extend: result dialog still open").to_be_hidden()


def _assert_removing_a_member_updates_the_tab(page: Page) -> None:
    modal = page.locator("#app-modal")
    ada_row = page.locator("#main-content").get_by_role("row").filter(has_text="Ada")

    ada_row.get_by_role("link", name=re.compile(r"^Remove Ada ")).click()
    modal.get_by_role("button", name="Remove", exact=True).click()

    expect(modal, "remove: dialog still open").to_be_hidden()
    expect(
        page.get_by_role("link", name="Learners 1", exact=True),
        "remove: the tab count did not follow",
    ).to_be_visible()
    # The tab count and the table refresh are separate swaps: wait for the table
    # to drop Ada's row, so focus is read after the trigger it held is gone.
    expect(ada_row, "remove: the row is still listed").to_have_count(0)
    # Focus drops to <body> after confirming the row removal if it is not restored.
    page.wait_for_function(
        "document.activeElement !== null && document.activeElement !== document.body"
    )


def test_staff_extend_then_remove_learners_on_the_cohort_learners_tab(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    page.set_viewport_size(_DESKTOP)
    organisation = OrganisationFactory(name="Org A")
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    course = CourseFactory(title="Algebra", time_limit_days=30)
    for first_name in ("Ada", "Grace"):
        learner = LearnerFactory(
            organisation=organisation,
            user=UserFactory(first_name=first_name, last_name="Lovelace"),
        )
        CohortMembershipFactory(cohort=cohort, learner=learner)
        LearnerCourseRegistrationFactory(learner=learner, course=course)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(
            live_server, organisation.slug, f"cohorts/{cohort.pk}/__tabs/learners"
        )
    )
    # The header carries no stats: the Learners tab's count is the figure.
    expect(
        page.get_by_role("link", name="Learners 2", exact=True),
        "the Learners tab does not count both members",
    ).to_be_visible()

    # The extension needs both learners, so it comes before the removal.
    _assert_two_selected_learners_get_an_extension(page)
    _assert_removing_a_member_updates_the_tab(page)

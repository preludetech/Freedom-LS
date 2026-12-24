"""Every educator section loads with no console errors and keeps its content in
boxes: each of an organisation admin's, and the Content comments section for a
content maintainer."""

from __future__ import annotations

from typing import cast

import pytest
from playwright.sync_api import Page, expect

from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import Model

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_site_role
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
)

from .helpers import interface_url, named_failures, no_console_errors

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def seed_sections(user: AbstractBaseUser) -> tuple[Organisation, str]:
    """One organisation with a cohort, a learner, a course registration and an
    audit entry; `user` is its organisation admin. Returns the organisation
    and the cohort's primary key as a string."""
    organisation = cast(Organisation, OrganisationFactory(name="Org A"))
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, user, "organisation_admin", organisation)
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
    )
    CohortMembershipFactory(cohort=cohort, learner=learner)
    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Algebra")
    )
    deactivated = LearnerFactory(organisation=organisation, is_active=False)
    record_entry(
        action="learner.deactivated",
        actor=None,
        target=cast(Model, deactivated),
        target_label="Grace Hopper",
        organisation=organisation,
    )
    return organisation, str(cohort.pk)


#: Each section's path, its heading, and text that shows its own data loaded.
_SECTIONS: tuple[tuple[str, str, str], ...] = (
    ("dashboard", "Dashboard", "Evening group"),
    ("learners", "Learners", "Ada Lovelace"),
    ("cohorts", "Cohorts", "Evening group"),
    ("courses", "Courses", "Algebra"),
    ("staff", "Staff", "{email}"),
    ("audit-log", "Audit log", "Grace Hopper"),
    ("cohorts/{cohort}/__tabs/report", "Cohort report", "Cohort at a glance"),
)


def _assert_section_loads(page: Page, url: str, heading: str, row_text: str) -> None:
    page.set_viewport_size(QA_VIEWPORTS[-1])
    with no_console_errors(page):
        page.goto(url)
        expect(page.get_by_role("heading", name=heading).first).to_be_visible()
        expect(page.get_by_text(row_text).first).to_be_visible()
        # Lazy panels load before the console and canvas checks.
        page.wait_for_load_state("networkidle")
        for viewport in QA_VIEWPORTS:
            page.set_viewport_size(viewport)
            with named_failures(f"{viewport['width']}px"):
                assert_canvas_holds_only_boxes(page)


def test_every_section_loads_without_console_errors(
    live_server,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation, cohort_pk = seed_sections(educator_user)

    for path_string, heading, row_text in _SECTIONS:
        url = interface_url(
            live_server, organisation.slug, path_string.format(cohort=cohort_pk)
        )
        with named_failures(f"section {path_string}"):
            _assert_section_loads(
                page, url, heading, row_text.format(email=educator_user.email)
            )


def test_content_comments_section_loads_for_a_content_maintainer(
    live_server,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = cast(Organisation, OrganisationFactory(name="Org A"))
    assign_site_role(cast(User, educator_user), "content_maintainer")
    ContentCommentFactory(text="Typo in the second paragraph")

    with no_console_errors(page):
        page.goto(interface_url(live_server, organisation.slug, "content-comments"))
        expect(
            page.get_by_role("heading", name="Content comments").first
        ).to_be_visible()
        expect(page.get_by_text("Typo in the second paragraph").first).to_be_visible()
        page.wait_for_load_state("networkidle")
        for viewport in QA_VIEWPORTS:
            page.set_viewport_size(viewport)
            assert_canvas_holds_only_boxes(page)

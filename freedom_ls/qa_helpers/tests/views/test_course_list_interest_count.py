"""The educator course list shows how many people are interested in each course."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from django.contrib.auth.models import AbstractBaseUser
from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.course_interest"):
    pytest.skip("course_interest not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import CourseVisibility
from freedom_ls.course_interest.factories import CourseInterestFactory
from freedom_ls.educator_interface.tests.helpers import _get_document, _interface_url
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_object_role


@pytest.mark.django_db
def test_course_table_renders_visibility_and_interest_columns(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    """The rendered table shows the visibility label and interest count."""
    course = CourseFactory(
        title="Demand Course", visibility=CourseVisibility.COMING_SOON
    )
    CourseInterestFactory(course=course, user=UserFactory())
    organisation = OrganisationFactory()
    educator = UserFactory(staff=True)
    assign_object_role(educator, organisation, "organisation_admin")
    CohortCourseRegistrationFactory(
        cohort=CohortFactory(organisation=organisation), course=course
    )

    document = _get_document(
        logged_in_client(educator), _interface_url(organisation.slug, "courses")
    )

    (row,) = document.cssselect("#courses-table tbody tr")
    cells = [cell.text_content().strip() for cell in row.cssselect("td")]
    assert CourseVisibility.COMING_SOON.label in cells
    assert "1" in cells

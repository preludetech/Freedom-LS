"""Tests for the course section's configuration."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course, CourseVisibility
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _get_quick_view,
    _interface_url,
    course_per_reach_row,
    organisation_admin_viewer,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.site_aware_models.tests.site_context import site_context
from freedom_ls.tests.factories import SiteFactory

LISTED_AND_DETAIL = [
    ("no_owner", True),
    ("owned", True),
    ("shared", True),
    ("held", True),
    ("unreached", False),
]


@pytest.mark.django_db
def test_the_courses_list_holds_exactly_the_courses_that_reach_the_organisation(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    courses = course_per_reach_row(organisation)
    client = logged_in_client(organisation_admin_viewer(organisation))

    response = client.get(_interface_url(organisation.slug, "courses"))

    assert response.status_code == 200
    body = response.content.decode()
    listed = {row for row, course in courses.items() if str(course.pk) in body}
    assert listed == {row for row, reached in LISTED_AND_DETAIL if reached}


@pytest.mark.django_db
@pytest.mark.parametrize(("row", "reached"), LISTED_AND_DETAIL)
def test_the_course_detail_url_answers_only_for_a_course_that_reaches_the_organisation(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    row: str,
    reached: bool,
) -> None:
    organisation = OrganisationFactory()
    courses = course_per_reach_row(organisation)
    client = logged_in_client(organisation_admin_viewer(organisation))

    response = client.get(
        _interface_url(organisation.slug, f"courses/{courses[row].pk}")
    )

    assert response.status_code == (200 if reached else 404)


@pytest.mark.usefixtures("_site_context")
@pytest.mark.django_db
def test_a_course_quick_view_404s_since_courses_declare_none(role_holder_client):
    organisation = OrganisationFactory()
    course: Course = CourseFactory()

    response = _get_quick_view(
        role_holder_client(organisation), organisation, f"courses/{course.pk}"
    )

    assert response.status_code == 404


def _nav_links(client: Client, organisation: Organisation) -> list[str | None]:
    page = _get_document(client, _interface_url(organisation.slug, "courses"))
    (nav,) = page.cssselect("#sidebar-nav")
    return [a.get("href") for a in nav.cssselect("a")]


@pytest.mark.django_db
@pytest.mark.parametrize("row", ["owned", "shared", "held", "unreached"])
def test_a_content_maintainer_opens_every_course_on_the_site(
    content_maintainer: Client, row: str
) -> None:
    organisation = OrganisationFactory()
    courses = course_per_reach_row(organisation)

    response = content_maintainer.get(
        _interface_url(organisation.slug, f"courses/{courses[row].pk}")
    )

    assert response.status_code == 200


@pytest.mark.django_db
def test_a_content_maintainer_opens_a_hidden_course(
    content_maintainer: Client,
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory(visibility=CourseVisibility.HIDDEN)
    course.organisations.add(OrganisationFactory())

    response = content_maintainer.get(
        _interface_url(organisation.slug, f"courses/{course.pk}")
    )

    assert response.status_code == 200


@pytest.mark.django_db
def test_a_content_maintainer_gets_a_404_for_a_course_on_another_site(
    content_maintainer: Client,
) -> None:
    organisation = OrganisationFactory()
    with site_context(SiteFactory()):
        foreign = CourseFactory()

    response = content_maintainer.get(
        _interface_url(organisation.slug, f"courses/{foreign.pk}")
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_the_courses_entry_shows_for_a_content_maintainer(
    content_maintainer: Client,
) -> None:
    organisation = OrganisationFactory()

    assert _interface_url(organisation.slug, "courses") in _nav_links(
        content_maintainer, organisation
    )


@pytest.mark.django_db
def test_a_site_admin_who_is_not_a_content_maintainer_opens_any_course_on_the_site(
    site_admin_only: Client,
) -> None:
    organisation = OrganisationFactory()
    courses = course_per_reach_row(organisation)

    response = site_admin_only.get(
        _interface_url(organisation.slug, f"courses/{courses['unreached'].pk}")
    )

    assert response.status_code == 200

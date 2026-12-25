"""Tests for who can open the Staff section."""

from __future__ import annotations

import uuid

import pytest

from freedom_ls.educator_interface.tests.helpers import (
    _get_quick_view,
    _interface_url,
)
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.organisations.factories import OrganisationFactory


@pytest.mark.django_db
@pytest.mark.parametrize("role", ["cohort_admin", "cohort_viewer"])
def test_members_is_a_404_for_a_cohort_role_holder(role_holder_client, role):
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    client = role_holder_client(cohort, role)

    response = client.get(_interface_url(organisation.slug, "staff"))

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_member_path_with_an_id_under_it_is_a_404(role_holder_client):
    organisation = OrganisationFactory()
    client = role_holder_client(organisation, "organisation_admin")

    response = client.get(_interface_url(organisation.slug, f"staff/{uuid.uuid4()}"))

    assert response.status_code == 404


VIEWER_ROLE_SECTIONS = [
    "dashboard",
    "learners",
    "cohorts",
    "courses",
    "audit-log",
]


@pytest.mark.django_db
@pytest.mark.parametrize("section", VIEWER_ROLE_SECTIONS)
@pytest.mark.parametrize(
    "role", ["organisation_staff_viewer", "organisation_staff_roles_viewer"]
)
def test_a_staff_viewer_role_gets_404_outside_the_staff_section(
    role_holder_client, role, section
):
    organisation = OrganisationFactory()
    client = role_holder_client(organisation, role)

    response = client.get(_interface_url(organisation.slug, section))

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_malformed_pk_of_a_staff_row_404s(role_holder_client, mock_site_context):
    organisation = OrganisationFactory()

    response = _get_quick_view(
        role_holder_client(organisation), organisation, "staff/not-a-number"
    )

    assert response.status_code == 404

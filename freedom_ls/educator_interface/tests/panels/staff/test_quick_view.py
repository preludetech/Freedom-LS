"""Tests for the staff quick view."""

from __future__ import annotations

from datetime import UTC, datetime

import lxml.html
import pytest
import time_machine

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.educator_interface.tests.helpers import (
    _hold,
    _staff_document,
    _staff_member_row,
)
from freedom_ls.learner_management.factories import (
    CohortFactory,
    StaffMemberFactory,
)
from freedom_ls.organisations.factories import OrganisationFactory


def _staff_quick_view(
    client: Client, organisation, email: str
) -> lxml.html.HtmlElement:
    user = User.objects.get(email=email)
    response = client.get(
        reverse(
            "educator_interface:interface",
            kwargs={
                "organisation_slug": organisation.slug,
                "path_string": f"staff/{user.pk}/__quick-view",
            },
        ),
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


GRANTOR = "[data-testid='quick-view-role-grantor']"
NO_ROLES = "[data-testid='quick-view-no-roles']"


@pytest.mark.django_db
def test_a_role_names_who_added_it(role_holder_client):
    organisation = OrganisationFactory()
    grantor = UserFactory(superuser=True, first_name="Grace", last_name="Hopper")
    _hold(
        UserFactory(email="added@example.com"),
        "organisation_admin",
        organisation,
        grantor,
    )
    client = role_holder_client(organisation, "organisation_admin")

    row = _staff_member_row(_staff_document(client, organisation), "added@example.com")
    quick_view = _staff_quick_view(client, organisation, "added@example.com")

    (grantor_note,) = quick_view.cssselect(GRANTOR)
    assert "Grace Hopper" not in row.text_content()
    assert "Grace Hopper" in grantor_note.text_content()


@pytest.mark.django_db
def test_a_role_with_no_recorded_grantor_names_nobody(role_holder_client):
    organisation = OrganisationFactory()
    grantor = UserFactory(superuser=True)
    with time_machine.travel(datetime(2026, 11, 3, 7, 37, tzinfo=UTC), tick=False):
        _hold(
            UserFactory(email="orphan@example.com"),
            "organisation_admin",
            organisation,
            grantor,
        )
    grantor.delete()
    client = role_holder_client(organisation, "organisation_admin")

    quick_view = _staff_quick_view(client, organisation, "orphan@example.com")

    (role,) = quick_view.cssselect("[data-testid='quick-view-role']")
    assert "3 Nov 2026" in role.text_content()
    assert quick_view.cssselect(GRANTOR) == []


@pytest.fixture
def many_roles_quick_view(role_holder_client):
    organisation = OrganisationFactory()
    grantor = UserFactory(superuser=True)
    user = UserFactory(email="many@example.com")
    _hold(user, "organisation_admin", organisation, grantor)
    _hold(user, "mark_moderator", organisation, grantor)
    alpha = CohortFactory(organisation=organisation, name="Alpha")
    bravo = CohortFactory(organisation=organisation, name="Bravo")
    charlie = CohortFactory(organisation=organisation, name="Charlie")
    _hold(user, "cohort_viewer", alpha, grantor)
    _hold(user, "cohort_viewer", bravo, grantor)
    _hold(user, "cohort_admin", bravo, grantor)
    _hold(user, "cohort_viewer", charlie, grantor)
    client = role_holder_client(organisation, "organisation_admin")
    user_pk = User.objects.get(email="many@example.com").pk
    response = client.get(
        reverse(
            "educator_interface:interface",
            kwargs={
                "organisation_slug": organisation.slug,
                "path_string": f"staff/{user_pk}/__quick-view",
            },
        ),
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


@pytest.mark.django_db
def test_the_quick_view_lists_organisation_roles_then_one_line_per_cohort(
    many_roles_quick_view,
):
    rows = many_roles_quick_view.xpath('//*[@data-testid="quick-view-role"]')

    headings = [" ".join(row.xpath("string(span[1])").split()) for row in rows]

    assert headings == [
        "Organisation admin",
        "Mark moderator",
        "Bravo, Cohort admin",
        "Alpha, Cohort viewer",
        "Charlie, Cohort viewer",
    ]


@pytest.mark.django_db
def test_a_cohort_holding_two_roles_is_listed_once(many_roles_quick_view):
    text = many_roles_quick_view.text_content()

    assert text.count("Bravo") == 1


@pytest.mark.django_db
def test_the_quick_view_of_a_role_holder_has_no_empty_note(many_roles_quick_view):
    assert many_roles_quick_view.cssselect(NO_ROLES) == []


@pytest.mark.django_db
def test_the_quick_view_of_a_staff_member_with_no_role_has_an_empty_note(
    role_holder_client,
):
    organisation = OrganisationFactory()
    StaffMemberFactory(
        organisation=organisation, user=UserFactory(email="none@example.com")
    )
    client = role_holder_client(organisation, "organisation_admin")

    quick_view = _staff_quick_view(client, organisation, "none@example.com")

    assert quick_view.cssselect(NO_ROLES)

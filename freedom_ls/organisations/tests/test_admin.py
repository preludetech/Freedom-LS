"""Tests for OrganisationAdmin: the admin only lists and shows organisations."""

from __future__ import annotations

import pytest

from django.contrib import admin
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.organisations.admin import (
    SUMMARIES_FIELD,
    OrganisationAdmin,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation

ADD_URL_NAME = "admin:freedom_ls_organisations_organisation_add"
CHANGE_URL_NAME = "admin:freedom_ls_organisations_organisation_change"
CHANGELIST_URL_NAME = "admin:freedom_ls_organisations_organisation_changelist"


@pytest.fixture
def admin_instance() -> OrganisationAdmin:
    return OrganisationAdmin(Organisation, admin.site)


@pytest.fixture
def superuser_request(db, mock_site_context) -> object:
    request = RequestFactory().get("/")
    request.user = UserFactory(superuser=True)
    return request


@pytest.fixture
def staff_client(mock_site_context, db):
    user = UserFactory(superuser=True)
    client = Client()
    client.force_login(user)
    return client


@pytest.mark.django_db
class TestPermissions:
    def test_delete_permission_is_always_false(
        self, admin_instance: OrganisationAdmin
    ) -> None:
        assert admin_instance.has_delete_permission(request=None) is False

    def test_a_superuser_cannot_add(
        self, admin_instance: OrganisationAdmin, superuser_request: object
    ) -> None:
        assert admin_instance.has_add_permission(superuser_request) is False

    def test_a_superuser_cannot_change(
        self, admin_instance: OrganisationAdmin, superuser_request: object
    ) -> None:
        assert admin_instance.has_change_permission(superuser_request) is False


@pytest.mark.django_db
class TestViewOnly:
    def test_the_add_page_is_forbidden(self, staff_client: Client) -> None:
        response = staff_client.get(reverse(ADD_URL_NAME))

        assert response.status_code == 403

    def test_posting_to_the_add_page_creates_nothing(
        self, staff_client: Client
    ) -> None:
        response = staff_client.post(reverse(ADD_URL_NAME), {"name": "Acme Corp"})

        assert response.status_code == 403
        assert not Organisation.objects.filter(name="Acme Corp").exists()

    def test_posting_to_the_change_page_is_refused_and_changes_nothing(
        self, staff_client: Client
    ) -> None:
        organisation = OrganisationFactory(name="Acme")

        response = staff_client.post(
            reverse(CHANGE_URL_NAME, args=[organisation.pk]), {"name": "Acme Ltd"}
        )

        assert response.status_code == 403
        organisation.refresh_from_db()
        assert organisation.name == "Acme"

    def test_the_change_page_still_shows_the_organisation(
        self, staff_client: Client
    ) -> None:
        organisation = OrganisationFactory(name="Acme")

        response = staff_client.get(reverse(CHANGE_URL_NAME, args=[organisation.pk]))

        assert response.status_code == 200
        assert "Acme" in response.content.decode()

    def test_the_change_page_offers_no_link_to_the_refused_permissions_page(
        self, staff_client: Client
    ) -> None:
        """The page used to offer an Object permissions button that only bounced
        the reader to the admin index."""
        organisation = OrganisationFactory()
        permissions_url = reverse(
            "admin:freedom_ls_organisations_organisation_permissions",
            args=[organisation.pk],
        )
        history_url = reverse(
            "admin:freedom_ls_organisations_organisation_history",
            args=[organisation.pk],
        )

        response = staff_client.get(reverse(CHANGE_URL_NAME, args=[organisation.pk]))

        content = response.content.decode()
        assert history_url in content
        assert permissions_url not in content

    def test_the_changelist_lists_organisations(self, staff_client: Client) -> None:
        OrganisationFactory(name="Acme")

        response = staff_client.get(reverse(CHANGELIST_URL_NAME))

        assert "Acme" in response.content.decode()

    def test_the_autocomplete_still_answers(self, staff_client: Client) -> None:
        organisation = OrganisationFactory(name="Acme")

        response = staff_client.get(
            reverse("admin:autocomplete"),
            {
                "term": "Acm",
                "app_label": "freedom_ls_deadlines",
                "model_name": "organisationdeadlineconfig",
                "field_name": "organisation",
            },
        )

        assert response.status_code == 200
        assert [row["id"] for row in response.json()["results"]] == [
            str(organisation.pk)
        ]


@pytest.mark.django_db
class TestSummariesRow:
    def test_the_change_page_keeps_the_summaries_row(
        self, admin_instance: OrganisationAdmin, mock_site_context, monkeypatch
    ) -> None:
        def summary(organisation: Organisation) -> str:
            return organisation.name

        monkeypatch.setattr(
            "freedom_ls.organisations.admin.ORGANISATION_SUMMARIES", [summary]
        )
        organisation = OrganisationFactory()

        assert SUMMARIES_FIELD in admin_instance.get_fields(
            request=None, obj=organisation
        )

    def test_the_summaries_row_goes_away_when_nothing_contributes_one(
        self, admin_instance: OrganisationAdmin, mock_site_context, monkeypatch
    ) -> None:
        """An empty row would otherwise sit on the page of a project that
        installs organisations without any of the apps that fill it."""
        organisation = OrganisationFactory()
        monkeypatch.setattr("freedom_ls.organisations.admin.ORGANISATION_SUMMARIES", [])

        assert SUMMARIES_FIELD not in admin_instance.get_fields(
            request=None, obj=organisation
        )


@pytest.mark.django_db
class TestObjectPermissionsPage:
    def test_a_superuser_is_redirected_to_the_admin_index(self, staff_client):
        organisation = OrganisationFactory()

        response = staff_client.get(
            reverse(
                "admin:freedom_ls_organisations_organisation_permissions",
                args=[organisation.pk],
            )
        )

        assert response.status_code == 302
        assert response.url == reverse("admin:index")

    def test_staff_without_change_permission_is_redirected_to_the_admin_index(
        self, mock_site_context
    ):
        organisation = OrganisationFactory()
        client = Client()
        client.force_login(UserFactory(staff=True))

        response = client.get(
            reverse(
                "admin:freedom_ls_organisations_organisation_permissions",
                args=[organisation.pk],
            )
        )

        assert response.status_code == 302
        assert response.url == reverse("admin:index")

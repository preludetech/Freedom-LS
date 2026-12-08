"""The educator interface's scope configuration and the organisation resolver
that pages outside the panel interface use."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.contrib.sessions.backends.db import SessionStore
from django.http import Http404, HttpRequest
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.educator_interface.scoping import (
    INTERFACE_URL_NAME,
    may_create_organisation,
    resolve_organisation,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_object_role


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
def test_the_root_redirects_into_the_organisation_an_existing_session_remembers(
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation_a = OrganisationFactory(name="Alpha")
    organisation_b = OrganisationFactory(name="Beta")
    user = UserFactory(staff=True)
    assign_object_role(user, organisation_a, "organisation_admin")
    assign_object_role(user, organisation_b, "organisation_admin")
    client = logged_in_client(user)
    session = client.session
    session["educator_interface_last_organisation_slug"] = organisation_b.slug
    session.save()

    response = client.get(reverse("educator_interface:root"))

    assert response.status_code == 302
    assert f"/{organisation_b.slug}/" in response["Location"]


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestResolveOrganisation:
    def _request(self, user: AbstractBaseUser) -> HttpRequest:
        request = RequestFactory().get("/")
        request.user = user
        request.session = SessionStore()
        return request

    def test_an_accessible_slug_puts_the_organisation_on_the_request(self) -> None:
        organisation = OrganisationFactory()
        user = UserFactory(staff=True)
        assign_object_role(user, organisation, "organisation_admin")

        request = resolve_organisation(self._request(user), organisation.slug)

        assert request.organisation == organisation
        assert request.panel_scope_name == organisation.name

    def test_an_unknown_and_an_inaccessible_slug_both_404(self) -> None:
        mine = OrganisationFactory()
        theirs = OrganisationFactory()
        user = UserFactory(staff=True)
        assign_object_role(user, mine, "organisation_admin")

        with pytest.raises(Http404):
            resolve_organisation(self._request(user), "no-such-organisation")
        with pytest.raises(Http404):
            resolve_organisation(self._request(user), theirs.slug)


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
def test_a_standalone_page_renders_the_switcher_with_links_to_the_learners_section(
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation_a = OrganisationFactory()
    organisation_b = OrganisationFactory()
    user = UserFactory(staff=True)
    assign_object_role(user, organisation_a, "organisation_admin")
    assign_object_role(user, organisation_b, "organisation_admin")
    client = logged_in_client(user)

    response = client.get(
        reverse(
            "educator_interface:learner_import",
            kwargs={"organisation_slug": organisation_a.slug},
        )
    )

    assert response.status_code == 200
    content = response.content.decode()
    assert 'id="scope-switcher"' in content
    assert (
        reverse(
            INTERFACE_URL_NAME,
            kwargs={
                "organisation_slug": organisation_b.slug,
                "path_string": "learners",
            },
        )
        in content
    )


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestMayCreateOrganisation:
    def test_a_superuser_may(self) -> None:
        assert may_create_organisation(UserFactory(superuser=True)) is True

    def test_an_organisation_admin_may_not(self) -> None:
        organisation = OrganisationFactory()
        user = UserFactory(staff=True)
        assign_object_role(user, organisation, "organisation_admin")

        assert may_create_organisation(user) is False

    def test_an_anonymous_user_may_not(self) -> None:
        assert may_create_organisation(AnonymousUser()) is False

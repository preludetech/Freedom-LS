"""The educator interface's scope configuration and the organisation resolver
that pages outside the panel interface use."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from django.contrib.auth.models import AbstractBaseUser
from django.contrib.sessions.backends.db import SessionStore
from django.http import Http404, HttpRequest
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.educator_interface.scoping import (
    EDUCATOR_SCOPE,
    INTERFACE_URL_NAME,
    resolve_organisation,
)
from freedom_ls.learner_management.queries import organisations_accessible_to
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_object_role


def test_the_educator_scope_names_the_organisation_model_and_its_url_and_session() -> (
    None
):
    assert EDUCATOR_SCOPE.model is Organisation
    assert EDUCATOR_SCOPE.accessible_to is organisations_accessible_to
    assert EDUCATOR_SCOPE.request_attr == "organisation"
    assert EDUCATOR_SCOPE.url_kwarg == "organisation_slug"
    assert EDUCATOR_SCOPE.session_key == "educator_interface_last_organisation_slug"
    assert EDUCATOR_SCOPE.slug_field == "slug"
    assert EDUCATOR_SCOPE.label_field == "name"
    assert INTERFACE_URL_NAME == "educator_interface:interface"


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

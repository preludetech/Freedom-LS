"""The educator interface's scope configuration and the organisation resolver
that pages outside the panel interface use."""

from __future__ import annotations

import re
from collections.abc import Callable

import pytest

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.contrib.sessions.backends.db import SessionStore
from django.http import Http404, HttpRequest
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.educator_interface.scoping import (
    EDUCATOR_SCOPE,
    INTERFACE_URL_NAME,
    may_create_organisation,
    organisation_mark_url,
    resolve_organisation,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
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


class TestOrganisationMarkUrl:
    """The switcher draws the same image the organisation's mark does: its
    profile logo, else its logo, else nothing and the initials tile."""

    def test_the_profile_logo_comes_first(self) -> None:
        organisation = Organisation(
            name="Northside",
            logo="organisations/n.png",
            profile_logo="organisations/n-profile.png",
        )

        assert organisation_mark_url(organisation) == organisation.profile_logo.url

    def test_the_logo_stands_in_without_a_profile_logo(self) -> None:
        organisation = Organisation(name="Northside", logo="organisations/n.png")

        assert organisation_mark_url(organisation) == organisation.logo.url

    def test_an_organisation_without_logos_has_no_image(self) -> None:
        assert organisation_mark_url(Organisation(name="Northside")) is None

    def test_the_educator_scope_draws_the_mark_in_the_switcher(self) -> None:
        assert EDUCATOR_SCOPE.image_url_of is organisation_mark_url


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
def test_the_switcher_shows_the_organisations_profile_logo(
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation = OrganisationFactory(
        name="Northside", profile_logo="organisations/n-profile.png"
    )
    user = UserFactory(staff=True)
    assign_object_role(user, organisation, "organisation_admin")

    response = logged_in_client(user).get(
        reverse(
            INTERFACE_URL_NAME,
            kwargs={"organisation_slug": organisation.slug, "path_string": "dashboard"},
        )
    )

    assert response.status_code == 200
    assert f'data-scope-image src="{organisation.profile_logo.url}"' in (
        response.content.decode()
    )


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
def test_the_switcher_shows_a_logo_or_initials_per_organisation(
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    northside = OrganisationFactory(name="Northside", logo="organisations/n.png")
    river_valley = OrganisationFactory(name="River Valley")
    user = UserFactory(staff=True)
    assign_object_role(user, northside, "organisation_admin")
    assign_object_role(user, river_valley, "organisation_admin")

    response = logged_in_client(user).get(
        reverse(
            INTERFACE_URL_NAME,
            kwargs={"organisation_slug": northside.slug, "path_string": "dashboard"},
        )
    )

    assert response.status_code == 200
    content = response.content.decode()
    assert content.count('id="scope-switcher"') == 1
    # The trigger and Northside's option both draw the logo, so it is not counted.
    assert f'data-scope-image src="{northside.logo.url}"' in content
    # Only River Valley, which has no logo, draws an initials tile.
    assert re.findall(r"data-scope-initials[^>]*>([^<]*)<", content) == ["RV"]

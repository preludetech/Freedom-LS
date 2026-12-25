"""The educator interface's scope configuration and the organisation resolver
that pages outside the panel interface use."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import cast

import pytest

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.contrib.sessions.backends.db import SessionStore
from django.http import Http404, HttpRequest, HttpResponse
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.educator_interface.scoping import (
    EDUCATOR_SCOPE,
    INTERFACE_URL_NAME,
    may_create_organisation,
    organisation_initials,
    organisation_mark_url,
    resolve_organisation,
)
from freedom_ls.learner_management.models import StaffMember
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
    assert response["Location"] == reverse(
        INTERFACE_URL_NAME,
        kwargs={
            "organisation_slug": organisation_b.slug,
            "path_string": "dashboard",
        },
    )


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


class TestOrganisationInitials:
    """The switcher draws the letters <c-organisation-mark> draws."""

    @pytest.mark.parametrize(
        ("name", "expected"),
        [("Northside", "NO"), ("Acme Corp Ltd", "AC"), ("123", None)],
    )
    def test_the_letters_are_the_organisations_initials(
        self, name: str, expected: str | None
    ) -> None:
        assert organisation_initials(Organisation(name=name)) == expected

    def test_the_educator_scope_draws_the_organisations_initials(self) -> None:
        assert EDUCATOR_SCOPE.initials_of is organisation_initials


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


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestRoleWithoutStaffMember:
    TEMPLATE = "403_role_without_staff_member.html"

    def _moderator_without_staff_member(
        self, organisation: Organisation, *, deactivate: bool = False
    ) -> AbstractBaseUser:
        user = UserFactory()
        assign_object_role(user, organisation, "mark_moderator")
        rows = StaffMember.objects.filter(user=user, organisation=organisation)
        if deactivate:
            rows.update(is_active=False)
        else:
            rows.delete()
        return cast(AbstractBaseUser, user)

    def _template_names(self, response: HttpResponse) -> list[str]:
        return [template.name for template in response.templates]

    def test_the_root_explains_a_role_that_reaches_no_organisation(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        organisation = OrganisationFactory(name="Alpha Academy")
        client = logged_in_client(self._moderator_without_staff_member(organisation))

        response = client.get(reverse("educator_interface:root"))

        assert response.status_code == 403
        assert self.TEMPLATE in self._template_names(response)
        assert response.context["organisation_name"] == "Alpha Academy"
        assert len(response.context["role_names"]) == 1

    def test_the_organisations_url_explains_the_role(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        organisation = OrganisationFactory(name="Alpha Academy")
        client = logged_in_client(self._moderator_without_staff_member(organisation))

        response = client.get(
            reverse(
                INTERFACE_URL_NAME,
                kwargs={
                    "organisation_slug": organisation.slug,
                    "path_string": "learners",
                },
            )
        )

        assert response.status_code == 403
        assert self.TEMPLATE in self._template_names(response)
        assert response.context["organisation_name"] == "Alpha Academy"
        assert len(response.context["role_names"]) == 1

    def test_the_root_redirects_to_a_working_organisation_while_the_other_is_a_403(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        refused = OrganisationFactory(name="Alpha Academy")
        working = OrganisationFactory(name="Beta Academy")
        user = self._moderator_without_staff_member(refused)
        assign_object_role(user, working, "organisation_admin")
        client = logged_in_client(user)

        root = client.get(reverse("educator_interface:root"))
        refused_page = client.get(
            reverse(
                INTERFACE_URL_NAME,
                kwargs={
                    "organisation_slug": refused.slug,
                    "path_string": "learners",
                },
            )
        )

        assert root.status_code == 302
        assert f"/{working.slug}/" in root["Location"]
        assert refused_page.status_code == 403
        assert self.TEMPLATE in self._template_names(refused_page)

    def test_an_inactive_staff_member_row_is_a_403(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        organisation = OrganisationFactory()
        user = self._moderator_without_staff_member(organisation, deactivate=True)
        client = logged_in_client(user)

        response = client.get(reverse("educator_interface:root"))

        assert response.status_code == 403
        assert self.TEMPLATE in self._template_names(response)

    def test_a_slug_the_user_holds_no_role_in_is_a_404(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        held = OrganisationFactory()
        other = OrganisationFactory()
        client = logged_in_client(self._moderator_without_staff_member(held))

        response = client.get(
            reverse(
                INTERFACE_URL_NAME,
                kwargs={"organisation_slug": other.slug, "path_string": "learners"},
            )
        )

        assert response.status_code == 404

    def test_an_unknown_slug_is_a_404(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        client = logged_in_client(
            self._moderator_without_staff_member(OrganisationFactory())
        )

        response = client.get(
            reverse(
                INTERFACE_URL_NAME,
                kwargs={
                    "organisation_slug": "no-such-organisation",
                    "path_string": "learners",
                },
            )
        )

        assert response.status_code == 404

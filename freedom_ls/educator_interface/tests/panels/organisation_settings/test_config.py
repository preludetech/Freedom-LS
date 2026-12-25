"""Who sees the organisation settings page and who is refused it."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _interface_url,
)
from freedom_ls.learner_management.factories import CohortFactory, LearnerFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation


def _settings_url(organisation: Organisation) -> str:
    return _interface_url(organisation.slug, "organisation-settings")


def _menu_hrefs(client: Client, organisation: Organisation) -> list[str]:
    document = _get_document(client, _interface_url(organisation.slug, "cohorts"))
    (nav,) = document.cssselect("#sidebar-nav")
    return [link.get("href") for link in nav.cssselect("a")]


@pytest.mark.django_db
@pytest.mark.parametrize("holder", ["organisation_admin", "site_admin", "superuser"])
def test_an_admin_sees_the_menu_entry_and_opens_the_page(
    mock_site_context: Site,
    logged_in_client: Callable[..., Client],
    holder: str,
) -> None:
    organisation = OrganisationFactory()
    grantor = UserFactory(superuser=True)
    if holder == "superuser":
        user = UserFactory(superuser=True)
    else:
        user = UserFactory(staff=True)
        target = mock_site_context if holder == "site_admin" else organisation
        assign_role(grantor, user, holder, target)
    client = logged_in_client(user)

    response = client.get(_settings_url(organisation))

    assert response.status_code == 200
    assert _settings_url(organisation) in _menu_hrefs(client, organisation)


@pytest.mark.django_db
def test_a_cohort_admin_has_no_menu_entry_and_gets_a_404(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    user = UserFactory(staff=True)
    assign_role(UserFactory(superuser=True), user, "cohort_admin", cohort)
    client = logged_in_client(user)

    response = client.get(_settings_url(organisation))

    assert response.status_code == 404
    assert _settings_url(organisation) not in _menu_hrefs(client, organisation)


@pytest.mark.django_db
def test_a_learner_with_no_educator_role_gets_a_404(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)

    response = logged_in_client(learner.user).get(_settings_url(organisation))

    assert response.status_code == 404


@pytest.mark.django_db
def test_an_admin_of_another_organisation_gets_a_404(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    other_organisation = OrganisationFactory()
    admin = UserFactory(staff=True)
    assign_role(
        UserFactory(superuser=True), admin, "organisation_admin", other_organisation
    )

    response = logged_in_client(admin).get(_settings_url(organisation))

    assert response.status_code == 404


@pytest.mark.django_db
def test_the_default_organisation_is_editable(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = Organisation.objects.get(is_default=True)

    response = logged_in_client(UserFactory(superuser=True)).get(
        _settings_url(organisation)
    )

    assert response.status_code == 200


@pytest.mark.django_db
def test_the_tab_title_names_the_page_instead_of_repeating_the_organisation(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    """The organisation is the current scope, so a tab title led by its name
    read "Northside — Northside — Site" and nothing in it named the page."""
    organisation = OrganisationFactory(name="Northside")

    document = _get_document(
        logged_in_client(UserFactory(superuser=True)), _settings_url(organisation)
    )

    (title,) = document.cssselect("title")
    page_name, scope, site_name = title.text_content().strip().split(" — ")
    assert page_name != scope
    assert (scope, site_name) == ("Northside", mock_site_context.name)
    assert (
        document.cssselect("#main-content h1")[0].text_content().strip() == "Northside"
    )

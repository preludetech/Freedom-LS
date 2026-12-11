"""Contributing a panel to the organisation settings page."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from panel_framework.panels import Panel

from django.contrib.sites.models import Site
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest
from django.test import Client

from freedom_ls.educator_interface.contributions import contribute_panel
from freedom_ls.educator_interface.panels.organisation_settings.instance_view import (
    OrganisationSettingsStack,
)
from freedom_ls.educator_interface.tests.helpers import _interface_url
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation


class _VisibleStubPanel(Panel):
    title = "Stub contribution"


class _HiddenStubPanel(_VisibleStubPanel):
    title = "Hidden contribution"

    def has_permission(self, request: HttpRequest) -> bool:
        return False


@pytest.fixture
def restore_children() -> Iterator[None]:
    saved = dict(OrganisationSettingsStack.children)
    yield
    OrganisationSettingsStack.children.clear()
    OrganisationSettingsStack.children.update(saved)


def _page(client: Client, organisation: Organisation, suffix: str = "") -> str:
    response = client.get(
        _interface_url(organisation.slug, f"organisation-settings{suffix}")
    )
    assert response.status_code == 200
    return response.content.decode()


@pytest.mark.django_db
def test_with_nothing_contributed_the_page_has_only_logos_and_about(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    html = _page(staff_client, organisation)

    assert "Logos" in html
    assert "About" in html
    assert "Stub contribution" not in html


@pytest.mark.django_db
@pytest.mark.usefixtures("restore_children")
def test_a_contributed_panel_renders_after_the_stacks_own_panels(
    mock_site_context: Site, staff_client: Client
) -> None:
    contribute_panel(OrganisationSettingsStack, "stub", _VisibleStubPanel)
    organisation = OrganisationFactory()

    html = _page(staff_client, organisation)

    children = list(OrganisationSettingsStack.children)
    assert children[:2] == ["logos", "about"]
    assert children[-1] == "stub"
    assert html.index("Stub contribution") > html.index("About")


@pytest.mark.django_db
@pytest.mark.usefixtures("restore_children")
def test_a_contributed_panel_is_addressed_by_its_name(staff_client: Client) -> None:
    contribute_panel(OrganisationSettingsStack, "stub", _VisibleStubPanel)
    organisation = OrganisationFactory()

    response = staff_client.get(
        _interface_url(organisation.slug, "organisation-settings/__panels/stub")
    )

    assert response.status_code == 200


@pytest.mark.django_db
@pytest.mark.usefixtures("restore_children")
def test_a_contributed_panel_hidden_by_its_own_has_permission_is_not_rendered(
    staff_client: Client,
) -> None:
    contribute_panel(OrganisationSettingsStack, "hidden", _HiddenStubPanel)
    organisation = OrganisationFactory()

    response = staff_client.get(
        _interface_url(organisation.slug, "organisation-settings/__panels/hidden")
    )

    assert response.status_code == 404
    assert "Hidden contribution" not in _page(staff_client, organisation)


@pytest.mark.usefixtures("restore_children")
def test_a_clashing_name_raises_improperly_configured() -> None:
    with pytest.raises(ImproperlyConfigured):
        contribute_panel(OrganisationSettingsStack, "logos", _VisibleStubPanel)

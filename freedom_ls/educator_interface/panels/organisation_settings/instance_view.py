"""The organisation settings page: its stack and instance view."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import PanelAction
from panel_framework.panels import Panel, PanelStack, TabSet
from panel_framework.views import InstanceView

from freedom_ls.educator_interface.panels.organisation_settings.actions import (
    EditOrganisationAboutAction,
    EditOrganisationNameAction,
)
from freedom_ls.educator_interface.panels.organisation_settings.panels import (
    OrganisationAboutPanel,
    OrganisationLogosPanel,
    OrganisationNamePanel,
)
from freedom_ls.organisations.models import Organisation

__all__ = [
    "OrganisationProfileStack",
    "OrganisationSettingsInstanceView",
    "OrganisationSettingsStack",
    "OrganisationSettingsTabSet",
]


class OrganisationProfileStack(PanelStack):
    """What the organisation shows about itself: its name, logos and bio."""

    title = "Profile"
    model = Organisation
    children = {
        "name": OrganisationNamePanel,
        "logos": OrganisationLogosPanel,
        "about": OrganisationAboutPanel,
    }


class OrganisationSettingsStack(PanelStack):
    """How the organisation behaves. Other apps contribute every panel on it,
    so with none contributed (or none shown) the tab is left out."""

    title = "Settings"
    model = Organisation
    children: dict[str, type[Panel]] = {}

    def is_shown(self) -> bool:
        return self.has_permission(self.request) and bool(self.get_children())


class OrganisationSettingsTabSet(TabSet):
    title = "Organisation settings sections"
    model = Organisation
    children = {
        "profile": OrganisationProfileStack,
        "settings": OrganisationSettingsStack,
    }


class OrganisationSettingsInstanceView(InstanceView):
    panel = OrganisationSettingsTabSet

    def get_actions(self) -> list[PanelAction]:
        # The panels draw the triggers, so the header draws none.
        organisation = cast(Organisation, self.instance)
        return [
            EditOrganisationNameAction(organisation),
            EditOrganisationAboutAction(organisation),
        ]

    def get_subtitle(self) -> str:
        return "Organisation settings"

    def get_document_heading(self) -> str:
        # The organisation is the current scope, so its name already fills the
        # tab title's scope segment.
        return "Organisation settings"

    def get_header_actions(self) -> list[PanelAction]:
        return []

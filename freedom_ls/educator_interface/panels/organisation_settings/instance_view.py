"""The organisation settings page: its stack and instance view."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import PanelAction
from panel_framework.panels import PanelStack
from panel_framework.views import InstanceView

from freedom_ls.educator_interface.panels.organisation_settings.actions import (
    EditOrganisationAboutAction,
    EditOrganisationLogosAction,
)
from freedom_ls.educator_interface.panels.organisation_settings.panels import (
    OrganisationAboutPanel,
    OrganisationLogosPanel,
)
from freedom_ls.organisations.models import Organisation

__all__ = [
    "OrganisationSettingsInstanceView",
    "OrganisationSettingsStack",
]


class OrganisationSettingsStack(PanelStack):
    title = "Organisation settings"
    model = Organisation
    children = {"logos": OrganisationLogosPanel, "about": OrganisationAboutPanel}


class OrganisationSettingsInstanceView(InstanceView):
    panel = OrganisationSettingsStack

    def get_actions(self) -> list[PanelAction]:
        # The panels draw the triggers, so the header draws none.
        organisation = cast(Organisation, self.instance)
        return [
            EditOrganisationLogosAction(organisation),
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

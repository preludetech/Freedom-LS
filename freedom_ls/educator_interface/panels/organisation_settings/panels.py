"""The organisation settings page's About panel."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import PanelAction
from panel_framework.panels import FormPanel

from freedom_ls.educator_interface.events import ORGANISATION_CHANGED
from freedom_ls.educator_interface.panels.organisation_settings.actions import (
    EditOrganisationAboutAction,
    EditOrganisationLogosAction,
)
from freedom_ls.learner_management.queries import CHANGE_ORGANISATION_SETTINGS
from freedom_ls.organisations.models import Organisation

__all__ = [
    "OrganisationAboutPanel",
    "OrganisationLogosPanel",
]


class OrganisationAboutPanel(FormPanel):
    """The organisation's bio as a field with Save, posted inline to the
    edit action."""

    model = Organisation
    title = "About"
    template_name = "educator_interface/panels/organisation_about.html"
    capability = CHANGE_ORGANISATION_SETTINGS
    refresh_events = (ORGANISATION_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        return [EditOrganisationAboutAction(cast(Organisation, self.instance))]


class OrganisationLogosPanel(FormPanel):
    """The organisation's logos: a preview, a drop zone and a Remove tick for
    each, saved together. It refreshes only on a successful save, which fires
    the event; a refused save fires none, so a refresh never drops a file
    the person has chosen."""

    model = Organisation
    title = "Logos"
    template_name = "educator_interface/panels/organisation_logos.html"
    capability = CHANGE_ORGANISATION_SETTINGS
    refresh_events = (ORGANISATION_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        return [EditOrganisationLogosAction(cast(Organisation, self.instance))]

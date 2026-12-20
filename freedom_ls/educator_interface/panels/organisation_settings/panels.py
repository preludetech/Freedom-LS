"""The organisation settings page's Name, Logos and About panels."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import PanelAction
from panel_framework.panels import FormPanel, Panel

from freedom_ls.educator_interface.events import ORGANISATION_CHANGED
from freedom_ls.educator_interface.forms import LOGO_LABELS, LOGO_USES
from freedom_ls.educator_interface.panels.organisation_settings.actions import (
    ChangeOrganisationLogoAction,
    EditOrganisationAboutAction,
    EditOrganisationNameAction,
    RemoveOrganisationLogoAction,
)
from freedom_ls.educator_interface.panels.organisation_settings.previews import (
    organisation_preview,
)
from freedom_ls.learner_management.queries import CHANGE_ORGANISATION_SETTINGS
from freedom_ls.organisations.models import LOGO_FIELD_NAMES, Organisation

__all__ = [
    "OrganisationAboutPanel",
    "OrganisationLogosPanel",
    "OrganisationNamePanel",
]


class OrganisationNamePanel(FormPanel):
    """The organisation's name as a field with Save, posted inline to the
    edit action."""

    model = Organisation
    title = "Name"
    template_name = "educator_interface/panels/organisation_name.html"
    capability = CHANGE_ORGANISATION_SETTINGS

    def get_actions(self) -> list[PanelAction]:
        return [EditOrganisationNameAction(cast(Organisation, self.instance))]


class OrganisationAboutPanel(FormPanel):
    """The organisation's bio as a field with Save, posted inline to the
    edit action."""

    model = Organisation
    title = "About"
    template_name = "educator_interface/panels/organisation_about.html"
    capability = CHANGE_ORGANISATION_SETTINGS

    def get_actions(self) -> list[PanelAction]:
        return [EditOrganisationAboutAction(cast(Organisation, self.instance))]


class OrganisationLogosPanel(Panel):
    """The organisation's logos: each stored image beside previews of where it
    shows, with Change and Remove buttons that open their own dialogs."""

    model = Organisation
    title = "Logos"
    template_name = "educator_interface/panels/organisation_logos.html"
    capability = CHANGE_ORGANISATION_SETTINGS
    refresh_events = (ORGANISATION_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        organisation = cast(Organisation, self.instance)
        return [
            action
            for name in LOGO_FIELD_NAMES
            for action in (
                ChangeOrganisationLogoAction(organisation, name),
                RemoveOrganisationLogoAction(name),
            )
        ]

    def get_context_data(self) -> dict[str, object]:
        context = super().get_context_data()
        organisation = cast(Organisation, self.instance)
        urls = cast(dict[str, str], context["row_action_urls"])
        context["logos"] = [
            {
                "field_name": name,
                "label": LOGO_LABELS[name],
                "use": LOGO_USES[name],
                "stored": getattr(organisation, name),
                "change_url": urls.get(f"change_{name}"),
                "remove_url": urls.get(f"remove_{name}"),
            }
            for name in LOGO_FIELD_NAMES
        ]
        context["preview"] = organisation_preview(organisation)
        return context

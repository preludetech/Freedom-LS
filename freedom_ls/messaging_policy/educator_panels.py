"""The messaging settings panels the educator interface shows its owners' pages."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import FormPanelAction, PanelAction
from panel_framework.context import PanelContext
from panel_framework.panels import FormPanel

from django import forms
from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.template.loader import render_to_string

from freedom_ls.accounts.models import User
from freedom_ls.comms.config import config as comms_config
from freedom_ls.comms.messaging_loader import get_messaging_policy
from freedom_ls.educator_interface.contributions import contribute_panel
from freedom_ls.educator_interface.panels.organisation_settings.instance_view import (
    OrganisationSettingsStack,
)
from freedom_ls.learner_management.queries import CHANGE_ORGANISATION_SETTINGS
from freedom_ls.messaging_policy.editing import save_messaging_settings
from freedom_ls.messaging_policy.forms import MessagingSettingsForm
from freedom_ls.messaging_policy.inherited import MessagingConfigOwner
from freedom_ls.messaging_policy.models import FLAG_NAMES
from freedom_ls.messaging_policy.policy import LayeredMessagingPolicy
from freedom_ls.organisations.models import Organisation

__all__ = [
    "MessagingSettingsPanel",
    "OrganisationMessagingSettingsPanel",
    "SaveMessagingSettingsAction",
    "messaging_settings_apply",
]

FLAG_NOTES: dict[str, str] = {
    "learner_to_educator": (
        "A cohort's setting covers only educators who hold a role on that cohort. "
        "It never stops an educator starting a conversation."
    ),
}


def messaging_settings_apply() -> bool:
    """Only the layered policy reads these rows, and only while messaging is on."""
    return comms_config.MESSAGING_ENABLED and isinstance(
        get_messaging_policy(), LayeredMessagingPolicy
    )


class SaveMessagingSettingsAction(FormPanelAction):
    """The radio groups of a messaging settings panel, posted inline. A save
    answers 200 with the form re-rendered from what is now stored and a toast."""

    label = "Save messaging settings"
    action_name = "save_messaging_settings"
    renders_in_footer = False
    template_name = "messaging_policy/partials/messaging_settings_form.html"
    inline_form_id = "organisation-messaging-form"
    autofocus_first_field = False
    capability = CHANGE_ORGANISATION_SETTINGS
    form_class = MessagingSettingsForm
    form_title = "Messaging settings"
    flags: tuple[str, ...] = FLAG_NAMES
    success_message = "Messaging settings saved"

    def is_offered(self, ctx: PanelContext) -> bool:
        return messaging_settings_apply()

    def get_owner(self, ctx: PanelContext) -> MessagingConfigOwner:
        return cast(MessagingConfigOwner, ctx.instance)

    def get_form_kwargs(self, ctx: PanelContext) -> dict[str, object]:
        return {
            **super().get_form_kwargs(ctx),
            "owner": self.get_owner(ctx),
            "flags": self.flags,
        }

    def get_fragment_context(
        self, ctx: PanelContext, form: forms.BaseForm
    ) -> dict[str, object]:
        return {
            **super().get_fragment_context(ctx, form),
            "rows": [
                {"field": form[flag], "note": FLAG_NOTES.get(flag, "")}
                for flag in self.flags
            ],
        }

    def form_valid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        save_messaging_settings(
            self.get_owner(ctx),
            {
                flag: str(cast(MessagingSettingsForm, form).cleaned_data[flag])
                for flag in self.flags
            },
            cast(User, ctx.request.user),
        )
        messages.success(ctx.request, self.success_message)
        html = render_to_string(
            self.get_fragment_template_name(),
            self.get_fragment_context(ctx, self.get_unbound_form(ctx)),
            request=ctx.request,
        )
        return HttpResponse(html)


class MessagingSettingsPanel(FormPanel):
    """One radio group per flag with Save in the card footer."""

    title = "Messaging settings"
    template_name = "messaging_policy/panels/messaging_settings.html"

    def has_permission(self, request: HttpRequest) -> bool:
        return messaging_settings_apply() and super().has_permission(request)


class OrganisationMessagingSettingsPanel(MessagingSettingsPanel):
    model = Organisation
    capability = CHANGE_ORGANISATION_SETTINGS

    def get_actions(self) -> list[PanelAction]:
        return [SaveMessagingSettingsAction()]


contribute_panel(
    OrganisationSettingsStack, "messaging", OrganisationMessagingSettingsPanel
)

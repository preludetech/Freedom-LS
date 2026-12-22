"""The registration-rules switch on the organisation's Settings tab."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import INLINE_FORM_TEMPLATE, FormPanelAction, PanelAction
from panel_framework.context import PanelContext
from panel_framework.panels import FormPanel

from django import forms
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse
from django.template.loader import render_to_string

from freedom_ls.accounts.models import User
from freedom_ls.educator_interface.contributions import contribute_panel
from freedom_ls.educator_interface.panels.organisation_settings.actions import (
    record_organisation_change,
)
from freedom_ls.educator_interface.panels.organisation_settings.instance_view import (
    OrganisationSettingsStack,
)
from freedom_ls.hr_attributes.forms import RegistrationRulesSwitchForm
from freedom_ls.hr_attributes.models import OrganisationHRSettings
from freedom_ls.learner_management.queries import CHANGE_ORGANISATION_SETTINGS
from freedom_ls.organisations.models import Organisation

__all__ = ["RegistrationRulesSwitchPanel", "SaveRegistrationRulesSwitchAction"]


def _on_off(enabled: bool) -> str:
    return "On" if enabled else "Off"


class SaveRegistrationRulesSwitchAction(FormPanelAction):
    """Saves the organisation's registration-rules switch, posted inline. The
    settings row is made on first save and written with `save()`, so the
    post_save evaluation of the organisation's learners runs; a save answers
    200 with the form re-rendered and a toast."""

    label = "Save registration rules"
    action_name = "save_registration_rules"
    renders_in_footer = False
    template_name = INLINE_FORM_TEMPLATE
    inline_form_id = "organisation-registration-rules-form"
    autofocus_first_field = False
    capability = CHANGE_ORGANISATION_SETTINGS
    form_class = RegistrationRulesSwitchForm
    form_title = "Registration rules"
    success_message = "Registration rules saved"

    def get_form_kwargs(self, ctx: PanelContext) -> dict[str, object]:
        organisation = cast(Organisation, ctx.instance)
        hr_settings = OrganisationHRSettings.objects.filter(
            organisation=organisation
        ).first()
        return {
            **super().get_form_kwargs(ctx),
            "instance": hr_settings
            or OrganisationHRSettings(organisation=organisation),
        }

    def save(self, ctx: PanelContext, form: forms.BaseForm) -> None:
        organisation = cast(Organisation, ctx.instance)
        with transaction.atomic():
            # The lock makes a second first save wait, then find the row the
            # first one made instead of inserting another.
            Organisation.objects.select_for_update(no_key=True).get(pk=organisation.pk)
            hr_settings = OrganisationHRSettings.objects.filter(
                organisation=organisation
            ).first() or OrganisationHRSettings(organisation=organisation)
            old = hr_settings.registration_rules_enabled
            new = cast(forms.ModelForm, form).cleaned_data["registration_rules_enabled"]
            hr_settings.registration_rules_enabled = new
            # save(), never update(): the evaluation hangs off post_save.
            hr_settings.save()
            if new != old:
                record_organisation_change(
                    organisation,
                    cast(User, ctx.request.user),
                    [
                        {
                            "field": "registration_rules_enabled",
                            "label": "Registration rules",
                            "old": _on_off(old),
                            "new": _on_off(new),
                        }
                    ],
                )

    def form_valid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        self.save(ctx, form)
        messages.success(ctx.request, self.success_message)
        html = render_to_string(
            self.get_fragment_template_name(),
            self.get_fragment_context(ctx, self.get_unbound_form(ctx)),
            request=ctx.request,
        )
        return HttpResponse(html)


class RegistrationRulesSwitchPanel(FormPanel):
    """The switch as a checkbox with Save in the card footer."""

    model = Organisation
    title = "Registration rules"
    capability = CHANGE_ORGANISATION_SETTINGS

    def get_actions(self) -> list[PanelAction]:
        return [SaveRegistrationRulesSwitchAction()]


contribute_panel(
    OrganisationSettingsStack, "registration_rules", RegistrationRulesSwitchPanel
)

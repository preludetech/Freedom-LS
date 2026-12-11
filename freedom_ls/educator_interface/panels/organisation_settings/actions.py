"""The actions on the organisation's settings."""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from panel_framework.actions import INLINE_FORM_TEMPLATE, EditAction
from panel_framework.context import PanelContext

from django import forms
from django.db import transaction
from django.http import HttpResponse

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.types import JSONValue
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.educator_interface.events import ORGANISATION_CHANGED
from freedom_ls.educator_interface.forms import (
    LOGO_LABELS,
    OrganisationAboutForm,
    OrganisationLogosForm,
)
from freedom_ls.learner_management.queries import CHANGE_ORGANISATION_SETTINGS
from freedom_ls.organisations.models import LOGO_FIELD_NAMES, Organisation

__all__ = [
    "EditOrganisationAboutAction",
    "EditOrganisationLogosAction",
    "record_organisation_change",
]


def record_organisation_change(
    organisation: Organisation,
    actor: User,
    fields: Sequence[dict[str, JSONValue]],
) -> None:
    """Write the one `organisation.changed` entry for a save, naming each
    changed field and carrying its label so the audit log needs nothing from
    this app to describe it."""
    record_entry(
        action="organisation.changed",
        actor=actor,
        target=organisation,
        target_label=organisation.name,
        organisation=organisation,
        details={"fields": list(fields)},
    )


class EditOrganisationAboutAction(EditAction):
    """The organisation's bio, a field in the About panel rather than a
    dialog. A 422 re-renders the form in place; a save answers 200 with the
    form re-rendered and a toast, and fires no event, so the Logos panel
    keeps any file the person has chosen but not yet saved."""

    label = "Edit about"
    action_name = "edit_about"
    renders_in_footer = False
    template_name = INLINE_FORM_TEMPLATE
    inline_form_id = "organisation-about-form"
    autofocus_first_field = False
    capability = CHANGE_ORGANISATION_SETTINGS
    success_message = "About saved"

    def __init__(self, organisation: Organisation) -> None:
        super().__init__(
            form_class=OrganisationAboutForm,
            form_title="About",
            instance=organisation,
        )

    def get_capability(self, ctx: PanelContext) -> str | None:
        # Named explicitly: EditAction falls back to the model's change
        # permission, which no role holds on an organisation.
        return self.capability

    def form_valid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        # The form has already bound the new bio onto the organisation; its
        # initial data still holds the stored one.
        organisation = cast(Organisation, cast(forms.ModelForm, form).instance)
        with transaction.atomic():
            response = super().form_valid(ctx, form)
            if "bio" in form.changed_data:
                record_organisation_change(
                    organisation,
                    cast(User, ctx.request.user),
                    [
                        {
                            "field": "bio",
                            "label": "Bio",
                            "old": str(form.initial.get("bio", "")),
                            "new": organisation.bio,
                        }
                    ],
                )
        return response


def stored_logo_names(organisation: Organisation) -> dict[str, str]:
    """The name each logo field holds in the database, empty when unset."""
    names = (
        Organisation.objects.filter(pk=organisation.pk)
        .values_list(*LOGO_FIELD_NAMES)
        .get()
    )
    return {
        field_name: name or ""
        for field_name, name in zip(LOGO_FIELD_NAMES, names, strict=True)
    }


class EditOrganisationLogosAction(EditAction):
    """The organisation's three logos, in one multipart form in the Logos
    panel. A refused file answers 422 and the form is re-rendered without the
    other chosen files, so the panel's refresh event fires on a save only."""

    label = "Edit logos"
    action_name = "edit_logos"
    renders_in_footer = False
    template_name = "educator_interface/partials/organisation_logos_form.html"
    inline_form_id = "organisation-logos-form"
    autofocus_first_field = False
    capability = CHANGE_ORGANISATION_SETTINGS
    success_message = "Logos saved"

    def __init__(self, organisation: Organisation) -> None:
        super().__init__(
            form_class=OrganisationLogosForm,
            form_title="Logos",
            instance=organisation,
            success_events=(ORGANISATION_CHANGED,),
        )

    def get_capability(self, ctx: PanelContext) -> str | None:
        # Named explicitly: EditAction falls back to the model's change
        # permission, which no role holds on an organisation.
        return self.capability

    def get_fragment_context(
        self, ctx: PanelContext, form: forms.BaseForm
    ) -> dict[str, object]:
        # Read fresh rather than from the form's instance: a form that has
        # bound a refused file onto the instance must not show it as current.
        stored = Organisation.objects.get(pk=cast(Organisation, ctx.instance).pk)
        return {
            **super().get_fragment_context(ctx, form),
            "logos": [
                {"field": form[name], "stored": getattr(stored, name)}
                for name in LOGO_FIELD_NAMES
            ],
        }

    def form_invalid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        cast(OrganisationLogosForm, form).ask_to_choose_again()
        return super().form_invalid(ctx, form)

    def form_valid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        organisation = cast(Organisation, cast(forms.ModelForm, form).instance)
        with transaction.atomic():
            before = stored_logo_names(organisation)
            response = super().form_valid(ctx, form)
            changes: list[dict[str, JSONValue]] = [
                {
                    "field": name,
                    "label": LOGO_LABELS[name],
                    "change": "set" if getattr(organisation, name) else "cleared",
                }
                for name in LOGO_FIELD_NAMES
                if name in form.changed_data
                and (getattr(organisation, name) or before[name])
            ]
            if changes:
                record_organisation_change(
                    organisation, cast(User, ctx.request.user), changes
                )
        return response

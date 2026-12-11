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
from freedom_ls.educator_interface.forms import OrganisationAboutForm
from freedom_ls.learner_management.queries import CHANGE_ORGANISATION_SETTINGS
from freedom_ls.organisations.models import Organisation

__all__ = [
    "EditOrganisationAboutAction",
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
    dialog. A 422 re-renders the form in place; a save answers 200 with a
    toast so the panel's own refresh shows the saved text."""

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
            success_events=(ORGANISATION_CHANGED,),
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

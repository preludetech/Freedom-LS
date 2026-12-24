"""The actions on the organisation's settings."""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from panel_framework.actions import INLINE_FORM_TEMPLATE, ConfirmAction, EditAction
from panel_framework.context import PanelContext
from panel_framework.events import build_hx_trigger

from django import forms
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse
from django.template.loader import render_to_string

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.base.json_types import JSONValue
from freedom_ls.educator_interface.events import ORGANISATION_CHANGED
from freedom_ls.educator_interface.forms import (
    LOGO_LABELS,
    OrganisationAboutForm,
    logo_requirements,
    organisation_logo_form,
)
from freedom_ls.educator_interface.panels.organisation_settings.previews import (
    example_preview,
    organisation_preview,
)
from freedom_ls.learner_management.queries import CHANGE_ORGANISATION_SETTINGS
from freedom_ls.organisations.forms import OrganisationNameForm
from freedom_ls.organisations.models import Organisation

__all__ = [
    "ChangeOrganisationLogoAction",
    "EditOrganisationAboutAction",
    "EditOrganisationNameAction",
    "RemoveOrganisationLogoAction",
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


class _EditOrganisationFieldAction(EditAction):
    """One organisation field edited in place in its own panel: a 422
    re-renders the form there, and a save answers with the form and a toast."""

    renders_in_footer = False
    template_name = INLINE_FORM_TEMPLATE
    autofocus_first_field = False
    capability = CHANGE_ORGANISATION_SETTINGS

    def get_capability(self, ctx: PanelContext) -> str | None:
        # Named explicitly: EditAction falls back to the model's change
        # permission, which no role holds on an organisation.
        return self.capability

    def form_valid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        # EditAction's answer swaps nothing and leaves the redraw to a refresh
        # event. Sending the form clears an earlier error without the panel
        # redrawing, and losing typed text, whenever a sibling panel saves.
        saved = super().form_valid(ctx, form)
        response = HttpResponse(
            render_to_string(
                self.get_fragment_template_name(),
                self.get_fragment_context(ctx, self.get_unbound_form(ctx)),
                request=ctx.request,
            )
        )
        response["HX-Trigger"] = saved["HX-Trigger"]
        return response


class EditOrganisationNameAction(_EditOrganisationFieldAction):
    """The organisation's name. The slug is never touched, so links and URLs
    keep working after a rename."""

    label = "Edit name"
    action_name = "edit_name"
    inline_form_id = "organisation-name-form"
    success_message = "Name saved"

    def __init__(self, organisation: Organisation) -> None:
        super().__init__(
            form_class=OrganisationNameForm,
            form_title="Name",
            instance=organisation,
            success_events=(ORGANISATION_CHANGED,),
        )

    def form_valid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        # The form has already bound the new name onto the organisation; its
        # initial data still holds the stored one.
        old_name = str(form.initial["name"])
        organisation = cast(Organisation, cast(forms.ModelForm, form).instance)
        with transaction.atomic():
            response = super().form_valid(ctx, form)
            if "name" in form.changed_data:
                record_entry(
                    action="organisation.renamed",
                    actor=cast(User, ctx.request.user),
                    target=organisation,
                    target_label=organisation.name,
                    organisation=organisation,
                    details={"old": old_name, "new": organisation.name},
                )
        return response


class EditOrganisationAboutAction(_EditOrganisationFieldAction):
    """The organisation's bio, a field in the About panel rather than a
    dialog. A save fires no event, so the Logos panel keeps any file the
    person has chosen but not yet saved."""

    label = "Edit about"
    action_name = "edit_about"
    inline_form_id = "organisation-about-form"
    success_message = "About saved"

    def __init__(self, organisation: Organisation) -> None:
        super().__init__(
            form_class=OrganisationAboutForm,
            form_title="About",
            instance=organisation,
        )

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


class ChangeOrganisationLogoAction(EditAction):
    """Uploads one of the organisation's logos from its own dialog: a drop
    zone, what the file must be, and an example of the logo in place. The
    save closes the dialog and refreshes the Logos panel; a refused file
    answers 422 inside the dialog."""

    variant = "secondary"
    renders_in_footer = False
    template_name = "educator_interface/modal/change_organisation_logo.html"
    capability = CHANGE_ORGANISATION_SETTINGS
    success_message = "Logo saved"
    submit_buttons: list[dict[str, str]] = [
        {"label": "Save", "variant": "primary", "loading_text": "Uploading…"}
    ]

    def __init__(self, organisation: Organisation, field_name: str) -> None:
        super().__init__(
            form_class=organisation_logo_form(field_name),
            form_title=LOGO_LABELS[field_name],
            instance=organisation,
            success_events=(ORGANISATION_CHANGED,),
        )
        self.field_name = field_name
        self.action_name = f"change_{field_name}"
        self.label = "Change" if getattr(organisation, field_name) else "Upload"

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
        has_stored = bool(getattr(stored, self.field_name))
        return {
            **super().get_fragment_context(ctx, form),
            "field": form[self.field_name],
            "field_name": self.field_name,
            "requirements": logo_requirements(self.field_name),
            "example": organisation_preview(stored)
            if has_stored
            else example_preview(),
            "example_is_stored": has_stored,
        }

    def form_valid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        organisation = cast(Organisation, cast(forms.ModelForm, form).instance)
        with transaction.atomic():
            response = super().form_valid(ctx, form)
            record_organisation_change(
                organisation,
                cast(User, ctx.request.user),
                [_logo_change(self.field_name, "set")],
            )
        # The toast's out-of-band swap would otherwise count as a swap into
        # the dialog's body and keep the dialog open.
        response["HX-Retarget"] = "body"
        return response


class RemoveOrganisationLogoAction(ConfirmAction):
    """Removes one of the organisation's logos once the person confirms. The
    model's save deletes the stored object."""

    label = "Remove"
    renders_in_footer = False
    capability = CHANGE_ORGANISATION_SETTINGS
    success_events = (ORGANISATION_CHANGED,)
    confirm_label = "Remove"
    confirm_variant = "error"
    loading_text = "Removing…"
    template_name = "educator_interface/modal/remove_organisation_logo.html"

    def __init__(self, field_name: str) -> None:
        self.field_name = field_name
        self.action_name = f"remove_{field_name}"

    def get_title(self, ctx: PanelContext) -> str:
        return f"Remove the {LOGO_LABELS[self.field_name][0].lower()}{LOGO_LABELS[self.field_name][1:]}?"

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        return {"fallback": LOGO_FALLBACKS[self.field_name]}

    def is_offered(self, ctx: PanelContext) -> bool:
        return bool(getattr(cast(Organisation, ctx.instance), self.field_name))

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        organisation = Organisation.objects.get(pk=cast(Organisation, ctx.instance).pk)
        if getattr(organisation, self.field_name):
            with transaction.atomic():
                setattr(organisation, self.field_name, None)
                organisation.save(update_fields=[self.field_name, "updated_at"])
                record_organisation_change(
                    organisation,
                    cast(User, ctx.request.user),
                    [_logo_change(self.field_name, "cleared")],
                )
        messages.success(ctx.request, "Logo removed")
        response = HttpResponse("")
        # The toast rides in the body, so nothing may be swapped: a swap into
        # the dialog's body would reopen it.
        response["HX-Retarget"] = "body"
        response["HX-Reswap"] = "none"
        response["HX-Trigger"] = build_hx_trigger(
            self.get_success_events(organisation), close_modal=True
        )
        return response


#: What a learner sees in a logo's place once it is removed.
LOGO_FALLBACKS = {
    "logo": "Learners will see the organisation's initials instead.",
    "logo_on_dark": "Dark surfaces will show the organisation's name instead.",
    "profile_logo": "Course cards will show the logo for light backgrounds instead, or the initials.",
}


def _logo_change(field_name: str, change: str) -> dict[str, JSONValue]:
    return {"field": field_name, "label": LOGO_LABELS[field_name], "change": change}

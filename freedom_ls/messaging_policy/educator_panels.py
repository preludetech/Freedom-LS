"""The messaging settings panels the educator interface shows its owners' pages."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import FormPanelAction, PanelAction, refusal_response
from panel_framework.context import PanelContext
from panel_framework.events import build_hx_trigger
from panel_framework.panels import FormPanel

from django import forms
from django.contrib import messages
from django.db.models import Model, QuerySet
from django.http import Http404, HttpRequest, HttpResponse
from django.template.loader import render_to_string

from freedom_ls.accounts.models import User
from freedom_ls.comms.config import config as comms_config
from freedom_ls.comms.messaging_loader import get_messaging_policy
from freedom_ls.educator_interface.contributions import (
    COHORT_REGISTRATION_ROW_ACTIONS,
    LEARNER_COURSE_REGISTRATION_ACTIONS,
    contribute_panel,
)
from freedom_ls.educator_interface.events import COHORT_CHANGED, LEARNER_CHANGED
from freedom_ls.educator_interface.panels.cohort.actions import (
    RequiresActiveCohortMixin,
)
from freedom_ls.educator_interface.panels.cohort.instance_view import (
    CohortSettingsStack,
)
from freedom_ls.educator_interface.panels.common.actions import (
    inactive_learner_response,
)
from freedom_ls.educator_interface.panels.learner.actions import (
    RequiresActiveLearnerMixin,
)
from freedom_ls.educator_interface.panels.learner.course_registration_actions import (
    page_record,
    page_registration,
    replaced_registration_refusal,
)
from freedom_ls.educator_interface.panels.learner.instance_view import (
    LearnerSettingsStack,
)
from freedom_ls.educator_interface.panels.organisation_settings.instance_view import (
    OrganisationSettingsStack,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import (
    CHANGE_COHORT,
    CHANGE_LEARNER,
    CHANGE_ORGANISATION_SETTINGS,
)
from freedom_ls.messaging_policy.editing import save_messaging_settings
from freedom_ls.messaging_policy.forms import (
    CHOICE_LABELS,
    MessagingSettingsForm,
    OrganisationMessagingSettingsForm,
)
from freedom_ls.messaging_policy.inherited import (
    MessagingConfigOwner,
)
from freedom_ls.messaging_policy.models import FLAG_NAMES, MessagingFlag
from freedom_ls.messaging_policy.policy import LayeredMessagingPolicy
from freedom_ls.organisations.models import Organisation

__all__ = [
    "CohortMessagingSettingsPanel",
    "CohortRegistrationMessagingSettingsAction",
    "LearnerMessagingSettingsPanel",
    "LearnerRegistrationMessagingSettingsAction",
    "MessagingSettingsPanel",
    "OrganisationMessagingSettingsPanel",
    "SaveCohortMessagingSettingsAction",
    "SaveLearnerMessagingSettingsAction",
    "SaveMessagingSettingsAction",
    "SaveOrganisationMessagingSettingsAction",
    "messaging_settings_apply",
]


def setting_rows(
    form: forms.BaseForm, flags: tuple[str, ...]
) -> list[dict[str, object]]:
    """Each flag's bound field with what its default is, for the row template."""
    settings_form = cast(MessagingSettingsForm, form)
    return [
        {
            "field": form[flag],
            "default": settings_form.defaults[flag],
            "default_lines": settings_form.default_lines[flag],
        }
        for flag in flags
    ]


def messaging_settings_apply() -> bool:
    """Only the layered policy reads these rows, and only while messaging is on."""
    return comms_config.MESSAGING_ENABLED and isinstance(
        get_messaging_policy(), LayeredMessagingPolicy
    )


class SaveMessagingSettingsAction(FormPanelAction):
    """The selects of a messaging settings panel, posted inline. A save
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
            "rows": setting_rows(form, self.flags),
        }

    def save(self, ctx: PanelContext, form: forms.BaseForm) -> None:
        save_messaging_settings(
            self.get_owner(ctx),
            {
                flag: str(cast(MessagingSettingsForm, form).cleaned_data[flag])
                for flag in self.flags
            },
            cast(User, ctx.request.user),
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


class MessagingSettingsPanel(FormPanel):
    """One select per flag with Save in the card footer. When the save
    action is not offered to this request, the same rows render as text with no
    form and no Save."""

    title = "Messaging settings"
    template_name = "messaging_policy/panels/messaging_settings.html"
    flags: tuple[str, ...] = FLAG_NAMES

    def has_permission(self, request: HttpRequest) -> bool:
        return messaging_settings_apply() and super().has_permission(request)

    def get_context_data(self) -> dict[str, object]:
        if self.available_actions:
            return super().get_context_data()
        # FormPanel's context needs a form action to render; this panel has none to show.
        return {
            **super(FormPanel, self).get_context_data(),
            "read_only_rows": self.read_only_rows(),
        }

    def read_only_rows(self) -> list[dict[str, str | list[str]]]:
        """Each flag's label, its default and its current setting, as text."""
        owner = cast(MessagingConfigOwner, self.instance)
        form = MessagingSettingsForm(owner, self.flags)
        return [
            {
                "label": str(form[flag].label),
                "choice": CHOICE_LABELS[MessagingFlag(str(form[flag].initial))],
                "default": form.defaults[flag],
                "default_lines": form.default_lines[flag],
            }
            for flag in self.flags
        ]


class OrganisationMessagingSettingsPanel(MessagingSettingsPanel):
    model = Organisation
    capability = CHANGE_ORGANISATION_SETTINGS

    def get_actions(self) -> list[PanelAction]:
        return [SaveOrganisationMessagingSettingsAction()]


class SaveOrganisationMessagingSettingsAction(SaveMessagingSettingsAction):
    """The organisation's flags and the roles its learners may message."""

    form_class = OrganisationMessagingSettingsForm

    def get_fragment_context(
        self, ctx: PanelContext, form: forms.BaseForm
    ) -> dict[str, object]:
        organisation_form = cast(OrganisationMessagingSettingsForm, form)
        return {
            **super().get_fragment_context(ctx, form),
            "roles_row": {
                "mode": form["offered_educator_roles_mode"],
                "roles": form["offered_educator_roles"],
                "default": organisation_form.roles_default,
            },
        }

    def save(self, ctx: PanelContext, form: forms.BaseForm) -> None:
        organisation_form = cast(OrganisationMessagingSettingsForm, form)
        save_messaging_settings(
            self.get_owner(ctx),
            {flag: str(form.cleaned_data[flag]) for flag in self.flags},
            cast(User, ctx.request.user),
            offered_roles=organisation_form.offered_roles,
        )


class SaveCohortMessagingSettingsAction(
    RequiresActiveCohortMixin, SaveMessagingSettingsAction
):
    """Saves a cohort's flags while the cohort is active; an inactive cohort's
    stale submit is refused and writes nothing."""

    inline_form_id = "cohort-messaging-form"
    capability = CHANGE_COHORT
    blocked_phrase = "change its messaging settings"

    def is_offered(self, ctx: PanelContext) -> bool:
        return messaging_settings_apply() and RequiresActiveCohortMixin.is_offered(
            self, ctx
        )

    def refuse_inactive(self, ctx: PanelContext) -> HttpResponse:
        # The form targets itself, so the inactive-cohort notice is
        # retargeted at the dialog, where every other refusal shows.
        response = super().refuse_inactive(ctx)
        response["HX-Retarget"] = "#app-modal-body"
        response["HX-Reswap"] = "innerHTML"
        return response


class CohortMessagingSettingsPanel(MessagingSettingsPanel):
    capability = CHANGE_COHORT
    refresh_events = (COHORT_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        return [SaveCohortMessagingSettingsAction()]


class SaveLearnerMessagingSettingsAction(
    RequiresActiveLearnerMixin, SaveMessagingSettingsAction
):
    """Saves a learner's flags while the learner is active; an inactive learner's
    stale submit is refused and writes nothing."""

    inline_form_id = "learner-messaging-form"
    capability = CHANGE_LEARNER
    blocked_phrase = "change their messaging settings"

    def is_offered(self, ctx: PanelContext) -> bool:
        return messaging_settings_apply() and RequiresActiveLearnerMixin.is_offered(
            self, ctx
        )

    def refuse_inactive(self, ctx: PanelContext) -> HttpResponse:
        # The form targets itself, so the inactive-learner notice is
        # retargeted at the dialog, where every other refusal shows.
        response = super().refuse_inactive(ctx)
        response["HX-Retarget"] = "#app-modal-body"
        response["HX-Reswap"] = "innerHTML"
        return response


class LearnerMessagingSettingsPanel(MessagingSettingsPanel):
    capability = CHANGE_LEARNER
    refresh_events = (LEARNER_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        return [SaveLearnerMessagingSettingsAction()]


class RegistrationMessagingSettingsAction(FormPanelAction):
    """The course-peer flag of one course registration, in a dialog. On a row the
    registration travels as a `registration` parameter, narrowed by the
    subclass's `get_row_queryset`; a subclass for a page that shows one
    registration overrides `get_row_object` instead."""

    label = "Messaging settings"
    action_name = "registration_messaging_settings"
    renders_in_footer = False
    row_param: str | None = "registration"
    template_name = "messaging_policy/modal/registration_messaging_settings.html"
    form_class = MessagingSettingsForm
    form_title = "Messaging settings"
    variant = "secondary"
    flags = ("learner_to_course_peer",)
    success_message = "Messaging settings saved"

    def is_offered(self, ctx: PanelContext) -> bool:
        return messaging_settings_apply()

    def get_owner(self, ctx: PanelContext) -> MessagingConfigOwner:
        return cast(MessagingConfigOwner, self.get_row_object(ctx))

    def get_form_title(self, ctx: PanelContext, form: forms.BaseForm) -> str:
        # The page behind the dialog is dimmed, so the title names the row:
        # the same words as the row button's accessible name.
        registration = cast(
            LearnerCourseRegistration | CohortCourseRegistration,
            self.get_owner(ctx),
        )
        return f"{self.form_title} for {registration.course.title}"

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
            "rows": setting_rows(form, self.flags),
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
        # The toast rides in the body, which htmx drops from a 204, so the 200
        # swaps nothing and closeModal closes the dialog. The swap is retargeted
        # off the dialog body: the toast's out-of-band swap would otherwise
        # report a swap into the body and reopen the dialog.
        response = HttpResponse()
        response["HX-Retarget"] = "body"
        response["HX-Reswap"] = "none"
        response["HX-Trigger"] = build_hx_trigger({}, close_modal=True)
        return response


class CohortRegistrationMessagingSettingsAction(
    RequiresActiveCohortMixin, RegistrationMessagingSettingsAction
):
    # Not the registration's own change permission: cohort admins hold that and
    # may not edit messaging settings.
    capability = CHANGE_COHORT
    blocked_phrase = "change the messaging settings of one of its course registrations"

    def is_offered(self, ctx: PanelContext) -> bool:
        return messaging_settings_apply() and RequiresActiveCohortMixin.is_offered(
            self, ctx
        )

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[CohortCourseRegistration]:
        return CohortCourseRegistration.objects.filter(
            cohort=cast(Cohort, ctx.instance), is_active=True
        ).select_related("cohort__organisation", "course")


class LearnerRegistrationMessagingSettingsAction(
    RequiresActiveLearnerMixin, RegistrationMessagingSettingsAction
):
    """The flag of the individual registration behind a learner course page, whose
    course progress record is `ctx.instance`."""

    # Not the registration's own change permission: cohort admins hold that and
    # may not edit messaging settings.
    capability = CHANGE_LEARNER
    blocked_phrase = (
        "change the messaging settings of one of their course registrations"
    )
    renders_in_footer = True
    row_param = None

    def permission_object(self, ctx: PanelContext) -> Model | None:
        return page_record(ctx).learner

    def record_is_active(self, ctx: PanelContext) -> bool:
        return page_record(ctx).learner.is_active

    def refuse_inactive(self, ctx: PanelContext) -> HttpResponse:
        return inactive_learner_response(
            ctx, page_record(ctx).learner, self.blocked_phrase
        )

    def get_row_object(self, ctx: PanelContext) -> Model:
        registration = page_registration(ctx)
        if registration is None:
            raise Http404("This run is not an individual registration")
        return registration

    def is_offered(self, ctx: PanelContext) -> bool:
        registration = page_registration(ctx)
        return (
            messaging_settings_apply()
            and self.record_is_active(ctx)
            and registration is not None
            and registration.is_active
            and registration.superseded_at is None
        )

    def _refusal(self, ctx: PanelContext) -> HttpResponse | None:
        """The refusal for a dialog left open over a restart or a deactivation."""
        registration = cast(LearnerCourseRegistration, self.get_row_object(ctx))
        refusal = replaced_registration_refusal(ctx)
        if refusal is None and not registration.is_active:
            return refusal_response(
                ctx,
                title="Registration deactivated",
                message="This registration is deactivated, so nothing was changed.",
            )
        return refusal

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        return self._refusal(ctx) or super().render_fragment(ctx)

    def handle_active_submit(self, ctx: PanelContext) -> HttpResponse:
        return self._refusal(ctx) or super().handle_active_submit(ctx)


COHORT_REGISTRATION_ROW_ACTIONS.append(CohortRegistrationMessagingSettingsAction)
LEARNER_COURSE_REGISTRATION_ACTIONS.append(LearnerRegistrationMessagingSettingsAction)

contribute_panel(
    OrganisationSettingsStack, "messaging", OrganisationMessagingSettingsPanel
)
contribute_panel(CohortSettingsStack, "messaging", CohortMessagingSettingsPanel)
contribute_panel(LearnerSettingsStack, "messaging", LearnerMessagingSettingsPanel)

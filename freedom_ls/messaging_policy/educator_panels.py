"""The messaging settings panels the educator interface shows its owners' pages."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import FormPanelAction, PanelAction
from panel_framework.context import PanelContext
from panel_framework.events import build_hx_trigger
from panel_framework.panels import FormPanel

from django import forms
from django.contrib import messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.loader import render_to_string

from freedom_ls.accounts.models import User
from freedom_ls.comms.config import config as comms_config
from freedom_ls.comms.messaging_loader import get_messaging_policy
from freedom_ls.educator_interface.contributions import (
    COHORT_REGISTRATION_ROW_ACTIONS,
    LEARNER_REGISTRATION_ROW_ACTIONS,
    contribute_panel,
)
from freedom_ls.educator_interface.events import COHORT_CHANGED, LEARNER_CHANGED
from freedom_ls.educator_interface.panels.cohort.actions import (
    RequiresActiveCohortMixin,
)
from freedom_ls.educator_interface.panels.cohort.instance_view import (
    CohortSettingsStack,
)
from freedom_ls.educator_interface.panels.learner.actions import (
    RequiresActiveLearnerMixin,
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
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import (
    CHANGE_COHORT,
    CHANGE_LEARNER,
    CHANGE_ORGANISATION_SETTINGS,
    NOT_SUPERSEDED,
)
from freedom_ls.messaging_policy.editing import save_messaging_settings
from freedom_ls.messaging_policy.forms import (
    CHOICE_LABELS,
    MessagingSettingsForm,
    describe_default,
)
from freedom_ls.messaging_policy.inherited import (
    MessagingConfigOwner,
    inherited_values,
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
                {
                    "field": form[flag],
                    "note": FLAG_NOTES.get(flag, ""),
                    "default_lines": cast(MessagingSettingsForm, form).default_lines[
                        flag
                    ],
                }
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
    """One radio group per flag with Save in the card footer. When the save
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

    def read_only_rows(self) -> list[dict[str, str | bool | list[str]]]:
        """Each flag's label, its stored choice and what it inherits, as text."""
        owner = cast(MessagingConfigOwner, self.instance)
        form = MessagingSettingsForm(owner, self.flags)
        return [
            {
                "label": str(form[flag].label),
                "choice": CHOICE_LABELS[MessagingFlag(str(form[flag].initial))],
                "inheriting": MessagingFlag(str(form[flag].initial))
                == MessagingFlag.INHERIT,
                "inherited": describe_default(inherited_values(owner, flag)),
                "default_lines": form.default_lines[flag],
                "note": FLAG_NOTES.get(flag, ""),
            }
            for flag in self.flags
        ]


class OrganisationMessagingSettingsPanel(MessagingSettingsPanel):
    model = Organisation
    capability = CHANGE_ORGANISATION_SETTINGS

    def get_actions(self) -> list[PanelAction]:
        return [SaveMessagingSettingsAction()]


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
    """The course-peer flag of one course registration, in a dialog opened from
    the registration's row. The registration travels as a `registration`
    parameter, narrowed by the subclass's `get_row_queryset`."""

    label = "Messaging settings"
    action_name = "registration_messaging_settings"
    renders_in_footer = False
    row_param = "registration"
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
                {
                    "field": form[flag],
                    "note": "",
                    "default_lines": cast(MessagingSettingsForm, form).default_lines[
                        flag
                    ],
                }
                for flag in self.flags
            ],
            "precedence_note": (
                "A learner's own messaging setting, set on their Settings tab, "
                "beats this one."
            ),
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
    # Not the registration's own change permission: cohort admins hold that and
    # may not edit messaging settings.
    capability = CHANGE_LEARNER
    blocked_phrase = (
        "change the messaging settings of one of their course registrations"
    )

    def is_offered(self, ctx: PanelContext) -> bool:
        return messaging_settings_apply() and RequiresActiveLearnerMixin.is_offered(
            self, ctx
        )

    def get_row_queryset(
        self, ctx: PanelContext
    ) -> QuerySet[LearnerCourseRegistration]:
        return LearnerCourseRegistration.objects.filter(
            NOT_SUPERSEDED, learner=cast(Learner, ctx.instance), is_active=True
        ).select_related("learner__user", "learner__organisation", "course")


COHORT_REGISTRATION_ROW_ACTIONS.append(CohortRegistrationMessagingSettingsAction)
LEARNER_REGISTRATION_ROW_ACTIONS.append(LearnerRegistrationMessagingSettingsAction)

contribute_panel(
    OrganisationSettingsStack, "messaging", OrganisationMessagingSettingsPanel
)
contribute_panel(CohortSettingsStack, "messaging", CohortMessagingSettingsPanel)
contribute_panel(LearnerSettingsStack, "messaging", LearnerMessagingSettingsPanel)

"""The helpers every educator action module shares: parameter readers, reason dialog base and picker titles."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import cast
from uuid import UUID

from panel_framework.actions import PanelAction, ReasonMixin, refusal_response
from panel_framework.context import PanelContext

from django import forms
from django.db.models import Model
from django.http import Http404, HttpRequest, HttpResponse

from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.forms import EducatorReasonForm
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.organisations.models import Organisation

__all__ = [
    "INACTIVE_COHORT_MESSAGE",
    "INACTIVE_LEARNER_MESSAGE",
    "INACTIVE_TITLE",
    "EducatorReasonMixin",
    "RequiresActiveRecordMixin",
    "_action_params",
    "_empty_message",
    "_picker_title",
    "_register_title",
    "_uuid_from",
    "inactive_cohort_response",
    "inactive_learner_response",
]


INACTIVE_TITLE = "{name} is inactive"
INACTIVE_COHORT_MESSAGE = (
    "The change was not made. Reactivate the cohort from its Settings "
    "tab to {blocked_phrase}."
)
INACTIVE_LEARNER_MESSAGE = (
    "The change was not made. Reactivate the learner from their Settings "
    "tab to {blocked_phrase}."
)


def _uuid_from(params: Mapping[str, str], name: str) -> UUID:
    try:
        return UUID(params.get(name, ""))
    except ValueError:
        raise Http404(f"No such {name}") from None


def _action_params(request: HttpRequest) -> Mapping[str, str]:
    """The parameters an action's trigger sent along: the form on a submit,
    the query string otherwise."""
    return request.POST if request.method == "POST" else request.GET


class EducatorReasonMixin(ReasonMixin):
    """A reason dialog that words its field the educator way."""

    reason_form_class = EducatorReasonForm


def _empty_message(form: forms.BaseForm, field_name: str, message: str) -> str | None:
    """`message` when the picker's field offers nothing, otherwise None."""
    queryset = cast(forms.ModelChoiceField, form.fields[field_name]).queryset
    return None if queryset is not None and queryset.exists() else message


def _picker_title[M: Model](
    form: forms.BaseForm,
    field_name: str,
    *,
    unchosen: str,
    chosen: Callable[[M], str],
) -> str:
    """The question a picker dialog asks: `chosen` names the valid choice the
    form holds, `unchosen` stands until there is one."""
    if form.is_bound and form.is_valid():
        return f"{chosen(cast(M, form.cleaned_data[field_name]))}?"
    return f"{unchosen}?"


def _register_title(
    form: forms.BaseForm, subject: str, organisation: Organisation
) -> str:
    """Title a register-for-a-course dialog for `subject` (a learner's or a
    cohort's name), naming the course once one is chosen, as `organisation`
    reads it."""

    def chosen(course: Course) -> str:
        return f"Register {subject} for {course.label_for(organisation)}"

    return _picker_title(
        form, "course", unchosen=f"Register {subject} for a course", chosen=chosen
    )


def inactive_cohort_response(
    ctx: PanelContext, cohort: Cohort, blocked_phrase: str
) -> HttpResponse:
    """The 422 fragment for a change aimed at an inactive cohort.
    `blocked_phrase` completes "Reactivate the cohort ... to" with what the
    refused action would have done, such as "deactivate it"."""
    return refusal_response(
        ctx,
        title=INACTIVE_TITLE.format(name=cohort),
        message=INACTIVE_COHORT_MESSAGE.format(blocked_phrase=blocked_phrase),
    )


def inactive_learner_response(
    ctx: PanelContext, learner: Learner, blocked_phrase: str
) -> HttpResponse:
    """The 422 fragment for a change aimed at an inactive learner.
    `blocked_phrase` completes "Reactivate the learner ... to" with what the
    refused action would have done."""
    return refusal_response(
        ctx,
        title=INACTIVE_TITLE.format(name=learner.user.display_name),
        message=INACTIVE_LEARNER_MESSAGE.format(blocked_phrase=blocked_phrase),
    )


class RequiresActiveRecordMixin(PanelAction):
    """Offers an action only while its record is active, and refuses a submit
    for an inactive one. Declared on PanelAction so the overrides type-check;
    list it before the action it guards in the bases. A subclass says how it
    reads `is_active` and which refusal it answers with, and sets
    `blocked_phrase`, the refused action in the words of "Reactivate the
    record to ..."; it has no default, so a subclass that forgets fails when
    it first refuses."""

    blocked_phrase: str

    def record_is_active(self, ctx: PanelContext) -> bool:
        raise NotImplementedError

    def refuse_inactive(self, ctx: PanelContext) -> HttpResponse:
        raise NotImplementedError

    def is_offered(self, ctx: PanelContext) -> bool:
        return self.record_is_active(ctx)

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        if not self.record_is_active(ctx):
            return self.refuse_inactive(ctx)
        return self.handle_active_submit(ctx)

    def handle_active_submit(self, ctx: PanelContext) -> HttpResponse:
        """The submit once the record is known to be active: the next
        handle_submit in the MRO. An action with no base submit of its own
        overrides this, never handle_submit, so the guard above stays the
        one place the refusal lives."""
        return super().handle_submit(ctx)

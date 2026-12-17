"""The actions an educator takes on one learner's deadlines from the learner course page."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import cast

from panel_framework.actions import ConfirmAction, refusal_response
from panel_framework.context import PanelContext
from panel_framework.forms import ReasonForm

from django.db.models import Model
from django.http import HttpResponse
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.base.date_display import days_text
from freedom_ls.deadlines.actions import (
    DeadlineActionError,
    pause_course,
    resume_course,
)
from freedom_ls.deadlines.resolver import CourseDeadlines, course_deadlines
from freedom_ls.educator_interface.forms import PauseCourseReasonForm
from freedom_ls.educator_interface.panels.common.actions import EducatorReasonMixin
from freedom_ls.educator_interface.panels.common.registration_actions import (
    registration_changed_response,
)
from freedom_ls.learner_management.capabilities import CHANGE_DEADLINES
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import is_earlier_run

__all__ = [
    "NOT_OFFERED_MESSAGE",
    "STALE_MESSAGE",
    "DeadlineActionMixin",
    "PauseCourse",
    "ResumeCourse",
    "record_deadlines",
]

STALE_MESSAGE = "The deadlines changed since you opened this."
NOT_OFFERED_MESSAGE = "This is not available for this course now."
POSTED_STATE = "deadline_state"


def record_deadlines(ctx: PanelContext, record: CourseProgress) -> CourseDeadlines:
    """The record's deadlines, pause and extensions, read once per request: the panels
    and every action on the page share them."""
    return ctx.once(("course_deadlines", record.pk), lambda: course_deadlines(record))


class DeadlineActionMixin(EducatorReasonMixin, ConfirmAction):
    """What every learner deadline action shares: the record it acts on, who may act,
    when it is offered, the stale-state guard and the answer after a change."""

    capability = CHANGE_DEADLINES
    reason_required = False
    stale_guarded = True

    def course_progress(self, ctx: PanelContext) -> CourseProgress:
        return cast(CourseProgress, ctx.instance)

    def deadlines(self, ctx: PanelContext) -> CourseDeadlines:
        return record_deadlines(ctx, self.course_progress(ctx))

    def permission_object(self, ctx: PanelContext) -> Model | None:
        # A Learner scope lets cohort grants pass through the learner's memberships.
        return self.course_progress(ctx).learner

    def is_offered(self, ctx: PanelContext) -> bool:
        record = self.course_progress(ctx)
        return (
            record.completed_time is None
            and not ctx.once(("earlier_run", record.pk), lambda: is_earlier_run(record))
            and ctx.request.user.pk != record.learner.user_id
        )

    def current_state(self, ctx: PanelContext) -> str:
        """The record's open pause and latest extension, as the dialog saw them. A submit
        whose posted value differs was made against a dialog opened before a change."""
        deadlines = self.deadlines(ctx)
        pause = deadlines.pause.pk if deadlines.pause else ""
        latest = deadlines.extensions[0].pk if deadlines.extensions else ""
        return f"{pause}:{latest}"

    def get_hidden_fields(self, ctx: PanelContext) -> dict[str, str]:
        fields = super().get_hidden_fields(ctx)
        if self.stale_guarded:
            # A re-render after a refused submit keeps the state the dialog opened on.
            fields[POSTED_STATE] = ctx.request.POST.get(
                POSTED_STATE, self.current_state(ctx)
            )
        return fields

    def is_stale(self, ctx: PanelContext) -> bool:
        return self.stale_guarded and (
            ctx.request.POST.get(POSTED_STATE) != self.current_state(ctx)
        )

    def refused_title(self) -> str:
        return f"{self.label} not done"

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        if not self.is_offered(ctx):
            return refusal_response(
                ctx, title=self.refused_title(), message=NOT_OFFERED_MESSAGE
            )
        return super().render_fragment(ctx)

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        if self.is_stale(ctx):
            return refusal_response(
                ctx, title=self.refused_title(), message=STALE_MESSAGE
            )
        if not self.is_offered(ctx):
            return refusal_response(
                ctx, title=self.refused_title(), message=NOT_OFFERED_MESSAGE
            )
        return super().handle_submit(ctx)

    def apply_change(
        self, ctx: PanelContext, cleaned_data: Mapping[str, object]
    ) -> None:
        """Make the change a confirmed submit asks for. Raises `DeadlineActionError`
        when the service refuses it."""
        raise NotImplementedError

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        form = self.get_reason_form(ctx, ctx.request.POST)
        form.is_valid()
        try:
            self.apply_change(ctx, form.cleaned_data)
        except DeadlineActionError as error:
            return refusal_response(ctx, title=self.refused_title(), message=str(error))
        return registration_changed_response(self.course_progress(ctx).learner)

    def get_context_data(self, ctx: PanelContext) -> dict[str, object]:
        return {
            **super().get_context_data(ctx),
            "learner_name": self.course_progress(ctx).learner.user.display_name,
        }


class PauseCourse(DeadlineActionMixin):
    """Stops the learner's clock on the course, from an optional date to resume on."""

    label = confirm_label = "Pause course"
    action_name = "pause_course"
    renders_in_header = True
    loading_text = "Pausing…"
    template_name = "educator_interface/modal/deadline_pause.html"

    def is_offered(self, ctx: PanelContext) -> bool:
        return super().is_offered(ctx) and self.deadlines(ctx).pause is None

    def get_reason_form(
        self, ctx: PanelContext, data: Mapping[str, str] | None = None
    ) -> ReasonForm:
        zone = self.deadlines(ctx).zone
        return PauseCourseReasonForm(data, zone_name=zone.key)

    def apply_change(
        self, ctx: PanelContext, cleaned_data: Mapping[str, object]
    ) -> None:
        pause_course(
            self.course_progress(ctx),
            actor=cast(User, ctx.request.user),
            reason=ctx.reason,
            planned_resume_on=cast(
                "date | None", cleaned_data.get("planned_resume_on")
            ),
        )


class ResumeCourse(DeadlineActionMixin):
    """Ends the learner's open pause and moves their deadlines by the days it lasted."""

    label = confirm_label = "Resume course"
    action_name = "resume_course"
    renders_in_header = True
    loading_text = "Resuming…"
    template_name = "educator_interface/modal/deadline_resume.html"

    def is_offered(self, ctx: PanelContext) -> bool:
        return super().is_offered(ctx) and self.deadlines(ctx).pause is not None

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        pause = self.deadlines(ctx).pause
        if pause is None:
            return {"days_text": days_text(0)}
        zone = self.deadlines(ctx).zone
        return {"days_text": days_text(pause.paused_days(timezone.now(), zone))}

    def apply_change(
        self, ctx: PanelContext, cleaned_data: Mapping[str, object]
    ) -> None:
        resume_course(
            self.course_progress(ctx),
            actor=cast(User, ctx.request.user),
            reason=ctx.reason,
        )

"""The actions an educator takes on one learner's deadlines from the learner course page."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import cast
from uuid import UUID
from zoneinfo import ZoneInfo

from panel_framework.actions import ConfirmAction, changed_response, refusal_response
from panel_framework.context import PanelContext
from panel_framework.forms import ReasonForm

from django.core.exceptions import ValidationError
from django.db.models import Model, QuerySet
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.base.date_display import days_text, display_date
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.deadlines.actions import (
    DeadlineActionError,
    extend_deadline,
    pause_course,
    resume_course,
    revoke_extension,
)
from freedom_ls.deadlines.forms import USE_DEFAULT, DeadlineValueForm
from freedom_ls.deadlines.models import (
    DeadlineExtension,
    DeadlineKind,
    ExtensionTarget,
    LearnerDeadlineOverride,
)
from freedom_ls.deadlines.overrides import (
    clear_learner_deadline_override,
    set_learner_deadline_override,
)
from freedom_ls.deadlines.queries import layers_beneath
from freedom_ls.deadlines.resolver import (
    CourseDeadlines,
    DeadlineLayer,
    DeadlineSource,
    DeadlineValue,
    ResolvedDeadline,
    course_deadlines,
)
from freedom_ls.educator_interface.forms import (
    ExtendDeadlineReasonForm,
    PauseCourseReasonForm,
)
from freedom_ls.educator_interface.panels.common.actions import (
    EducatorReasonMixin,
    _action_params,
)
from freedom_ls.educator_interface.panels.common.registration_actions import (
    registration_changed_response,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.learner_management.capabilities import CHANGE_DEADLINES
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import NOT_SUPERSEDED, cohorts_visible_to
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import (
    completed_collection_item_ids,
    course_progress_for,
    is_earlier_run,
)
from freedom_ls.site_aware_models.time_zones import site_zone_text

__all__ = [
    "NOT_OFFERED_MESSAGE",
    "SOURCE_LABELS",
    "STALE_MESSAGE",
    "TIME_LIMIT_LABEL",
    "DeadlineActionMixin",
    "ExtendDeadline",
    "ExtendDeadlineForRow",
    "PauseCourse",
    "RegistrationExtendDeadline",
    "RegistrationPauseCourse",
    "RegistrationResumeCourse",
    "RegistrationRowDeadlineMixin",
    "ResumeCourse",
    "RevokeExtension",
    "SetDeadline",
    "deadline_value_text",
    "default_line",
    "extension_target_label",
    "record_deadlines",
]

SOURCE_LABELS = {
    DeadlineSource.CONTENT: "Course default",
    DeadlineSource.COHORT_REGISTRATION: "Cohort",
    DeadlineSource.LEARNER: "This learner",
}

TIME_LIMIT_PARAM = "time_limit"
TIME_LIMIT_LABEL = "Time limit"
DEADLINE_PARAM = "deadline"
PREVIEW_PARAM = "preview"
STALE_MESSAGE = "The deadlines changed since you opened this."
NOT_OFFERED_MESSAGE = "This is not available for this course now."
POSTED_STATE = "deadline_state"


def record_deadlines(ctx: PanelContext, record: CourseProgress) -> CourseDeadlines:
    """The record's deadlines, pause and extensions, read once per request: the panels
    and every action on the page share them."""
    return ctx.once(("course_deadlines", record.pk), lambda: course_deadlines(record))


def extension_target_label(
    extension: DeadlineExtension, titles: Mapping[UUID, str]
) -> str:
    """What an extension moves: the item's title, "Time limit" or "Whole course". An item
    the course no longer lists is labelled by its id."""
    if extension.target_kind == ExtensionTarget.TIME_LIMIT:
        return TIME_LIMIT_LABEL
    if extension.target_kind == ExtensionTarget.COURSE:
        return str(ExtensionTarget.COURSE.label)
    item_id = cast(UUID, extension.collection_item_id)
    return titles.get(item_id, str(item_id))


def is_active_record(record: CourseProgress) -> bool:
    """Whether the record's learner and the registration it runs under are both active."""
    registration = record.learner_registration or record.cohort_registration
    return (
        record.learner.is_active and registration is not None and registration.is_active
    )


class DeadlineActionMixin(EducatorReasonMixin, ConfirmAction):
    """What every learner deadline action shares: the record it acts on, who may act,
    when it is offered, the stale-state guard and the answer after a change."""

    capability = CHANGE_DEADLINES
    reason_required = False
    stale_guarded = True
    # A retired course is closed to the learner, so only an action that ends or takes back
    # an earlier change stays on offer.
    offered_on_retired_course = False
    # An inactive learner or registration is skipped by the bulk extend, so the actions
    # that give more time are not offered for one either.
    offered_when_inactive = True

    def course_progress(self, ctx: PanelContext) -> CourseProgress:
        return cast(CourseProgress, ctx.instance)

    def deadlines(self, ctx: PanelContext) -> CourseDeadlines:
        return record_deadlines(ctx, self.course_progress(ctx))

    def course_items(self, ctx: PanelContext) -> dict[UUID, ContentCollectionItem]:
        record = self.course_progress(ctx)
        return {
            item.pk: item
            for item in record.course.viewable_collection_items(include_retired=True)
        }

    def deadline_item(
        self, ctx: PanelContext, value: str
    ) -> ContentCollectionItem | None:
        """The item a row's `deadline` parameter names, or None for the time limit. Anything
        that is not the time limit or an item of the record's course is a 404."""
        if value == TIME_LIMIT_PARAM:
            return None
        try:
            item_id = UUID(value)
        except ValueError:
            raise Http404("No such deadline") from None
        item = self.course_items(ctx).get(item_id)
        if item is None:
            raise Http404("No such deadline")
        return item

    def permission_object(self, ctx: PanelContext) -> Model | None:
        # A Learner scope lets cohort grants pass through the learner's memberships.
        return self.course_progress(ctx).learner

    def is_offered(self, ctx: PanelContext) -> bool:
        record = self.course_progress(ctx)
        return (
            record.completed_time is None
            and (self.offered_on_retired_course or not record.course.is_retired)
            and (self.offered_when_inactive or is_active_record(record))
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

    def refused_form_response(
        self, ctx: PanelContext, message: str, **context: object
    ) -> HttpResponse:
        """The dialog re-rendered with 422 and the service's message above the form,
        keeping what was entered, so the educator can correct it and submit again."""
        reason_form = self.get_reason_form(ctx, ctx.request.POST)
        reason_form.is_valid()
        html = render_to_string(
            self.get_fragment_template_name(),
            {
                **self.get_context_data(ctx),
                "reason_form": reason_form,
                "refusal": message,
                **context,
            },
            request=ctx.request,
        )
        return HttpResponse(html, status=422)

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        form = self.get_reason_form(ctx, ctx.request.POST)
        form.is_valid()
        try:
            self.apply_change(ctx, form.cleaned_data)
        except DeadlineActionError as error:
            return self.refused_form_response(ctx, str(error))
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
    offered_when_inactive = False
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
    offered_on_retired_course = True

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


@dataclass(frozen=True)
class ExtensionPreview:
    """What an extension would do to one deadline, before it is made."""

    before: str
    after: str


def _moved_by(due_at: datetime, days: int, zone: ZoneInfo) -> datetime:
    """`due_at` `days` calendar days later in the zone, keeping its time of day."""
    local = due_at.astimezone(zone)
    return datetime.combine(
        local.date() + timedelta(days=days), local.timetz().replace(tzinfo=None), zone
    )


def extension_preview(
    due_at: datetime | None,
    zone: ZoneInfo,
    *,
    days: int | None,
    requested_date: date | None,
) -> ExtensionPreview | None:
    """The deadline now and after the extension, each with its zone. None when the target
    has no deadline or the days or date give no later one."""
    if due_at is None:
        return None
    if requested_date is not None:
        days = (requested_date - due_at.astimezone(zone).date()).days
    if days is None or days < 1:
        return None
    return ExtensionPreview(
        before=site_zone_text(due_at.astimezone(zone)),
        after=site_zone_text(_moved_by(due_at, days, zone)),
    )


class ExtendDeadline(DeadlineActionMixin):
    """Adds days to one deadline, the time limit or every unmet deadline of the record.
    From the panel header it opens on the whole course. The dialog shows the deadline
    before and after, and the page posts the same form with `preview` set to refresh
    that line as the educator types."""

    label = confirm_label = "Extend deadline"
    offered_when_inactive = False
    action_name = "extend_deadline"
    renders_in_header = True
    loading_text = "Extending…"
    confirm_variant = "primary"
    template_name = "educator_interface/modal/deadline_extend.html"
    preview_template_name = "educator_interface/partials/deadline_extend_preview.html"

    def initial_target(self, ctx: PanelContext) -> str:
        """The target the dialog opens on, from the row's `deadline` parameter."""
        value = _action_params(ctx.request).get(DEADLINE_PARAM, "")
        if not value:
            return ExtensionTarget.COURSE
        item = self.deadline_item(ctx, value)
        if item is None:
            return ExtensionTarget.TIME_LIMIT
        return f"{ExtensionTarget.COLLECTION_ITEM}:{item.pk}"

    def target_choices(self, ctx: PanelContext) -> list[tuple[str, str]]:
        """Whole course, the time limit when there is one, then each item with a deadline."""
        deadlines = self.deadlines(ctx)
        choices = [(ExtensionTarget.COURSE.value, ExtensionTarget.COURSE.label)]
        if deadlines.time_limit.due_at is not None:
            choices.append(
                (ExtensionTarget.TIME_LIMIT.value, ExtensionTarget.TIME_LIMIT.label)
            )
        for item_id, item in self.course_items(ctx).items():
            resolved = deadlines.items.get(item_id)
            if resolved is not None and resolved.due_at is not None:
                title = item.child.title if item.child is not None else str(item_id)
                choices.append((f"{ExtensionTarget.COLLECTION_ITEM}:{item_id}", title))
        return choices

    def get_reason_form(
        self, ctx: PanelContext, data: Mapping[str, str] | None = None
    ) -> ReasonForm:
        return ExtendDeadlineReasonForm(
            data,
            target_choices=self.target_choices(ctx),
            initial_target=self.initial_target(ctx),
        )

    def get_hidden_fields(self, ctx: PanelContext) -> dict[str, str]:
        fields = super().get_hidden_fields(ctx)
        value = _action_params(ctx.request).get(DEADLINE_PARAM)
        if value:
            self.initial_target(ctx)
            fields[DEADLINE_PARAM] = value
        return fields

    def _target(
        self, ctx: PanelContext, value: str
    ) -> tuple[str, ContentCollectionItem | None]:
        kind, _, item_id = value.partition(":")
        if kind != ExtensionTarget.COLLECTION_ITEM:
            return kind, None
        return kind, self.course_items(ctx).get(UUID(item_id))

    def _target_due_at(
        self, ctx: PanelContext, kind: str, item: ContentCollectionItem | None
    ) -> datetime | None:
        deadlines = self.deadlines(ctx)
        if kind == ExtensionTarget.TIME_LIMIT:
            return deadlines.time_limit.due_at
        if item is not None and (resolved := deadlines.items.get(item.pk)):
            return resolved.due_at
        return None

    def preview_response(self, ctx: PanelContext) -> HttpResponse:
        """The preview line for the form as posted, empty while the form is not complete."""
        form = self.get_reason_form(ctx, ctx.request.POST)
        preview: ExtensionPreview | None = None
        course_days: int | None = None
        if form.is_valid():
            kind, item = self._target(ctx, str(form.cleaned_data["target"]))
            days = cast("int | None", form.cleaned_data["days"])
            if kind == ExtensionTarget.COURSE:
                course_days = days
            else:
                preview = extension_preview(
                    self._target_due_at(ctx, kind, item),
                    self.deadlines(ctx).zone,
                    days=days,
                    requested_date=cast(
                        "date | None", form.cleaned_data.get("requested_date")
                    ),
                )
        return HttpResponse(
            render_to_string(
                self.preview_template_name,
                {
                    "action_url": self.get_action_url(ctx),
                    "preview": preview,
                    "course_days": course_days,
                },
                request=ctx.request,
            )
        )

    def get_context_data(self, ctx: PanelContext) -> dict[str, object]:
        context = super().get_context_data(ctx)
        context["preview_template_name"] = self.preview_template_name
        context["preview"] = None
        return context

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        if ctx.request.POST.get(PREVIEW_PARAM) and self.is_offered(ctx):
            return self.preview_response(ctx)
        return super().handle_submit(ctx)

    def apply_change(
        self, ctx: PanelContext, cleaned_data: Mapping[str, object]
    ) -> None:
        kind, item = self._target(ctx, str(cleaned_data["target"]))
        extend_deadline(
            self.course_progress(ctx),
            actor=cast(User, ctx.request.user),
            reason=ctx.reason,
            target_kind=kind,
            collection_item=item,
            days=cast("int | None", cleaned_data["days"]),
            requested_date=cast("date | None", cleaned_data.get("requested_date")),
        )


class ExtendDeadlineForRow(ExtendDeadline):
    """Extend deadline from one row of the Deadlines table: the dialog opens on that row's
    deadline. Each row's trigger carries the row in a `deadline` parameter."""

    action_name = "extend_deadline_row"
    renders_in_header = False
    renders_in_footer = False


class RevokeExtension(DeadlineActionMixin):
    """Takes one extension back. The row stays, marked revoked, and the deadline goes
    back by its days. A row of the Extensions table names the extension."""

    label = confirm_label = "Revoke"
    action_name = "revoke_extension"
    renders_in_footer = False
    row_param = "extension"
    loading_text = "Revoking…"
    confirm_variant = "error"
    template_name = "educator_interface/modal/deadline_revoke.html"
    offered_on_retired_course = True

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[DeadlineExtension]:
        return DeadlineExtension.objects.filter(
            course_progress=self.course_progress(ctx), revoked_at__isnull=True
        ).select_related("collection_item")

    def extension(self, ctx: PanelContext) -> DeadlineExtension:
        return cast(DeadlineExtension, self.get_row_object(ctx))

    def refused_title(self) -> str:
        return "Extension not revoked"

    def _titles(self, ctx: PanelContext) -> dict[UUID, str]:
        return {
            item.pk: item.child.title if item.child is not None else str(item.pk)
            for item in self.course_progress(ctx).course.viewable_collection_items(
                include_retired=True
            )
        }

    def _target_deadline(
        self, ctx: PanelContext, extension: DeadlineExtension
    ) -> ResolvedDeadline | None:
        """The deadline the extension moves. None for the whole course, which has no
        single deadline."""
        deadlines = self.deadlines(ctx)
        if extension.target_kind == ExtensionTarget.TIME_LIMIT:
            return deadlines.time_limit
        if extension.collection_item_id is not None:
            return deadlines.items.get(extension.collection_item_id)
        return None

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        extension = self.extension(ctx)
        zone = self.deadlines(ctx).zone
        resolved = self._target_deadline(ctx, extension)
        restored = None
        becomes_overdue = False
        if resolved is not None and resolved.due_at is not None:
            back = _moved_by(resolved.due_at, -extension.days, zone)
            restored = ExtensionPreview(
                before=site_zone_text(resolved.due_at.astimezone(zone)),
                after=site_zone_text(back),
            )
            met = extension.collection_item_id in completed_collection_item_ids(
                self.course_progress(ctx)
            )
            becomes_overdue = back < timezone.now() and not met
        return {
            "days_text": days_text(extension.days),
            "target_label": extension_target_label(extension, self._titles(ctx)),
            "restored": restored,
            "becomes_overdue": becomes_overdue,
        }

    def get_title(self, ctx: PanelContext) -> str:
        extension = self.extension(ctx)
        return (
            f"Revoke the {days_text(extension.days)} extension on "
            f"{extension_target_label(extension, self._titles(ctx))}?"
        )

    def apply_change(
        self, ctx: PanelContext, cleaned_data: Mapping[str, object]
    ) -> None:
        revoke_extension(
            self.extension(ctx), actor=cast(User, ctx.request.user), reason=ctx.reason
        )


NO_DEADLINE_TEXT = "No deadline"


def deadline_value_text(value: DeadlineValue | None) -> str:
    """A deadline value as an educator reads it: a date, "N days after registration" or
    "No deadline", with the time of day when the value sets one."""
    if value is None or value.kind == DeadlineKind.NONE:
        return NO_DEADLINE_TEXT
    if value.kind == DeadlineKind.FIXED and value.due_date is not None:
        text = display_date(value.due_date)
    else:
        text = f"{days_text(value.due_days_after_registration or 0)} after registration"
    return f"{text}, {value.due_time:%H:%M}" if value.due_time else text


def default_line(layers: Sequence[DeadlineLayer]) -> str:
    """ "Default: <value> (<source>)" for the first layer of `layers` that holds a value,
    which is what applies when no override is set."""
    for layer in layers:
        if layer.value is not None:
            return (
                f"Default: {deadline_value_text(layer.value)} "
                f"({SOURCE_LABELS[layer.source]})"
            )
    return f"Default: {NO_DEADLINE_TEXT} ({SOURCE_LABELS[DeadlineSource.CONTENT]})"


def override_initial(row: LearnerDeadlineOverride | None) -> dict[str, object]:
    """The `DeadlineValueForm` initial data for an override row, or for "Use default" when
    there is none."""
    if row is None:
        return {"choice": USE_DEFAULT}
    return {
        "choice": row.kind,
        "due_date": row.due_date,
        "due_time": row.due_time,
        "due_days_after_registration": row.due_days_after_registration,
    }


class SetDeadline(DeadlineActionMixin):
    """Replaces one deadline of the record with a date, a number of days after
    registration or no deadline, or hands it back to the default beneath. The row's
    `deadline` parameter names the deadline: an item of the record's course or
    `time_limit`. The last save wins, so the dialog carries no stale-state guard."""

    label = confirm_label = "Set deadline"
    action_name = "set_deadline"
    renders_in_footer = False
    stale_guarded = False
    loading_text = "Saving…"
    template_name = "educator_interface/modal/deadline_override.html"

    def row_item(self, ctx: PanelContext) -> ContentCollectionItem | None:
        """The row's item, None for the time limit. A missing or unknown row is a 404."""
        value = _action_params(ctx.request).get(DEADLINE_PARAM, "")
        if not value:
            raise Http404("No such deadline")
        return self.deadline_item(ctx, value)

    def row_label(self, ctx: PanelContext) -> str:
        item = self.row_item(ctx)
        if item is None:
            return TIME_LIMIT_LABEL
        return item.child.title if item.child is not None else str(item.pk)

    def current_override(self, ctx: PanelContext) -> LearnerDeadlineOverride | None:
        return LearnerDeadlineOverride.objects.filter(
            course_progress=self.course_progress(ctx),
            collection_item=self.row_item(ctx),
        ).first()

    def get_title(self, ctx: PanelContext) -> str:
        return "Deadline override"

    def get_hidden_fields(self, ctx: PanelContext) -> dict[str, str]:
        fields = super().get_hidden_fields(ctx)
        self.row_item(ctx)
        fields[DEADLINE_PARAM] = _action_params(ctx.request)[DEADLINE_PARAM]
        return fields

    def get_value_form(
        self, ctx: PanelContext, data: Mapping[str, str] | None = None
    ) -> DeadlineValueForm:
        return DeadlineValueForm(
            data,
            is_time_limit=self.row_item(ctx) is None,
            zone_name=self.deadlines(ctx).zone.key,
            initial=override_initial(self.current_override(ctx)),
        )

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        record = self.course_progress(ctx)
        beneath = LearnerDeadlineOverride(
            site=record.site,
            course_progress=record,
            collection_item=self.row_item(ctx),
        )
        current = self.current_override(ctx)
        return {
            "row_label": self.row_label(ctx),
            "default_text": default_line(layers_beneath(beneath)),
            "value_form": self.get_value_form(ctx),
            "current_reason": current.reason if current else "",
        }

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        value_form = self.get_value_form(ctx, ctx.request.POST)
        if not value_form.is_valid():
            reason_form = self.get_reason_form(ctx, ctx.request.POST)
            reason_form.is_valid()
            context = {
                **self.get_context_data(ctx),
                "value_form": value_form,
                "reason_form": reason_form,
            }
            return HttpResponse(
                render_to_string(
                    self.get_fragment_template_name(), context, request=ctx.request
                ),
                status=422,
            )
        record = self.course_progress(ctx)
        item = self.row_item(ctx)
        actor = cast(User, ctx.request.user)
        value = cast("DeadlineValue | None", value_form.cleaned_data["value"])
        try:
            if value is None:
                changed = clear_learner_deadline_override(
                    record, item, actor=actor, reason=ctx.reason
                )
            else:
                changed = set_learner_deadline_override(
                    record, item, value, actor=actor, reason=ctx.reason
                )
        except DeadlineActionError as error:
            return self.refused_form_response(ctx, str(error), value_form=value_form)
        if not changed:
            return changed_response({})
        return registration_changed_response(record.learner)


class RegistrationRowDeadlineMixin(DeadlineActionMixin):
    """Points a deadline action at a row of the learner's Registrations card. The row is a
    registration of the learner, individual or through a cohort, and the record acted on is
    the learner's current run of that registration's course. A registration of anyone else,
    or one with no current record, is a 404."""

    row_param = "registration"
    renders_in_header = False
    renders_in_footer = False

    def permission_object(self, ctx: PanelContext) -> Model | None:
        # The panel asks before any row is named, so permission rests on the learner.
        return ctx.instance

    def is_offered(self, ctx: PanelContext) -> bool:
        """Whether the action applies to the row the request names. The panel asks before
        any row is named, and answers yes: the dialog and the submit ask again with the row."""
        if not (
            ctx.request.POST.get(self.row_param) or ctx.request.GET.get(self.row_param)
        ):
            return True
        return super().is_offered(ctx)

    def get_row_queryset(
        self, ctx: PanelContext
    ) -> QuerySet[LearnerCourseRegistration]:
        return LearnerCourseRegistration.objects.filter(
            NOT_SUPERSEDED, learner=ctx.instance
        ).select_related("course")

    def get_row_object(self, ctx: PanelContext) -> Model:
        """The registration the row parameter names: an individual one, else one the
        learner holds through a cohort."""
        try:
            return super().get_row_object(ctx)
        except Http404:
            value = ctx.request.POST.get(self.row_param, "") or ctx.request.GET.get(
                self.row_param, ""
            )
            request = cast(OrganisationScopedRequest, ctx.request)
            # Only the cohort rows the card lists: active cohorts the educator can see.
            cohort_registrations = CohortCourseRegistration.objects.filter(
                cohort__in=cohorts_visible_to(request.user, request.organisation),
                cohort__is_active=True,
                cohort__cohortmembership__learner=ctx.instance,
            ).select_related("course")
            try:
                registration: Model = get_object_or_404(cohort_registrations, pk=value)
            except (ValueError, ValidationError):
                raise Http404 from None
            return registration

    def course_progress(self, ctx: PanelContext) -> CourseProgress:
        registration = cast(
            "LearnerCourseRegistration | CohortCourseRegistration",
            self.get_row_object(ctx),
        )
        learner = cast(Learner, ctx.instance)

        def load() -> CourseProgress:
            record = course_progress_for(learner.user, registration.course)
            if record is None or record.learner_id != learner.pk:
                raise Http404("No such record")
            return record

        return cast(
            CourseProgress, ctx.once(("registration_record", registration.pk), load)
        )


class RegistrationExtendDeadline(RegistrationRowDeadlineMixin, ExtendDeadline):
    """Extend deadline from the Registrations card: the whole course or the time limit,
    by days."""

    action_name = "registration_extend_deadline"

    def target_choices(self, ctx: PanelContext) -> list[tuple[str, str]]:
        return [
            choice
            for choice in super().target_choices(ctx)
            if choice[0] in (ExtensionTarget.COURSE, ExtensionTarget.TIME_LIMIT)
        ]

    def get_reason_form(
        self, ctx: PanelContext, data: Mapping[str, str] | None = None
    ) -> ReasonForm:
        form = super().get_reason_form(ctx, data)
        del form.fields["requested_date"]
        return form


class RegistrationPauseCourse(RegistrationRowDeadlineMixin, PauseCourse):
    action_name = "registration_pause_course"
    renders_in_header = False


class RegistrationResumeCourse(RegistrationRowDeadlineMixin, ResumeCourse):
    action_name = "registration_resume_course"
    renders_in_header = False

"""The actions an educator takes on a cohort's deadlines from the cohort Courses tab."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from panel_framework.actions import (
    ConfirmAction,
    PanelAction,
    changed_response,
    count_noun,
    field_error_count,
    refusal_response,
)
from panel_framework.bulk_actions import (
    BackgroundRun,
    BulkResult,
    ConfirmationWording,
)
from panel_framework.context import PanelContext
from panel_framework.events import build_hx_trigger
from panel_framework.forms import ReasonForm

from django.core.exceptions import NON_FIELD_ERRORS
from django.db import transaction
from django.db.models import QuerySet
from django.http import HttpResponse
from django.shortcuts import render
from django.template.loader import render_to_string

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.deadlines.actions import DeadlineActionError
from freedom_ls.deadlines.capabilities import CHANGE_DEADLINES
from freedom_ls.deadlines.forms import DeadlineValueForm
from freedom_ls.deadlines.models import CohortDeadlineOverride
from freedom_ls.deadlines.overrides import (
    clear_cohort_deadline_override,
    set_cohort_deadline_override,
)
from freedom_ls.deadlines.resolver import (
    DeadlineLayer,
    DeadlineSource,
    DeadlineValue,
    content_defaults_for_course,
    time_limit_value,
)
from freedom_ls.educator_interface.events import COHORT_CHANGED, REGISTRATION_CHANGED
from freedom_ls.educator_interface.forms import ExtendDaysForm, course_target
from freedom_ls.educator_interface.panels.cohort.actions import (
    RequiresActiveCohortMixin,
)
from freedom_ls.educator_interface.panels.common.actions import EducatorReasonMixin
from freedom_ls.educator_interface.panels.learner.bulk_actions import (
    ExtendDeadlineBulkAction,
)
from freedom_ls.educator_interface.panels.learner.deadline_actions import (
    TIME_LIMIT_LABEL,
    default_line,
    override_initial,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
)
from freedom_ls.learner_management.queries import registerable_courses
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import earlier_run_expression
from freedom_ls.site_aware_models.time_zones import site_time_zone

__all__ = [
    "COHORT_COURSES_TABLE_KEY",
    "EditCohortDeadlines",
    "ExtendDeadlinesForCohort",
    "current_learners_through",
]

TIME_LIMIT_PREFIX = "time_limit"
#: The cohort Courses tab's table, which files the runs Extend for cohort records.
COHORT_COURSES_TABLE_KEY = "cohort_courses"


def _current_runs(
    registration: CohortCourseRegistration,
) -> QuerySet[CourseProgress]:
    return CourseProgress.objects.filter(cohort_registration=registration).exclude(
        earlier_run_expression()
    )


def current_learners_through(
    registration: CohortCourseRegistration,
) -> QuerySet[Learner]:
    """The active members of the cohort whose current run of the course came through
    this registration. A run a restart closed does not count, and neither does a
    learner who has left the cohort."""
    return Learner.objects.filter(
        is_active=True,
        cohortmembership__cohort=registration.cohort,
        course_progress_records__in=_current_runs(registration),
    ).distinct()


def _learners_with_their_own_override(registration: CohortCourseRegistration) -> int:
    """How many current learners hold a learner override on the course, which the cohort
    deadlines do not replace."""
    runs_with_override = _current_runs(registration).filter(
        deadline_overrides__isnull=False
    )
    return (
        current_learners_through(registration)
        .filter(course_progress_records__in=runs_with_override)
        .count()
    )


@dataclass
class OverrideRow:
    """One deadline the dialog sets: a dated item or the time limit."""

    label: str
    # None for the time limit.
    collection_item: ContentCollectionItem | None
    default_text: str
    form: DeadlineValueForm


def _add_row_errors(reason_form: ReasonForm, rows: list[OverrideRow]) -> None:
    """Files each row's field errors on the reason form too, which is what the
    dialog's error summary is drawn and counted from."""
    for row in rows:
        for name, errors in row.form.errors.items():
            if name != NON_FIELD_ERRORS:
                reason_form.errors[row.form.add_prefix(name)] = errors


class CohortRegistrationDeadlineMixin(PanelAction):
    """A deadline action on one of the cohort's active course registrations, which
    travels as a `registration` parameter, asking `change_deadlines` of the cohort.
    Declared on PanelAction so the overrides type-check; list it before the action in
    the bases."""

    renders_in_footer = False
    row_param = "registration"
    capability = CHANGE_DEADLINES

    def permission_object(self, ctx: PanelContext) -> Cohort:
        return cast(Cohort, ctx.instance)

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[CohortCourseRegistration]:
        # A retired course is closed to its learners, so its deadlines no longer move.
        return (
            cast(Cohort, ctx.instance)
            .course_registrations.filter(
                is_active=True, course__retired_at__isnull=True
            )
            .select_related("cohort__organisation", "course", "site")
        )

    def registration(self, ctx: PanelContext) -> CohortCourseRegistration:
        return cast(CohortCourseRegistration, self.get_row_object(ctx))

    def nothing_to_change(
        self, ctx: PanelContext, registration: CohortCourseRegistration
    ) -> HttpResponse:
        return refusal_response(
            ctx,
            title="Nothing to change",
            message=(
                "No learners are registered through this cohort for "
                f"{registration.course.title} yet."
            ),
        )


class EditCohortDeadlines(
    EducatorReasonMixin,
    CohortRegistrationDeadlineMixin,
    RequiresActiveCohortMixin,
    ConfirmAction,
):
    """Sets, changes or removes the cohort's deadline for each dated item of one course and
    for its time limit, all in one save. A learner's own override still wins over what is
    set here."""

    label = "Edit deadlines"
    confirm_label = "Save deadlines"
    action_name = "edit_cohort_deadlines"
    reason_required = False
    loading_text = "Saving…"
    blocked_phrase = "edit its deadlines"
    template_name = "educator_interface/modal/cohort_edit_deadlines.html"

    def get_title(self, ctx: PanelContext) -> str:
        return f"Edit deadlines for {self.registration(ctx).course.title}"

    def rows(
        self, ctx: PanelContext, data: Mapping[str, str] | None = None
    ) -> list[OverrideRow]:
        """A row for every item that has a content default or a cohort override, then the
        time limit, each form bound to `data` when it is given."""
        registration = self.registration(ctx)
        course = registration.course
        zone_name = str(site_time_zone(registration.site))
        overrides = {
            row.collection_item_id: row
            for row in CohortDeadlineOverride.objects.filter(
                cohort_registration=registration
            )
        }
        defaults = content_defaults_for_course(course.pk)

        def build(
            label: str,
            item: ContentCollectionItem | None,
            default: DeadlineValue | None,
        ) -> OverrideRow:
            return OverrideRow(
                label=label,
                collection_item=item,
                default_text=default_line(
                    [DeadlineLayer(DeadlineSource.CONTENT, default)]
                ),
                form=DeadlineValueForm(
                    data,
                    is_time_limit=item is None,
                    zone_name=zone_name,
                    prefix=TIME_LIMIT_PREFIX if item is None else f"item_{item.pk}",
                    initial=override_initial(
                        overrides.get(item.pk if item is not None else None)
                    ),
                ),
            )

        rows = [
            build(
                item.child.title if item.child is not None else str(item.pk),
                item,
                defaults.get(item.pk),
            )
            for item in course.viewable_collection_items()
            if defaults.get(item.pk) is not None or item.pk in overrides
        ]
        rows.append(
            build(TIME_LIMIT_LABEL, None, time_limit_value(course.time_limit_days))
        )
        return rows

    def affected_text(self, registration: CohortCourseRegistration) -> list[str]:
        count = current_learners_through(registration).count()
        lines = [f"Affects {count} current {'learner' if count == 1 else 'learners'}."]
        keeping = _learners_with_their_own_override(registration)
        if keeping == 1:
            lines.append("1 has their own learner override and keeps it.")
        elif keeping:
            lines.append(f"{keeping} have their own learner override and keep it.")
        return lines

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        registration = self.registration(ctx)
        if not current_learners_through(registration).exists():
            return self.nothing_to_change(ctx, registration)
        return super().render_fragment(ctx)

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        registration = self.registration(ctx)
        return {
            "course_title": registration.course.title,
            # Bound on a POST, so a refused reason keeps what was entered.
            "rows": self.rows(
                ctx, ctx.request.POST if ctx.request.method == "POST" else None
            ),
            "affected_text": self.affected_text(registration),
        }

    def get_reason_form(
        self, ctx: PanelContext, data: Mapping[str, str] | None = None
    ) -> ReasonForm:
        reason_form = super().get_reason_form(ctx, data)
        # A refused reason is answered before the rows are read, so its summary
        # has to take their errors here.
        if data is not None and not reason_form.is_valid():
            _add_row_errors(reason_form, self.rows(ctx, data))
        return reason_form

    def _rerender(self, ctx: PanelContext, rows: list[OverrideRow]) -> HttpResponse:
        reason_form = self.get_reason_form(ctx, ctx.request.POST)
        _add_row_errors(reason_form, rows)
        context = {
            **self.get_context_data(ctx),
            "rows": rows,
            "reason_form": reason_form,
            "field_error_count": field_error_count(reason_form),
        }
        return HttpResponse(
            render_to_string(
                self.get_fragment_template_name(), context, request=ctx.request
            ),
            status=422,
        )

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        if not self.record_is_active(ctx):
            return self.refuse_inactive(ctx)
        registration = self.registration(ctx)
        if not current_learners_through(registration).exists():
            return self.nothing_to_change(ctx, registration)
        rows = self.rows(ctx, ctx.request.POST)
        validity = [row.form.is_valid() for row in rows]
        if not all(validity):
            return self._rerender(ctx, rows)
        actor = cast(User, ctx.request.user)
        row = rows[0]
        try:
            with transaction.atomic():
                for row in rows:
                    value = cast("DeadlineValue | None", row.form.cleaned_data["value"])
                    if value is None:
                        clear_cohort_deadline_override(
                            registration,
                            row.collection_item,
                            actor=actor,
                            reason=ctx.reason,
                        )
                    else:
                        set_cohort_deadline_override(
                            registration,
                            row.collection_item,
                            value,
                            actor=actor,
                            reason=ctx.reason,
                        )
        except DeadlineActionError as error:
            row.form.add_error(None, str(error))
            return self._rerender(ctx, rows)
        return changed_response(
            {
                COHORT_CHANGED: [str(registration.cohort_id)],
                REGISTRATION_CHANGED: [str(registration.pk)],
            }
        )


BACKGROUND_LINE = (
    "It runs in the background. You'll get a notification when it finishes."
)


class ExtendDeadlinesForCohort(
    CohortRegistrationDeadlineMixin, RequiresActiveCohortMixin, PanelAction
):
    """Extends one course's deadlines by a number of days for every current learner
    registered through this cohort, as a recorded run of the learners table's
    Extend deadlines bulk action. The form posts once to preview who changes and again,
    with `confirmed`, to run. Learners who join the cohort later are not extended."""

    label = "Extend for cohort"
    action_name = "extend_deadlines_for_cohort"
    blocked_phrase = "extend its deadlines"
    template_name = "educator_interface/modal/cohort_extend_deadlines.html"
    running_template_name = "educator_interface/modal/cohort_extend_running.html"

    def bulk_action(self) -> ExtendDeadlineBulkAction:
        action = ExtendDeadlineBulkAction()
        # Filed under the Courses tab's table and the organisation scope, so the
        # tab's own run-status route serves the run to the person who started it.
        action.table_key = COHORT_COURSES_TABLE_KEY
        return action

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[CohortCourseRegistration]:
        # The recorded run looks its course up among the registerable ones, so a course
        # since made coming soon or withdrawn from the organisation cannot be extended.
        cohort = cast(Cohort, ctx.instance)
        return (
            super()
            .get_row_queryset(ctx)
            .filter(course__in=registerable_courses(cohort.organisation))
        )

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        registration = self.registration(ctx)
        if not current_learners_through(registration).exists():
            return self.nothing_to_change(ctx, registration)
        return self._render_form(ctx, registration, ExtendDaysForm())

    def _render_form(
        self,
        ctx: PanelContext,
        registration: CohortCourseRegistration,
        form: ExtendDaysForm,
        status: int = 200,
    ) -> HttpResponse:
        course = registration.course
        context = {
            **self.get_context_data(ctx),
            "title": f"Extend {course.title} deadlines",
            "course_label": course.label_for(registration.cohort.organisation),
            "form": form,
            "hidden_fields": self.get_hidden_fields(ctx),
            "confirm_label": "Continue",
            "confirm_variant": "primary",
            "loading_text": "Checking…",
        }
        return render(
            ctx.request, self.get_fragment_template_name(), context, status=status
        )

    def _render_confirmation(
        self,
        ctx: PanelContext,
        action: ExtendDeadlineBulkAction,
        learners: QuerySet[Learner],
        cleaned_data: dict[str, object],
        form: ExtendDaysForm,
    ) -> HttpResponse:
        count = learners.count()
        if action.runs_in_background(count):
            # Too many to preview inside the request: the run reports its skips.
            changed = count
            wording = ConfirmationWording(
                sentence=action.sentence(count, cleaned_data),
                consequences=[
                    *action.consequences(learners, None, cleaned_data),
                    BACKGROUND_LINE,
                ],
            )
        else:
            classified = action.classify_all(ctx.request, learners, cleaned_data)
            changed = action.changed_count(classified)
            wording = action.confirmation_wording(
                ctx.request, learners, classified, cleaned_data
            )
        context = {
            **self.get_context_data(ctx),
            "title": action.confirmation_title(changed, cleaned_data),
            "wording": wording,
            "hidden_fields": {
                **self.get_hidden_fields(ctx),
                **{name: str(form.data.get(name, "")) for name in form.fields},
                "confirmed": "1",
            },
            "confirm_label": action.label,
            "confirm_variant": "primary",
            "loading_text": action.loading_text,
            "confirm_disabled_reason": (
                "" if changed else "Nothing to change: every learner will be skipped."
            ),
        }
        return render(ctx.request, self.get_fragment_template_name(), context)

    def handle_active_submit(self, ctx: PanelContext) -> HttpResponse:
        registration = self.registration(ctx)
        learners = current_learners_through(registration)
        if not learners.exists():
            return self.nothing_to_change(ctx, registration)
        form = ExtendDaysForm(ctx.request.POST)
        if not form.is_valid():
            return self._render_form(ctx, registration, form, status=422)
        cleaned_data = {
            **course_target(registration.course, registration.cohort.organisation),
            **form.cleaned_data,
        }
        action = self.bulk_action()
        if not ctx.request.POST.get("confirmed"):
            return self._render_confirmation(ctx, action, learners, cleaned_data, form)
        outcome = action.execute(ctx, learners, cleaned_data)
        if isinstance(outcome, BackgroundRun):
            return render(
                ctx.request,
                self.running_template_name,
                {"title": action.label, "status_url": outcome.status_url},
            )
        return self._result_response(ctx, action, outcome, registration)

    def _result_response(
        self,
        ctx: PanelContext,
        action: ExtendDeadlineBulkAction,
        result: BulkResult,
        registration: CohortCourseRegistration,
    ) -> HttpResponse:
        """The framework's bulk result dialog, refreshing the Courses tab behind it."""
        response = render(
            ctx.request,
            action.result_template_name,
            {
                "action": action,
                "result": result,
                "noun": str(Learner._meta.verbose_name_plural),
                "headline": f"{count_noun(Learner, result.changed)} changed.",
                "result_lines": [
                    action.result_line(item)
                    for item in result.counts
                    if item.status != "changed"
                ],
            },
        )
        response["HX-Trigger"] = build_hx_trigger(
            {
                COHORT_CHANGED: [str(registration.cohort_id)],
                REGISTRATION_CHANGED: [str(registration.pk)],
            }
        )
        return response

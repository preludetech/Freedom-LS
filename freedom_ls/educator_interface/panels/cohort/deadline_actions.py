"""The action an educator takes on a cohort's deadlines from the cohort Courses tab."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from panel_framework.actions import ConfirmAction, changed_response, refusal_response
from panel_framework.context import PanelContext

from django.db import transaction
from django.db.models import QuerySet
from django.http import HttpResponse
from django.template.loader import render_to_string

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.deadlines.actions import DeadlineActionError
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
from freedom_ls.educator_interface.panels.cohort.actions import (
    RequiresActiveCohortMixin,
)
from freedom_ls.educator_interface.panels.common.actions import EducatorReasonMixin
from freedom_ls.educator_interface.panels.learner.deadline_actions import (
    TIME_LIMIT_LABEL,
    default_line,
    override_initial,
)
from freedom_ls.learner_management.capabilities import CHANGE_DEADLINES
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import earlier_run_expression
from freedom_ls.site_aware_models.time_zones import site_time_zone

__all__ = ["EditCohortDeadlines", "current_learners_through"]

TIME_LIMIT_PREFIX = "time_limit"


def _current_runs(
    registration: CohortCourseRegistration,
) -> QuerySet[CourseProgress]:
    return CourseProgress.objects.filter(cohort_registration=registration).exclude(
        earlier_run_expression()
    )


def current_learners_through(
    registration: CohortCourseRegistration,
) -> QuerySet[Learner]:
    """The active learners whose current run of the course came through this
    registration. A run a restart closed does not count."""
    return Learner.objects.filter(
        is_active=True, course_progress_records__in=_current_runs(registration)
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


class EditCohortDeadlines(
    EducatorReasonMixin, RequiresActiveCohortMixin, ConfirmAction
):
    """Sets, changes or removes the cohort's deadline for each dated item of one course and
    for its time limit, all in one save. The registration travels as a `registration`
    parameter. A learner's own override still wins over what is set here."""

    label = confirm_label = "Edit deadlines"
    action_name = "edit_cohort_deadlines"
    renders_in_footer = False
    row_param = "registration"
    capability = CHANGE_DEADLINES
    reason_required = False
    loading_text = "Saving…"
    blocked_phrase = "edit its deadlines"
    template_name = "educator_interface/modal/cohort_edit_deadlines.html"

    def permission_object(self, ctx: PanelContext) -> Cohort:
        return cast(Cohort, ctx.instance)

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[CohortCourseRegistration]:
        return (
            cast(Cohort, ctx.instance)
            .course_registrations.filter(is_active=True)
            .select_related("cohort__organisation", "course", "site")
        )

    def registration(self, ctx: PanelContext) -> CohortCourseRegistration:
        return cast(CohortCourseRegistration, self.get_row_object(ctx))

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

    def affected_text(self, registration: CohortCourseRegistration) -> str:
        count = current_learners_through(registration).count()
        text = f"Affects {count} current {'learner' if count == 1 else 'learners'}."
        keeping = _learners_with_their_own_override(registration)
        if keeping == 1:
            text += " 1 has their own learner override and keeps it."
        elif keeping:
            text += f" {keeping} have their own learner override and keep it."
        return text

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

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        registration = self.registration(ctx)
        if not current_learners_through(registration).exists():
            return self.nothing_to_change(ctx, registration)
        return super().render_fragment(ctx)

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        registration = self.registration(ctx)
        return {
            "course_title": registration.course.title,
            "rows": self.rows(ctx),
            "affected_text": self.affected_text(registration),
        }

    def _rerender(self, ctx: PanelContext, rows: list[OverrideRow]) -> HttpResponse:
        reason_form = self.get_reason_form(ctx, ctx.request.POST)
        reason_form.is_valid()
        context = {
            **self.get_context_data(ctx),
            "rows": rows,
            "reason_form": reason_form,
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

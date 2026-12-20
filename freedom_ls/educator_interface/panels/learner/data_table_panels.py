"""The learner page's cohorts, registrations and history data table panels."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from typing import cast
from uuid import UUID

from panel_framework.actions import PanelAction
from panel_framework.panels import DataTablePanel, Panel
from panel_framework.views import StatusBadge

from django.db.models import OuterRef, QuerySet, Subquery
from django.http import HttpRequest
from django.utils import timezone

from freedom_ls.audit_log.writer import subject_key
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.queries import open_pauses_for
from freedom_ls.educator_interface.events import (
    COHORT_CHANGED,
    LEARNER_CHANGED,
    REGISTRATION_CHANGED,
)
from freedom_ls.educator_interface.panels.audit_log.data_table_panels import (
    HistoryPanel,
)
from freedom_ls.educator_interface.panels.cohort.data_tables import (
    LearnerCohortDataTable,
)
from freedom_ls.educator_interface.panels.common.badges import (
    active_status_badge,
    retired_badge,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.learner.actions import (
    AddToCohortAction,
    DeactivateRegistrationAction,
    MoveToCohortAction,
    ReactivateRegistrationAction,
    RemoveFromCohortAction,
)
from freedom_ls.educator_interface.panels.learner.deadline_actions import (
    RegistrationExtendDeadline,
    RegistrationPauseCourse,
    RegistrationResumeCourse,
)
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
    RunStartReason,
)
from freedom_ls.learner_management.queries import (
    DELETE_COHORTMEMBERSHIP,
    available_to_organisation_expression,
    closed_cohort_registration_pairs,
    cohorts_visible_to,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import course_progress_ids_for_users

__all__ = [
    "LearnerCohortsPanel",
    "LearnerHistoryPanel",
    "LearnerRegistrationsPanel",
    "RegistrationRow",
]


class LearnerCohortsPanel(DataTablePanel):
    title = "Cohorts"
    data_table = LearnerCohortDataTable
    table_key = "cohorts"
    refresh_events = (LEARNER_CHANGED, COHORT_CHANGED)

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        joined_at = Subquery(
            CohortMembership.objects.filter(
                cohort=OuterRef("pk"), learner=self.instance
            ).values("created_at")[:1]
        )
        queryset: QuerySet = (
            super()
            .get_queryset(request)
            .filter(cohortmembership__learner=self.instance)
        )
        annotated: QuerySet = queryset.annotate(joined_at=joined_at)
        return annotated

    def get_actions(self) -> list[PanelAction]:
        # Add to cohort sits in the panel header, above the cohorts it
        # changes; the row actions
        # render per row through row_action_urls.
        return [AddToCohortAction(), RemoveFromCohortAction(), MoveToCohortAction()]

    def get_context_data(self) -> dict[str, object]:
        request = cast(OrganisationScopedRequest, self.request)
        context = super().get_context_data()
        # A grant on only some of the learner's cohorts shows Remove on
        # those rows alone, and an inactive cohort offers nothing.
        context["membership_param"] = "cohort"
        context["membership_row_ids"] = set(
            cohorts_visible_to(
                request.user,
                request.organisation,
                capability=DELETE_COHORTMEMBERSHIP,
            )
            .filter(is_active=True)
            .values_list("pk", flat=True)
        )
        return context


@dataclass(frozen=True)
class RegistrationRow:
    """One course the learner is registered for on the Registrations card.
    `via` is "Individual" or "via <cohort name>". `start_label` names how a
    restart registration started and is empty for an ordinary one. An earlier
    run is a superseded individual registration or a cohort registration a
    restart closed for this learner; it keeps no actions."""

    course: Course
    via: str
    is_active: bool
    registration: LearnerCourseRegistration | CohortCourseRegistration
    shared_by: str | None = None
    can_reactivate: bool = False
    is_earlier_run: bool = False
    start_label: str = ""
    # The learner's current record for this registration, set when the deadline actions
    # apply to it: an unfinished current run, viewed by someone other than the learner.
    course_progress_id: UUID | None = None
    is_paused: bool = False
    learner_is_active: bool = True

    @property
    def detail(self) -> str:
        """The muted line under the course title: how the learner is
        registered, then how a restart registration started, then who shares
        the course when another organisation owns it."""
        parts = [self.via]
        if self.start_label:
            parts.append(f"Started: {self.start_label}")
        if self.shared_by:
            parts.append(f"Shared by {self.shared_by}")
        return " · ".join(parts)

    @property
    def can_deactivate(self) -> bool:
        return self.is_individual and self.is_active and not self.is_earlier_run

    @property
    def can_be_reactivated(self) -> bool:
        return self.is_individual and not self.is_active and self.can_reactivate

    @property
    def has_actions(self) -> bool:
        return (
            self.can_deactivate
            or self.can_be_reactivated
            or self.can_extend
            or self.is_paused
        )

    @property
    def can_extend(self) -> bool:
        """Whether the learner's deadlines on this registration can move. A retired
        course is closed to them, and the bulk extend skips an inactive learner or
        registration, so such a row offers neither an extension nor a pause."""
        return (
            self.course_progress_id is not None
            and not self.course.is_retired
            and self.is_active
            and self.learner_is_active
        )

    @property
    def can_pause(self) -> bool:
        return self.can_extend and not self.is_paused

    @property
    def badge(self) -> StatusBadge:
        if self.is_earlier_run:
            return StatusBadge("muted", "Earlier run")
        return active_status_badge(self.is_active)

    @property
    def course_retired_badge(self) -> StatusBadge | None:
        return retired_badge(self.course.retired_at)

    @property
    def is_individual(self) -> bool:
        return isinstance(self.registration, LearnerCourseRegistration)


class LearnerRegistrationsPanel(Panel):
    model = Learner
    title = "Registrations"
    template_name = "educator_interface/panels/learner_registrations.html"
    refresh_events = (LEARNER_CHANGED, REGISTRATION_CHANGED)

    def get_actions(self) -> list[PanelAction]:
        return [
            DeactivateRegistrationAction(),
            ReactivateRegistrationAction(),
            RegistrationExtendDeadline(),
            RegistrationPauseCourse(),
            RegistrationResumeCourse(),
        ]

    def _deadline_records(
        self,
        learner: Learner,
        registrations: list[LearnerCourseRegistration | CohortCourseRegistration],
    ) -> dict[tuple[str, UUID], CourseProgress]:
        """The learner's current record for each registration that minted it, keyed by the
        registration's kind and id. Empty for the learner's own view of themselves."""
        request = cast(OrganisationScopedRequest, self.request)
        if request.user.pk == learner.user_id:
            return {}
        ids = course_progress_ids_for_users(
            learner.site,
            {
                (learner.user_id, registration.course_id)
                for registration in registrations
            },
        )
        records = CourseProgress.objects.filter(
            pk__in=ids.values(), completed_time__isnull=True
        ).select_related("site")
        by_registration: dict[tuple[str, UUID], CourseProgress] = {}
        for record in records:
            if record.learner_registration_id is not None:
                by_registration[("individual", record.learner_registration_id)] = record
            elif record.cohort_registration_id is not None:
                by_registration[("cohort", record.cohort_registration_id)] = record
        return by_registration

    def get_context_data(self) -> dict[str, object]:
        learner = cast(Learner, self.instance)
        request = cast(OrganisationScopedRequest, self.request)
        visible_cohorts = cohorts_visible_to(request.user, request.organisation)
        individual = list(
            LearnerCourseRegistration.objects.filter(learner=learner)
            .select_related("course")
            .prefetch_related("course__organisations")
        )
        # A registration through an inactive cohort is not shown at all; the
        # learner reaches that course only while the cohort is active.
        through_cohorts = (
            CohortCourseRegistration.objects.filter(
                cohort__in=visible_cohorts,
                cohort__is_active=True,
                cohort__cohortmembership__learner=learner,
            )
            .select_related("course", "cohort")
            .prefetch_related("course__organisations")
        )
        # Reactivating registers the learner again, which an educator may do
        # only for a course available to the learner's organisation.
        available_course_ids = set(
            Course.objects.filter(
                pk__in=[r.course_id for r in individual if not r.is_active]
            )
            .filter(available_to_organisation_expression(learner.organisation))
            .values_list("pk", flat=True)
        )

        closed_cohort_registration_ids = {
            registration_id
            for _learner_id, registration_id in closed_cohort_registration_pairs(
                [learner.pk]
            )
        }

        all_registrations = [*individual, *through_cohorts]
        records = self._deadline_records(learner, all_registrations)
        paused_ids = set(open_pauses_for(records.values(), timezone.now()))

        def row(
            registration: LearnerCourseRegistration | CohortCourseRegistration,
            via: str,
        ) -> RegistrationRow:
            if isinstance(registration, LearnerCourseRegistration):
                is_earlier_run = registration.superseded_at is not None
                restarted = registration.start_reason == RunStartReason.RESTARTED
            else:
                is_earlier_run = registration.pk in closed_cohort_registration_ids
                restarted = False
            kind = (
                "individual"
                if isinstance(registration, LearnerCourseRegistration)
                else "cohort"
            )
            record = None if is_earlier_run else records.get((kind, registration.pk))
            return RegistrationRow(
                registration.course,
                via,
                registration.is_active,
                registration,
                registration.course.shared_by(request.organisation),
                registration.course_id in available_course_ids and not is_earlier_run,
                is_earlier_run,
                str(RunStartReason.RESTARTED.label) if restarted else "",
                record.pk if record else None,
                record is not None and record.pk in paused_ids,
                learner.is_active,
            )

        rows = [row(r, "Individual") for r in individual] + [
            row(r, f"via {r.cohort.name}") for r in through_cohorts
        ]
        context = super().get_context_data()
        context["rows"] = sorted(rows, key=lambda row: row.course.title)
        return context


@dataclass(frozen=True)
class HistoryScope:
    """Which of a learner's History entries the viewer reads.

    An organisation-wide reader reads them all. Anyone else reads only the
    entries that also name a cohort where they may read the audit log.
    """

    organisation_wide: bool
    cohort_keys: tuple[str, ...] = ()


class LearnerHistoryPanel(HistoryPanel):
    model = Learner
    export_scope = "learner"
    refresh_events = (LEARNER_CHANGED,)
    empty_message = (
        "No history for this learner yet. Actions such as moving or "
        "deactivating them are recorded here."
    )

    def has_permission(self, request: HttpRequest) -> bool:
        """A learner's History opens for whoever may read the organisation's
        audit log, and for a cohort admin of a cohort the learner belongs to,
        whose grant reaches the learner through the cohort membership. The
        second reads only the entries about their own cohorts."""
        learner = cast(Learner, self.instance)
        return self.ctx.config.has_capability(
            request, self.capability, learner.organisation
        ) or self.ctx.config.has_capability(request, self.capability, learner)

    def get_context_data(self) -> dict[str, object]:
        context = super().get_context_data()
        context[
            "history_filtered_to_cohorts"
        ] = not self.history_scope.organisation_wide
        return context

    @cached_property
    def history_scope(self) -> HistoryScope:
        # Read by the queryset and the export, so the permission and cohort
        # lookups run once per request.
        request = self.ctx.request
        organisation = cast(Learner, self.instance).organisation
        if self.ctx.config.has_capability(request, self.capability, organisation):
            return HistoryScope(organisation_wide=True)
        cohorts = cohorts_visible_to(
            request.user, organisation, capability=self.capability
        )
        return HistoryScope(
            organisation_wide=False,
            cohort_keys=tuple(subject_key(cohort) for cohort in cohorts),
        )

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        rows = super().get_queryset(request)
        scope = self.history_scope
        if scope.organisation_wide:
            return rows
        return rows.filter(subjects__overlap=list(scope.cohort_keys))

    @property
    def scope_label(self) -> str:
        return cast(Learner, self.instance).user.display_name

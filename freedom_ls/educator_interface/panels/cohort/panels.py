"""The cohort's details, course completion, name, staff and status panels."""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast
from uuid import UUID

from django.db.models import Q
from django.http import HttpRequest

from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.events import (
    COHORT_CHANGED,
    REGISTRATION_CHANGED,
    STAFF_CHANGED,
)
from freedom_ls.educator_interface.forms import CohortForm
from freedom_ls.educator_interface.panels.cohort.actions import (
    DeleteEmptyCohortAction,
    EditCohortAction,
    cohort_not_empty_sentence,
    cohort_state_actions,
)
from freedom_ls.educator_interface.panels.common.badges import active_status_badge
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.staff.actions import (
    AddStaffMemberToCohortAction,
    ChangeRoleAction,
    RemoveStaffFromCohortAction,
    roles_grantable_on,
)
from freedom_ls.educator_interface.paths import interface_path
from freedom_ls.learner_management.capabilities import can
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import (
    ASSIGN_COHORT_VIEWER,
    CHANGE_COHORT,
    NOT_SUPERSEDED,
    closed_cohort_registration_pairs,
    cohort_counts,
    cohort_educators,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.panel_framework.actions import PanelAction
from freedom_ls.panel_framework.panels import InstanceDetailsPanel, Panel

__all__ = [
    "CohortCourseCompletionPanel",
    "CohortDetailsPanel",
    "CohortNamePanel",
    "CohortStaffPanel",
    "CohortStatusPanel",
    "CourseCompletion",
]


class CohortDetailsPanel(InstanceDetailsPanel):
    model = Cohort
    refresh_events = (COHORT_CHANGED,)

    def get_rows(self) -> list[dict[str, object]]:
        cohort = cast(Cohort, self.instance)
        counts = cohort_counts(cohort)
        return [
            self.detail_row("Name", cohort.name),
            self.detail_row("Status", active_status_badge(cohort.is_active), "badge"),
            self.detail_row("Created", cohort.created_at, "date"),
            self.detail_row("Learners", counts.learners),
            self.detail_row("Courses", counts.courses),
        ]


@dataclass(frozen=True)
class CourseCompletion:
    """How far one course registration's current members have got."""

    course: Course
    completed_count: int
    record_count: int
    percentage: int
    shared_by: str | None = None

    @property
    def detail(self) -> str:
        """The muted line under the course title: who shares the course when
        another organisation owns it, then how many members have completed."""
        progress = f"{self.completed_count} of {self.record_count} completed"
        return (
            f"Shared by {self.shared_by} · {progress}" if self.shared_by else progress
        )


class CohortCourseCompletionPanel(Panel):
    model = Cohort
    title = "Course completion"
    template_name = "educator_interface/panels/cohort_course_completion.html"
    refresh_events = (COHORT_CHANGED, REGISTRATION_CHANGED)

    def get_context_data(self) -> dict[str, object]:
        cohort = cast(Cohort, self.instance)
        registrations = list(
            cohort.course_registrations.filter(is_active=True)
            .select_related("course")
            .prefetch_related("course__organisations")
            .order_by("course__title")
        )
        completed_by_registration = self._completed_by_registration(
            cohort, registrations
        )
        completions: list[CourseCompletion] = []
        for registration in registrations:
            completed = completed_by_registration[registration.pk]
            completed_count = sum(completed)
            record_count = len(completed)
            completions.append(
                CourseCompletion(
                    course=registration.course,
                    completed_count=completed_count,
                    record_count=record_count,
                    percentage=(
                        completed_count * 100 // record_count if record_count else 0
                    ),
                    shared_by=registration.course.shared_by(
                        cast(OrganisationScopedRequest, self.request).organisation
                    ),
                )
            )
        context = super().get_context_data()
        context["completions"] = completions
        return context

    @staticmethod
    def _completed_by_registration(
        cohort: Cohort, registrations: list[CohortCourseRegistration]
    ) -> dict[UUID, list[bool]]:
        """Per cohort registration, whether each current member's current run is complete.

        Course progress records minted for members who have since been
        deactivated or have left the cohort are kept for ever, so only current,
        active members count or the figures would disagree with the Learners
        tab. A member whose cohort run a restart closed counts through the
        record of their restart registration instead; the closed record is
        never counted. One query reads every record, whatever the member count.
        """
        member_ids = list(
            CohortMembership.objects.filter(
                cohort=cohort, learner__is_active=True
            ).values_list("learner_id", flat=True)
        )
        registration_ids = [registration.pk for registration in registrations]
        closed = {
            (learner_id, registration_id)
            for learner_id, registration_id in closed_cohort_registration_pairs(
                member_ids
            )
            if registration_id in registration_ids
        }
        course_by_registration = {
            registration.pk: registration.course_id for registration in registrations
        }
        restart_registrations = {
            (registration.learner_id, registration.course_id): registration.pk
            for registration in LearnerCourseRegistration.objects.filter(
                NOT_SUPERSEDED,
                learner_id__in={learner_id for learner_id, _ in closed},
                course_id__in=set(course_by_registration.values()),
            )
        }
        restart_registration_for_closed = {
            pair: restart_registrations[(pair[0], course_by_registration[pair[1]])]
            for pair in closed
            if (pair[0], course_by_registration[pair[1]]) in restart_registrations
        }
        registration_for_restart = {
            restart_id: registration_id
            for (_, registration_id), restart_id in (
                restart_registration_for_closed.items()
            )
        }
        completed_by_registration: dict[UUID, list[bool]] = {
            registration_id: [] for registration_id in registration_ids
        }
        records = CourseProgress.objects.filter(
            Q(cohort_registration_id__in=registration_ids)
            | Q(learner_registration_id__in=registration_for_restart),
            learner_id__in=member_ids,
        ).values_list(
            "learner_id",
            "cohort_registration_id",
            "learner_registration_id",
            "completed_time",
        )
        for learner_id, cohort_id, restart_id, completed_time in records:
            if cohort_id is not None:
                if (learner_id, cohort_id) in closed:
                    continue
                owner = cohort_id
            else:
                owner = registration_for_restart[restart_id]
            completed_by_registration[owner].append(completed_time is not None)
        return completed_by_registration


class CohortNamePanel(Panel):
    """The cohort's name as a field with Save, posted inline to the edit
    action. Hidden when the edit action is not available, as on an inactive
    cohort."""

    title = "Name"
    capability = CHANGE_COHORT
    template_name = "educator_interface/panels/cohort_name.html"
    refresh_events = (COHORT_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        cohort = cast(Cohort, self.instance)
        return [
            EditCohortAction(
                form_class=CohortForm,
                form_title=f"Edit {cohort}",
                instance=cohort,
                success_events=(COHORT_CHANGED,),
            )
        ]

    def is_shown(self) -> bool:
        return super().is_shown() and bool(self.available_actions)

    def get_context_data(self) -> dict[str, object]:
        context = super().get_context_data()
        context["rename"] = self.available_actions[0].get_context_data(self.ctx)
        return context


class CohortStaffPanel(Panel):
    """The cohort's staff: Add staff member in the header, then one row per
    person with their role and Change role and Remove from cohort for each
    cohort role the viewer may give. A cohort admin who cannot change the
    cohort still gets this panel, since they may give cohort roles on it."""

    title = "Staff"
    template_name = "educator_interface/panels/cohort_staff.html"
    refresh_events = (COHORT_CHANGED, STAFF_CHANGED)

    def has_permission(self, request: HttpRequest) -> bool:
        cohort = cast(Cohort, self.instance)
        return can(request.user, CHANGE_COHORT, cohort) or can(
            request.user, ASSIGN_COHORT_VIEWER, cohort
        )

    def get_actions(self) -> list[PanelAction]:
        return [
            AddStaffMemberToCohortAction(),
            ChangeRoleAction(),
            RemoveStaffFromCohortAction(),
        ]

    def get_context_data(self) -> dict[str, object]:
        cohort = cast(Cohort, self.instance)
        context = super().get_context_data()
        by_name = {action.action_name: action for action in self.available_actions}
        remove = by_name.get("remove_staff_from_cohort")
        change = by_name.get("change_role")
        context["add_staff"] = by_name.get("add_staff_member")
        context["remove_from_cohort_url"] = (
            remove.get_action_url(self.ctx) if remove else ""
        )
        context["change_role_url"] = change.get_action_url(self.ctx) if change else ""
        context["educators"] = cohort_educators(cohort)
        context["grantable"] = roles_grantable_on(self.request, cohort)
        return context


class CohortStatusPanel(Panel):
    """Whether the cohort is active, with Deactivate or Reactivate and
    Delete in the footer."""

    title = "Status"
    capability = CHANGE_COHORT
    template_name = "educator_interface/panels/cohort_status.html"
    refresh_events = (COHORT_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        cohort = cast(Cohort, self.instance)
        return [
            *cohort_state_actions(),
            DeleteEmptyCohortAction(
                success_url=interface_path(cohort.organisation, "cohorts"),
            ),
        ]

    def get_context_data(self) -> dict[str, object]:
        cohort = cast(Cohort, self.instance)
        context = super().get_context_data()
        context["cohort"] = cohort
        context["not_empty_sentence"] = cohort_not_empty_sentence(cohort)
        return context

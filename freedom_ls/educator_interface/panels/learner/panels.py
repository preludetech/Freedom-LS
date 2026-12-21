"""The learner page's detail, name, account and courses panels."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import cast
from uuid import UUID

from panel_framework.actions import PanelAction
from panel_framework.panels import FormPanel, InstanceDetailsPanel, Panel

from django.http import HttpRequest
from django.utils import timezone

from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.summary import DeadlineSummary, deadline_summaries
from freedom_ls.educator_interface.contributions import (
    LEARNER_REGISTRATION_ROW_ACTIONS,
    contributed_row_triggers,
)
from freedom_ls.educator_interface.events import (
    LEARNER_CHANGED,
    REGISTRATION_CHANGED,
)
from freedom_ls.educator_interface.panels.common.badges import (
    active_status_badge,
    learner_status_badge,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.learner.actions import (
    EditLearnerNameAction,
    RegisterLearnerForCourseAction,
    ResendSetupEmailAction,
    RestartCourseAction,
    learner_state_actions,
)
from freedom_ls.educator_interface.panels.learner.last_active import last_active_text
from freedom_ls.educator_interface.panels.learner.quick_view import (
    visible_earlier_runs,
    visible_registrations_with_progress,
)
from freedom_ls.learner_management.capabilities import VIEW_DEADLINES, can
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import learner_for_course, learner_status
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import inactive_registrations_for_learner
from freedom_ls.reports.gather import (
    LearnerCourseDetail,
    gather_learner_course_details,
)

__all__ = [
    "LearnerAccountPanel",
    "LearnerCoursesPanel",
    "LearnerDetailsPanel",
    "LearnerNamePanel",
]


class LearnerDetailsPanel(InstanceDetailsPanel):
    model = Learner
    refresh_events = (LEARNER_CHANGED,)

    def get_rows(self) -> list[dict[str, object]]:
        learner = cast(Learner, self.instance)
        return [
            self.detail_row("Name", learner.user.display_name),
            self.detail_row("Email", learner.user.email),
            self.detail_row("Status", learner_status_badge(learner), "badge"),
            self.detail_row("Date added", learner.created_at, "date"),
            self.detail_row("Last active", last_active_text(learner.user), "text"),
        ]


class LearnerNamePanel(FormPanel):
    """The learner's first and last name as fields with Save, posted inline
    to the edit action, as the cohort's Name panel is. Shown only to someone
    who may change the name."""

    model = Learner
    title = "Name"
    template_name = "educator_interface/panels/learner_name.html"
    refresh_events = (LEARNER_CHANGED,)

    def has_permission(self, request: HttpRequest) -> bool:
        return super().has_permission(request) and bool(self.available_actions)

    def get_actions(self) -> list[PanelAction]:
        return [EditLearnerNameAction(cast(Learner, self.instance))]

    def get_context_data(self) -> dict[str, object]:
        context = super().get_context_data()
        context["email"] = cast(Learner, self.instance).user.email
        return context


class LearnerAccountPanel(Panel):
    """The learner's account: whether it is set up and active, with Resend
    setup email and Deactivate or Reactivate in the footer. Shown to anyone
    who may take one of those actions."""

    model = Learner
    title = "Account"
    template_name = "educator_interface/panels/learner_account.html"
    refresh_events = (LEARNER_CHANGED,)

    def has_permission(self, request: HttpRequest) -> bool:
        return super().has_permission(request) and bool(self.available_actions)

    def get_actions(self) -> list[PanelAction]:
        return [ResendSetupEmailAction(), *learner_state_actions()]

    def get_context_data(self) -> dict[str, object]:
        learner = cast(Learner, self.instance)
        context = super().get_context_data()
        context["learner"] = learner
        context["status"] = learner_status(learner)
        return context


class CourseRowKind(StrEnum):
    CURRENT_RUN = "current_run"
    INACTIVE_REGISTRATION = "inactive_registration"
    EARLIER_RUN = "earlier_run"


@dataclass(frozen=True)
class CourseTabRow:
    """One row of a learner's Courses tab and the registration its row actions act on."""

    detail: LearnerCourseDetail
    registration: LearnerCourseRegistration | CohortCourseRegistration
    sharers: str | None
    restartable: bool
    deadline_summary: DeadlineSummary | None
    # True when the panel contributes row actions the viewer may take.
    offers_contributed_actions: bool = False

    @property
    def course(self) -> Course:
        return self.registration.course

    @property
    def kind(self) -> CourseRowKind:
        if self.detail.run.is_current:
            return CourseRowKind.CURRENT_RUN
        if not self.detail.is_active:
            return CourseRowKind.INACTIVE_REGISTRATION
        return CourseRowKind.EARLIER_RUN

    @property
    def individual_registration_pk(self) -> UUID | None:
        """The registration the contributed row actions name: an active individual one only."""
        if (
            self.offers_contributed_actions
            and self.kind == CourseRowKind.CURRENT_RUN
            and isinstance(self.registration, LearnerCourseRegistration)
            and self.registration.is_active
        ):
            return self.registration.pk
        return None

    @property
    def has_actions(self) -> bool:
        """True when the row offers at least one row action."""
        return self.restartable or self.individual_registration_pk is not None


class LearnerCoursesPanel(Panel):
    """A table row per visible registration, each current run followed by its
    course's earlier runs, and nothing else: the course name opens the learner
    course page, which holds the quiz results, the per-topic learning time and
    the completed items.

    The row holds the recomputed completion and flags, and the learning-time
    total of a course that records it. Runs live and uncached, so a refresh
    after an educator action reads the current progress.
    """

    model = Learner
    title = "Courses"
    template_name = "educator_interface/panels/learner_courses.html"
    refresh_events = (LEARNER_CHANGED, REGISTRATION_CHANGED)

    def get_actions(self) -> list[PanelAction]:
        # Register for a course sits in the panel header, above the
        # registrations it adds to.
        return [
            RegisterLearnerForCourseAction(),
            RestartCourseAction(),
            *(action_class() for action_class in LEARNER_REGISTRATION_ROW_ACTIONS),
        ]

    @staticmethod
    def _work_cohort_name(
        learner: Learner, course: Course, resolved: dict[UUID, str | None]
    ) -> str | None:
        """The name of the cohort the learner's work on the course is recorded
        under, or None when it is an individual registration. Resolved once per
        course."""
        if course.pk not in resolved:
            registration = learner_for_course(learner.user, course)
            resolved[course.pk] = (
                registration.registration.cohort.name
                if registration is not None
                and isinstance(registration.registration, CohortCourseRegistration)
                else None
            )
        return resolved[course.pk]

    @staticmethod
    def _deadline_summaries(
        details: list[LearnerCourseDetail],
    ) -> dict[UUID, DeadlineSummary]:
        """The summary of each current run's record, in a fixed number of queries."""
        record_ids = [
            detail.course_progress_id
            for detail in details
            if detail.run.is_current and detail.course_progress_id is not None
        ]
        records = CourseProgress.objects.filter(pk__in=record_ids).select_related(
            "site", "course"
        )
        return deadline_summaries(records, timezone.now())

    def get_context_data(self) -> dict[str, object]:
        learner = cast(Learner, self.instance)
        request = cast("OrganisationScopedRequest", self.request)
        visible = visible_registrations_with_progress(learner, request)
        registrations = [
            entry.registration
            for entry in sorted(visible, key=lambda entry: entry.course.title)
        ]
        earlier = visible_earlier_runs(learner, request)
        earlier_registrations = [entry.registration for entry in earlier]
        inactive_registrations = [
            cast(LearnerCourseRegistration, entry.registration)
            for entry in inactive_registrations_for_learner(learner)
        ]
        details = gather_learner_course_details(
            learner,
            registrations,
            learner.site_id,
            earlier_registrations,
            inactive_registrations,
        )
        # The registrations' courses arrive with their organisations prefetched.
        by_registration = {
            registration.pk: registration
            for registration in [
                *registrations,
                *inactive_registrations,
                *earlier_registrations,
            ]
        }
        can_view_deadlines = can(request.user, VIEW_DEADLINES, learner)
        summaries = self._deadline_summaries(details) if can_view_deadlines else {}
        context = super().get_context_data()
        context["can_view_deadlines"] = can_view_deadlines
        context["inactive_status_badge"] = active_status_badge(False)
        context["learner_name"] = learner.user.display_name
        context["show_learning_time"] = any(
            detail.learning_seconds is not None for detail in details
        )
        triggers = contributed_row_triggers(
            self.available_actions,
            LEARNER_REGISTRATION_ROW_ACTIONS,
            cast("dict[str, str]", context["row_action_urls"]),
        )
        context["contributed_row_triggers"] = triggers
        # Each course's detail beside who shares the course, when another
        # organisation owns it, and its individual registration's pk when a
        # contributed row action applies to the row.
        restart_url = cast("dict[str, str]", context["row_action_urls"]).get(
            "restart_course"
        )
        rows: list[CourseTabRow] = []
        work_cohort_names: dict[UUID, str | None] = {}
        for detail in details:
            registration = by_registration[cast(UUID, detail.registration_id)]
            course = registration.course
            # A retired course cannot be restarted, so its row offers no
            # restart; the restart action's row queryset leaves it out too.
            # A learner in two cohorts that grant one course has a row for
            # each, but a restart acts on the registration the learner's work
            # is recorded under, so only that row offers it.
            restartable = bool(
                detail.run.is_current
                and restart_url
                and not course.is_retired
                and detail.cohort_name
                == self._work_cohort_name(learner, course, work_cohort_names)
            )
            rows.append(
                CourseTabRow(
                    detail=detail,
                    registration=registration,
                    sharers=course.shared_by(request.organisation),
                    restartable=restartable,
                    deadline_summary=(
                        summaries.get(detail.course_progress_id)
                        if detail.course_progress_id is not None
                        else None
                    ),
                    offers_contributed_actions=bool(triggers),
                )
            )
        context["details"] = rows
        return context

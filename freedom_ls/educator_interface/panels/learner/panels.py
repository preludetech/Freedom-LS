"""The learner page's detail, name, account and courses panels."""

from __future__ import annotations

from typing import NamedTuple, cast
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
from freedom_ls.educator_interface.panels.common.badges import learner_status_badge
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


class _CourseRow(NamedTuple):
    """One row of the Courses table, unpacked positionally by the template."""

    detail: LearnerCourseDetail
    course: Course
    sharers: str | None
    individual_registration_pk: UUID | None
    restartable: bool
    has_actions: bool
    # None unless the viewer may see deadlines and the row is a current run with a record.
    deadline_summary: DeadlineSummary | None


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
        details = gather_learner_course_details(
            learner, registrations, learner.site_id, earlier_registrations
        )
        # The registrations' courses arrive with their organisations prefetched.
        courses = {
            registration.course_id: registration.course
            for registration in [*registrations, *earlier_registrations]
        }
        can_view_deadlines = can(request.user, VIEW_DEADLINES, learner)
        summaries = self._deadline_summaries(details) if can_view_deadlines else {}
        context = super().get_context_data()
        context["can_view_deadlines"] = can_view_deadlines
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
        # The pk of each course's current individual registration, which the
        # contributed row actions name; a detail carries none of its own.
        individual_pks = (
            {
                registration.course_id: registration.pk
                for registration in registrations
                if isinstance(registration, LearnerCourseRegistration)
                and registration.is_active
            }
            if triggers
            else {}
        )
        # Each course's detail beside who shares the course, when another
        # organisation owns it, and its individual registration's pk when a
        # contributed row action applies to the row.
        restart_url = cast("dict[str, str]", context["row_action_urls"]).get(
            "restart_course"
        )
        rows: list[_CourseRow] = []
        work_cohort_names: dict[UUID, str | None] = {}
        for detail in details:
            course = courses[detail.course_id]
            individual_registration_pk = (
                individual_pks.get(detail.course_id)
                if detail.run.is_current and detail.cohort_name is None
                else None
            )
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
                _CourseRow(
                    detail=detail,
                    course=course,
                    sharers=course.shared_by(request.organisation),
                    individual_registration_pk=individual_registration_pk,
                    restartable=restartable,
                    has_actions=restartable or individual_registration_pk is not None,
                    deadline_summary=(
                        summaries.get(detail.course_progress_id)
                        if detail.course_progress_id is not None
                        else None
                    ),
                )
            )
        context["details"] = rows
        return context

"""The learner page's detail, account and courses panels."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, cast
from uuid import UUID

from panel_framework.actions import PanelAction
from panel_framework.panels import InstanceDetailsPanel, Panel

from django.http import HttpRequest
from django.utils import timezone

from freedom_ls.accounts.account_setup import is_pending
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.summary import DeadlineSummary, deadline_summaries
from freedom_ls.educator_interface.events import (
    LEARNER_CHANGED,
    REGISTRATION_CHANGED,
)
from freedom_ls.educator_interface.panels.common.badges import (
    active_status_badge,
    learner_status_badge,
)
from freedom_ls.educator_interface.panels.common.registration_actions import (
    CHANGE_LEARNER_REGISTRATION,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.learner.actions import (
    ChangeLearnerEmailAction,
    DeactivateRegistrationAction,
    ReactivateRegistrationAction,
    RegisterLearnerForCourseAction,
    ResendSetupEmailAction,
    learner_state_actions,
)
from freedom_ls.educator_interface.panels.learner.last_active import last_active_text
from freedom_ls.educator_interface.panels.learner.quick_view import (
    visible_earlier_runs,
    visible_registrations_with_progress,
)
from freedom_ls.learner_management.capabilities import (
    CHANGE_DEADLINES,
    VIEW_DEADLINES,
    can,
)
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import (
    CHANGE_LEARNER,
    account_has_system_access,
    account_used_elsewhere,
    available_to_organisation_expression,
    learner_status,
    may_change_any_account,
    may_change_learner_email,
    may_edit_learner_name,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import inactive_registrations_for_learner
from freedom_ls.reports.gather import (
    LearnerCourseDetail,
    gather_learner_course_details,
)

if TYPE_CHECKING:
    from freedom_ls.learner_management.queries import RequestUser

__all__ = [
    "LearnerAccountPanel",
    "LearnerCoursesPanel",
    "LearnerDetailsPanel",
    "account_note",
]

NOT_SET_UP = "They have not set up their account yet."
USED_ELSEWHERE_NAME = (
    "This account is also used elsewhere. Ask a site admin to change its name."
)
USED_ELSEWHERE_BOTH = (
    "This account is also used elsewhere. Ask a site admin to change its name or email."
)
STAFF_ROLE_EMAIL = (
    "This account has a staff role. Ask a site admin to change its email."
)
SYSTEM_ACCESS_BOTH = (
    "This account has system access. Ask a site admin to change its name. "
    "Only a superuser can change its email."
)
SYSTEM_ACCESS_EMAIL = (
    "This account has system access. Only a superuser can change its email."
)


def account_note(learner: Learner, viewer: RequestUser) -> str:
    """What the Account card tells `viewer` about changing the learner's
    account: that it is not set up, or who to ask for what they cannot change.
    "" when there is nothing of the sort to say."""
    if not is_pending(learner.user):
        return "" if may_edit_learner_name(viewer, learner) else USED_ELSEWHERE_NAME
    if may_change_learner_email(viewer, learner):
        return NOT_SET_UP
    if account_has_system_access(learner):
        if may_change_any_account(viewer, learner):
            return SYSTEM_ACCESS_EMAIL
        return SYSTEM_ACCESS_BOTH
    if account_used_elsewhere(learner):
        return USED_ELSEWHERE_BOTH
    return STAFF_ROLE_EMAIL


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


class LearnerAccountPanel(Panel):
    """The learner's account: whether it is set up and active, and who can
    change it, with Resend setup email, Change email and Deactivate or
    Reactivate in the footer. Shown to anyone who may take one of those
    actions."""

    model = Learner
    title = "Account"
    template_name = "educator_interface/panels/learner_account.html"
    refresh_events = (LEARNER_CHANGED,)

    def has_permission(self, request: HttpRequest) -> bool:
        return super().has_permission(request) and bool(self.available_actions)

    def get_actions(self) -> list[PanelAction]:
        return [
            ResendSetupEmailAction(),
            ChangeLearnerEmailAction(),
            *learner_state_actions(),
        ]

    def get_context_data(self) -> dict[str, object]:
        learner = cast(Learner, self.instance)
        context = super().get_context_data()
        context["learner"] = learner
        context["status"] = learner_status(learner)
        context["account_note"] = account_note(learner, self.request.user)
        return context


class CourseRowKind(StrEnum):
    CURRENT_RUN = "current_run"
    INACTIVE_REGISTRATION = "inactive_registration"
    EARLIER_RUN = "earlier_run"


@dataclass(frozen=True)
class CourseTabRow:
    """One row of a learner's Courses tab and the registration it stands for."""

    detail: LearnerCourseDetail
    registration: LearnerCourseRegistration | CohortCourseRegistration
    sharers: str | None
    deadline_summary: DeadlineSummary | None
    # The two buttons are set only when the viewer may take the action.
    offers_deactivate: bool = False
    # An inactive individual registration whose course the learner's organisation may
    # still use; reactivating registers the learner again.
    can_be_reactivated: bool = False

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
    def shows_progress(self) -> bool:
        """False for an inactive registration with no progress record: it has no progress to show."""
        return not (
            self.kind == CourseRowKind.INACTIVE_REGISTRATION
            and self.detail.course_progress_id is None
        )

    @property
    def can_deactivate(self) -> bool:
        """An active individual registration with no progress record. One with a
        record is deactivated from its learner course page."""
        return (
            self.offers_deactivate
            and self.kind == CourseRowKind.CURRENT_RUN
            and self.detail.course_progress_id is None
            and isinstance(self.registration, LearnerCourseRegistration)
            and self.registration.is_active
        )

    @property
    def has_actions(self) -> bool:
        """True when the row has a button."""
        return self.can_deactivate or self.can_be_reactivated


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
        # registrations it adds to. A row keeps only what has no learner course
        # page to hold it, and reactivating.
        return [
            RegisterLearnerForCourseAction(),
            DeactivateRegistrationAction(),
            ReactivateRegistrationAction(),
        ]

    @staticmethod
    def _current_records(details: list[LearnerCourseDetail]) -> list[CourseProgress]:
        """The record of each current run, in one query."""
        record_ids = [
            detail.course_progress_id
            for detail in details
            if detail.run.is_current and detail.course_progress_id is not None
        ]
        return list(
            CourseProgress.objects.filter(pk__in=record_ids).select_related(
                "site", "course"
            )
        )

    @staticmethod
    def _reactivatable_registration_ids(
        learner: Learner,
        details: list[LearnerCourseDetail],
        by_registration: dict[
            UUID, LearnerCourseRegistration | CohortCourseRegistration
        ],
    ) -> set[UUID]:
        """The inactive individual registrations a reactivation may reach: those
        whose course is available to the learner's organisation, in one query.
        Reactivating registers the learner again, which an educator may do only
        for such a course."""
        inactive = {
            detail.registration_id: by_registration[detail.registration_id].course_id
            for detail in details
            if not detail.is_active and detail.registration_id is not None
        }
        if not inactive:
            return set()
        available_courses = set(
            Course.objects.filter(pk__in=inactive.values())
            .filter(available_to_organisation_expression(learner.organisation))
            .values_list("pk", flat=True)
        )
        return {
            registration_id
            for registration_id, course_id in inactive.items()
            if course_id in available_courses
        }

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
        context = super().get_context_data()
        urls = cast("dict[str, str]", context["row_action_urls"])
        summaries = (
            deadline_summaries(self._current_records(details), timezone.now())
            if can_view_deadlines
            else {}
        )
        reactivatable_ids = (
            self._reactivatable_registration_ids(learner, details, by_registration)
            if "reactivate_registration" in urls
            else set()
        )
        context["can_view_deadlines"] = can_view_deadlines
        # Someone who may act on a registration reaches its page, where the
        # actions are, whether or not there is anything to read there yet.
        context["may_act"] = any(
            can(request.user, capability, learner)
            for capability in (
                CHANGE_LEARNER_REGISTRATION,
                CHANGE_LEARNER,
                CHANGE_DEADLINES,
            )
        )
        context["inactive_status_badge"] = active_status_badge(False)
        context["learner_name"] = learner.user.display_name
        context["show_learning_time"] = any(
            detail.learning_seconds is not None for detail in details
        )
        rows: list[CourseTabRow] = []
        for detail in details:
            registration = by_registration[cast(UUID, detail.registration_id)]
            rows.append(
                CourseTabRow(
                    detail=detail,
                    registration=registration,
                    sharers=registration.course.shared_by(request.organisation),
                    offers_deactivate="deactivate_registration" in urls,
                    can_be_reactivated=(detail.registration_id in reactivatable_ids),
                    deadline_summary=(
                        summaries.get(detail.course_progress_id)
                        if detail.course_progress_id is not None
                        else None
                    ),
                )
            )
        context["details"] = rows
        context["show_actions"] = any(row.has_actions for row in rows)
        return context

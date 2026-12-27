"""A course access backend with a gated access type, for tests of what callers
do with a backend's answers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from freedom_ls.course_access.backends import (
    AccessBadge,
    CourseAccessDecision,
    CourseAccessType,
    DashboardContribution,
    FreeOnlyCourseAccessBackend,
)
from freedom_ls.learner_management.utils import is_registered_for_course

if TYPE_CHECKING:
    from django.contrib.auth.models import AnonymousUser
    from django.http import HttpRequest

    from freedom_ls.accounts.models import User
    from freedom_ls.content_engine.models import Course

STAND_IN_GATED_ACCESS_TYPE = "stand_in_gated"
STAND_IN_GATED_CTA_URL = "/stand-in/gated-access/"
STAND_IN_GATED_CTA_LABEL = "Stand-in access"
STAND_IN_GATED_BADGE = AccessBadge(label="Stand-in gated")
STAND_IN_GATED_ENROLMENT_SUMMARY = "Stand-in enrolment"
STAND_IN_GATED_ACQUISITION_HEADING = "Stand-in heading"
STAND_IN_GATED_ACQUISITION_SUBTEXT = "Stand-in subtext"
STAND_IN_GATED_CONTRIBUTION = DashboardContribution(
    template_name="stand_in_course_access/dashboard_panel.html", context={}
)


class StandInGatedBackend(FreeOnlyCourseAccessBackend):
    """The free backend plus one access type that only a registration opens.

    Its dashboard panel is there for every visitor, signed in or not. The panel's
    template is on the template path only under `stand_in_gated_backend`.
    """

    _ALLOWED_ACCESS_TYPES = frozenset(
        {*CourseAccessType.values, STAND_IN_GATED_ACCESS_TYPE}
    )

    def get_access(
        self, *, user: User | AnonymousUser, course: Course
    ) -> CourseAccessDecision:
        if self.is_accessible_for_free(course=course) or is_registered_for_course(
            user, course
        ):
            return super().get_access(user=user, course=course)
        return CourseAccessDecision(
            cta_label=STAND_IN_GATED_CTA_LABEL,
            cta_url=STAND_IN_GATED_CTA_URL,
            can_self_register=False,
            can_access_content=False,
            enrolment_summary=STAND_IN_GATED_ENROLMENT_SUMMARY,
            acquisition_heading=STAND_IN_GATED_ACQUISITION_HEADING,
            acquisition_subtext=STAND_IN_GATED_ACQUISITION_SUBTEXT,
            is_accessible_for_free=False,
        )

    def is_accessible_for_free(self, *, course: Course) -> bool:
        return self.get_access_type(course=course) != STAND_IN_GATED_ACCESS_TYPE

    def get_access_badge(self, *, course: Course) -> AccessBadge | None:
        if self.is_accessible_for_free(course=course):
            return super().get_access_badge(course=course)
        return STAND_IN_GATED_BADGE

    def get_access_type(self, *, course: Course) -> str:
        """The configured access type. An invalid config reads as free."""
        try:
            config = self.validate_course_config(course.access_config)
        except ValueError:
            return str(CourseAccessType.FREE)
        return str(config["access_type"])

    def get_dashboard_contributions(
        self, *, user: User | AnonymousUser
    ) -> list[DashboardContribution]:
        return [STAND_IN_GATED_CONTRIBUTION]

    def get_dashboard_contributions_for_request(
        self, *, request: HttpRequest
    ) -> list[DashboardContribution]:
        return [STAND_IN_GATED_CONTRIBUTION]


STAND_IN_GATED_BACKEND = f"{__name__}.{StandInGatedBackend.__name__}"

"""Template tags shared by the educator interface's templates."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from datetime import datetime
from typing import cast
from uuid import UUID

from panel_framework.views import StatusBadge

from django import template

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.models import (
    ContentComment,
    ContentCommentReply,
    ContentCommentStatusChange,
)
from freedom_ls.content_comments.queries import comment_thread
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.avatars import PersonAvatar
from freedom_ls.educator_interface.panels.audit_log.targets import (
    TargetParts,
    target_parts,
)
from freedom_ls.educator_interface.panels.common.badges import retired_badge
from freedom_ls.educator_interface.panels.common.report import (
    flag_badge,
    flags_beside_status,
    progress_status_badge,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.learner.data_tables import (
    LearnerCourseCell,
    learner_course_cell,
)
from freedom_ls.learner_management.models import Learner, RunStartReason
from freedom_ls.reports.report_data import AtRiskFlag
from freedom_ls.site_aware_models.time_zones import site_zone_text

register = template.Library()


@register.simple_tag(name="progress_status_badge")
def progress_status_badge_tag(
    completion_percentage: int, has_any_progress: bool
) -> StatusBadge:
    """The progress status badge, for
    `{% progress_status_badge completion has_any_progress as badge %}`."""
    return progress_status_badge(completion_percentage, has_any_progress)


@register.simple_tag(name="flags_beside_status")
def flags_beside_status_tag(
    completion_percentage: int, has_any_progress: bool, flags: list[AtRiskFlag]
) -> list[AtRiskFlag]:
    """The flags badged beside the status badge, for
    `{% flags_beside_status completion has_any_progress flags as shown_flags %}`."""
    return flags_beside_status(completion_percentage, has_any_progress, flags)


@register.simple_tag(name="flag_badge")
def flag_badge_tag(flag: AtRiskFlag) -> StatusBadge:
    """The at-risk flag badge, for `{% flag_badge flag as badge %}`."""
    return flag_badge(flag)


@register.simple_tag(name="learner_course_cell")
def learner_course_cell_tag(learner: Learner) -> LearnerCourseCell:
    """The courses a learner's Courses cell shows, for `{% learner_course_cell object as cell %}`."""
    return learner_course_cell(learner)


@register.filter
def run_start_label(start_reason: str) -> str:
    """How a run started, as words: "Registered" or "Staff restart"."""
    return str(RunStartReason(start_reason).label)


@register.simple_tag(name="passed_badge")
def passed_badge_tag(passed: bool) -> StatusBadge:
    """The Passed or Failed badge for a quiz attempt that has a verdict, for `{% passed_badge attempt.passed as badge %}`."""
    return (
        StatusBadge("success", "Passed") if passed else StatusBadge("error", "Failed")
    )


@register.simple_tag(name="paused_badge")
def paused_badge_tag() -> StatusBadge:
    """The Paused badge of a course whose clock is stopped, for `{% paused_badge as badge %}`."""
    return StatusBadge("warning", "Paused")


@register.filter(name="site_zone_text")
def site_zone_text_filter(instant: datetime) -> str:
    """An instant in the site zone with the zone named, for `{{ due_at|site_zone_text }}`."""
    return site_zone_text(instant)


@register.simple_tag(takes_context=True, name="course_shared_by")
def course_shared_by_tag(context: template.Context, course: Course) -> str | None:
    """The other organisations that own `course`, as the request's organisation
    sees it, for `{% course_shared_by course as sharers %}`."""
    organisation = cast(OrganisationScopedRequest, context["request"]).organisation
    return course.shared_by(organisation)


@register.simple_tag(name="course_retired_badge")
def course_retired_badge_tag(course: Course) -> StatusBadge | None:
    """The Retired badge for a retired course, for `{% course_retired_badge course as badge %}`."""
    return retired_badge(course.retired_at)


@register.simple_tag(takes_context=True, name="course_label")
def course_label_tag(context: template.Context, course: Course) -> str:
    """The course's title with its other owners in brackets, as the request's
    organisation sees it, for `{% course_label course as label %}`."""
    organisation = cast(OrganisationScopedRequest, context["request"]).organisation
    return course.label_for(organisation)


@dataclasses.dataclass(frozen=True)
class RowAvatar:
    """An id-only row's avatar, ready to bind: the colour key as a plain
    (never localized) string, and the picture URL, empty for initials."""

    user_id: str
    picture_url: str


@register.simple_tag(name="learner_avatar")
def learner_avatar_tag(avatars: object, learner_id: UUID) -> RowAvatar:
    """The avatar for a row that holds only a learner id, for
    `{% learner_avatar avatars row.learner_id as avatar %}`.

    `avatars` maps learner id to PersonAvatar. An unresolved learner, or no
    `avatars` in the context at all, gives the learner id as the colour key
    and initials.
    """
    avatar = avatars.get(learner_id) if isinstance(avatars, Mapping) else None
    if not isinstance(avatar, PersonAvatar):
        return RowAvatar(str(learner_id), "")
    return RowAvatar(str(avatar.user_pk), avatar.picture_url or "")


@register.filter
def audit_target_parts(entry: AuditLogEntry) -> TargetParts:
    """The words of an entry's Target: its label and the people it names."""
    return target_parts(entry)


@register.filter(name="comment_thread")
def comment_thread_filter(
    comment: ContentComment,
) -> list[ContentCommentReply | ContentCommentStatusChange]:
    """A comment's replies and status changes in date order, from the rows
    `with_thread` read."""
    return comment_thread(comment)

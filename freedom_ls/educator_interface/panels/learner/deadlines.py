"""The learner course page's Deadlines panel: each dated item and the time limit, with the
deadline the learner has today and where it came from."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import cast
from uuid import UUID
from zoneinfo import ZoneInfo

from panel_framework.actions import PanelAction
from panel_framework.panels import DataTablePanel, Panel
from panel_framework.tables import BadgeColumn, Column, DataTable
from panel_framework.views import StatusBadge

from django.http import HttpRequest
from django.utils import timezone

from freedom_ls.base.date_display import (
    days_text,
    display_date,
    zoned_text,
)
from freedom_ls.deadlines.capabilities import CHANGE_DEADLINES, VIEW_DEADLINES
from freedom_ls.deadlines.loader import get_deadline_policy
from freedom_ls.deadlines.models import DeadlineExtension
from freedom_ls.deadlines.resolver import (
    CourseDeadlines,
    DeadlineSource,
    ResolvedDeadline,
    is_overdue,
)
from freedom_ls.deadlines.self_pause import count_pauses, self_pause_decision
from freedom_ls.educator_interface.events import LEARNER_CHANGED
from freedom_ls.educator_interface.panels.learner.deadline_actions import (
    SOURCE_LABELS,
    TIME_LIMIT_LABEL,
    TIME_LIMIT_PARAM,
    ExtendDeadline,
    ExtendDeadlineForRow,
    PauseCourse,
    ResumeCourse,
    RevokeExtension,
    SetDeadline,
    extension_target_label,
    record_deadlines,
)
from freedom_ls.learner_management.capabilities import can
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import completed_collection_item_ids

__all__ = [
    "DeadlineRow",
    "ExtensionRow",
    "LearnerCourseDeadlinesPanel",
    "LearnerCourseDeadlinesTable",
    "LearnerCourseExtensionsPanel",
    "LearnerCourseExtensionsTable",
    "LearnerCoursePausePanel",
    "deadline_rows",
    "extension_rows",
]

NO_DEADLINE_TEXT = "No deadline"
OVERDUE_BADGE = StatusBadge("error", "Overdue")
REVOKED_BADGE = StatusBadge("muted", "Revoked")


@dataclass(frozen=True)
class DeadlineRow:
    """One deadline on the learner course page: a dated collection item or the time limit."""

    # The item's title, or "Time limit".
    label: str
    # None for the time limit.
    collection_item_id: UUID | None
    # The due instant in the site zone, or "No deadline".
    due_text: str
    # "Course default", "Cohort" or "This learner".
    source_label: str
    # "moved by 3 days" when pauses or extensions shifted the deadline, else "".
    shift_text: str
    is_overdue: bool

    @property
    def has_deadline(self) -> bool:
        return self.due_text != NO_DEADLINE_TEXT

    @property
    def deadline_param(self) -> str:
        """What a row's Extend deadline and Set deadline triggers send to name this row."""
        if self.collection_item_id is None:
            return TIME_LIMIT_PARAM
        return str(self.collection_item_id)

    @property
    def overdue_badge(self) -> StatusBadge | None:
        return OVERDUE_BADGE if self.is_overdue else None


def _row(
    label: str,
    collection_item_id: UUID | None,
    resolved: ResolvedDeadline,
    completed: bool,
    now: datetime,
) -> DeadlineRow:
    return DeadlineRow(
        label=label,
        collection_item_id=collection_item_id,
        due_text=(
            zoned_text(resolved.due_at)
            if resolved.due_at is not None
            else NO_DEADLINE_TEXT
        ),
        source_label=SOURCE_LABELS[resolved.source] if resolved.source else "",
        shift_text=(
            f"moved by {days_text(resolved.shift_days)}" if resolved.shift_days else ""
        ),
        is_overdue=is_overdue(resolved, completed, now),
    )


def _has_row(resolved: ResolvedDeadline) -> bool:
    """A deadline is listed when it is set, or when an override says there is none."""
    return resolved.due_at is not None or (
        resolved.source is not None and resolved.source != DeadlineSource.CONTENT
    )


def deadline_rows(
    deadlines: CourseDeadlines,
    titles: Mapping[UUID, str],
    completed_ids: Collection[UUID],
    now: datetime,
    *,
    course_complete: bool,
) -> list[DeadlineRow]:
    """One row per item that has a deadline, in the order of `titles`, then the time limit.

    An item with no due instant still gets a row when a cohort or the learner overrode it
    to have none, so the educator sees the override. The time limit is met only once the
    course is complete."""
    rows = [
        _row(title, item_id, resolved, item_id in completed_ids, now)
        for item_id, title in titles.items()
        if (resolved := deadlines.items.get(item_id)) is not None and _has_row(resolved)
    ]
    if _has_row(deadlines.time_limit):
        rows.append(
            _row(TIME_LIMIT_LABEL, None, deadlines.time_limit, course_complete, now)
        )
    return rows


class LearnerCourseDeadlinesTable(DataTable):
    cards_when_narrow = True
    noun = "deadlines"
    noun_singular = "deadline"
    empty_message = "No deadlines."

    @staticmethod
    def get_columns() -> list[Column]:
        text = "cotton/data-table-cells/text.html"
        return [
            Column(
                header="Item",
                template_name=text,
                attr="label",
                card="primary",
            ),
            Column(
                header="Due",
                template_name=text,
                attr="due_text",
                cell_class="whitespace-nowrap tabular-nums",
            ),
            Column(header="Set by", template_name=text, attr="source_label"),
            Column(header="Moved", template_name=text, attr="shift_text"),
            BadgeColumn(
                header="Status",
                template_name="cotton/data-table-cells/badge.html",
                badge=lambda row: cast(DeadlineRow, row).overdue_badge,
            ),
            Column(
                header="",
                template_name="educator_interface/data-table-cells/deadline_actions.html",
                card="secondary",
            ),
        ]

    @staticmethod
    def get_row_label(row: object) -> str:
        return cast(DeadlineRow, row).label


class LearnerCourseDeadlinesPanel(DataTablePanel):
    """The learner's dated items and time limit with their effective deadlines. Shown only
    to a viewer who may see the learner's deadlines."""

    model = CourseProgress
    title = "Deadlines"
    template_name = "educator_interface/panels/learner_course_deadlines_table.html"
    region_template_name = (
        "educator_interface/panels/learner_course_deadlines_region.html"
    )
    data_table = LearnerCourseDeadlinesTable
    table_key = "learner_course_deadlines"
    refresh_events = (LEARNER_CHANGED,)

    def has_permission(self, request: HttpRequest) -> bool:
        return super().has_permission(request) and can(
            request.user, VIEW_DEADLINES, cast(CourseProgress, self.instance).learner
        )

    def get_actions(self) -> list[PanelAction]:
        return [ExtendDeadline(), ExtendDeadlineForRow(), SetDeadline()]

    def get_row_sequence(self, request: HttpRequest) -> Sequence[object]:
        record = cast(CourseProgress, self.instance)
        deadlines = record_deadlines(self.ctx, record)
        titles = {
            item.pk: item.child.title if item.child is not None else str(item.pk)
            for item in record.course.viewable_collection_items()
        }
        return deadline_rows(
            deadlines,
            titles,
            completed_collection_item_ids(record),
            timezone.now(),
            course_complete=record.completed_time is not None,
        )


@dataclass(frozen=True)
class ExtensionRow:
    """One extension the record holds."""

    extension: DeadlineExtension
    # The item's title, "Time limit" or "Whole course".
    target_label: str
    days_text: str
    # The granting educator's name, or "System".
    set_by_label: str
    granted_text: str
    # "" unless the viewer holds change_deadlines.
    reason: str
    # "Revoked by Ada, 10 Mar 2026, 10:00 UTC", or "" while the extension stands.
    revoked_text: str = ""

    @property
    def revoked_badge(self) -> StatusBadge | None:
        return REVOKED_BADGE if self.extension.is_revoked else None


def _revoked_text(extension: DeadlineExtension, zone: ZoneInfo) -> str:
    if extension.revoked_at is None:
        return ""
    who = extension.revoked_by.display_name if extension.revoked_by else "System"
    return f"Revoked by {who}, {zoned_text(extension.revoked_at.astimezone(zone))}"


def extension_rows(
    deadlines: CourseDeadlines, titles: Mapping[UUID, str], *, show_reasons: bool
) -> list[ExtensionRow]:
    """One row per extension, newest first. An item the course no longer lists keeps its
    row, labelled by its id."""

    return [
        ExtensionRow(
            extension=extension,
            target_label=extension_target_label(extension, titles),
            days_text=days_text(extension.days),
            set_by_label=(
                extension.set_by.display_name if extension.set_by else "System"
            ),
            granted_text=zoned_text(extension.granted_at.astimezone(deadlines.zone)),
            reason=extension.reason if show_reasons else "",
            revoked_text=_revoked_text(extension, deadlines.zone),
        )
        for extension in deadlines.extensions
    ]


class LearnerCourseExtensionsTable(DataTable):
    cards_when_narrow = True
    noun = "extensions"
    noun_singular = "extension"
    empty_message = "No extensions."

    @staticmethod
    def get_columns() -> list[Column]:
        text = "cotton/data-table-cells/text.html"
        return [
            Column(
                header="Target", template_name=text, attr="target_label", card="primary"
            ),
            Column(header="Added", template_name=text, attr="days_text"),
            Column(header="Set by", template_name=text, attr="set_by_label"),
            Column(
                header="Granted",
                template_name=text,
                attr="granted_text",
                cell_class="whitespace-nowrap tabular-nums",
            ),
            Column(header="Reason", template_name=text, attr="reason"),
            BadgeColumn(
                header="Status",
                template_name="cotton/data-table-cells/badge.html",
                badge=lambda row: cast(ExtensionRow, row).revoked_badge,
            ),
            Column(header="Revoked", template_name=text, attr="revoked_text"),
            Column(
                header="",
                template_name="educator_interface/data-table-cells/extension_actions.html",
                card="secondary",
            ),
        ]

    @staticmethod
    def get_row_label(row: object) -> str:
        return cast(ExtensionRow, row).target_label


class LearnerCourseExtensionsPanel(DataTablePanel):
    """The extensions the record holds, newest first. Shown only to a viewer who may see
    the learner's deadlines; the reasons only to one who may change them."""

    model = CourseProgress
    title = "Extensions"
    data_table = LearnerCourseExtensionsTable
    table_key = "learner_course_extensions"
    refresh_events = (LEARNER_CHANGED,)

    def has_permission(self, request: HttpRequest) -> bool:
        return super().has_permission(request) and can(
            request.user, VIEW_DEADLINES, cast(CourseProgress, self.instance).learner
        )

    def get_actions(self) -> list[PanelAction]:
        return [RevokeExtension()]

    def get_row_sequence(self, request: HttpRequest) -> Sequence[object]:
        record = cast(CourseProgress, self.instance)
        titles = {
            item.pk: item.child.title if item.child is not None else str(item.pk)
            for item in record.course.viewable_collection_items(include_retired=True)
        }
        return extension_rows(
            record_deadlines(self.ctx, record),
            titles,
            show_reasons=can(request.user, CHANGE_DEADLINES, record.learner),
        )


@dataclass(frozen=True)
class PauseLine:
    """What the panel says about the learner's open pause."""

    # "Paused since 10 Mar 2026, 12:00 UTC".
    since_text: str
    # "Resumes 20 Mar 2026", or "" when no resume date was planned.
    resumes_text: str
    # The pausing educator's name, or "System" when the pause has no recorded actor.
    paused_by: str
    # The reason given, "" when none was given or the viewer may not read it.
    reason: str


@dataclass(frozen=True)
class PolicyRow:
    label: str
    value: str


def pause_line(deadlines: CourseDeadlines, *, show_reason: bool) -> PauseLine | None:
    pause = deadlines.pause
    if pause is None:
        return None
    return PauseLine(
        since_text=f"Paused since {zoned_text(pause.started_at.astimezone(deadlines.zone))}",
        resumes_text=(
            f"Resumes {display_date(pause.planned_resume_on)}"
            if pause.planned_resume_on
            else ""
        ),
        paused_by=pause.started_by.display_name if pause.started_by else "System",
        reason=pause.reason if show_reason else "",
    )


def policy_rows(record: CourseProgress) -> list[PolicyRow]:
    """The pause policy the learner is under and how much of it they have used."""
    policy = get_deadline_policy().resolve(record)
    may_pause = self_pause_decision(record, policy=policy).enabled
    return [
        PolicyRow("Learners may pause", "Yes" if may_pause else "No"),
        PolicyRow(
            "Pauses allowed",
            str(policy.max_pauses) if policy.max_pauses else "No limit",
        ),
        PolicyRow(
            "Longest pause",
            days_text(policy.max_pause_days) if policy.max_pause_days else "No limit",
        ),
        PolicyRow("Pauses used", str(count_pauses(record))),
    ]


class LearnerCoursePausePanel(Panel):
    """Whether the learner's course is paused, the pause policy they are under, and the
    buttons that pause or resume it. Shown only to a viewer who may see the learner's
    deadlines."""

    model = CourseProgress
    title = "Pause and policy"
    template_name = "educator_interface/panels/learner_course_deadlines.html"
    refresh_events = (LEARNER_CHANGED,)

    def has_permission(self, request: HttpRequest) -> bool:
        return super().has_permission(request) and can(
            request.user, VIEW_DEADLINES, cast(CourseProgress, self.instance).learner
        )

    def get_actions(self) -> list[PanelAction]:
        return [PauseCourse(), ResumeCourse()]

    def get_context_data(self) -> dict[str, object]:
        record = cast(CourseProgress, self.instance)
        user = self.request.user
        may_change = can(user, CHANGE_DEADLINES, record.learner)
        return {
            **super().get_context_data(),
            "pause": pause_line(
                record_deadlines(self.ctx, record), show_reason=may_change
            ),
            # Nobody pauses their own course past the limit, whatever they hold.
            "viewer_can_pause": may_change and user.pk != record.learner.user_id,
            "policy_rows": policy_rows(record),
        }

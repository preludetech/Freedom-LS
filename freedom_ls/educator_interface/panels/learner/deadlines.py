"""The learner course page's Deadlines panel: each dated item and the time limit, with the
deadline the learner has today and where it came from."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import cast
from uuid import UUID

from panel_framework.panels import DataTablePanel
from panel_framework.tables import BadgeColumn, Column, DataTable
from panel_framework.views import StatusBadge

from django.http import HttpRequest
from django.utils import timezone

from freedom_ls.base.date_display import days_text
from freedom_ls.deadlines.resolver import (
    CourseDeadlines,
    DeadlineSource,
    ResolvedDeadline,
    course_deadlines,
    is_overdue,
)
from freedom_ls.educator_interface.events import LEARNER_CHANGED
from freedom_ls.learner_management.capabilities import VIEW_DEADLINES, can
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import completed_collection_item_ids
from freedom_ls.site_aware_models.time_zones import site_zone_text

__all__ = [
    "DeadlineRow",
    "LearnerCourseDeadlinesPanel",
    "LearnerCourseDeadlinesTable",
    "deadline_rows",
]

SOURCE_LABELS = {
    DeadlineSource.CONTENT: "Course default",
    DeadlineSource.COHORT_REGISTRATION: "Cohort",
    DeadlineSource.LEARNER: "This learner",
}

TIME_LIMIT_LABEL = "Time limit"
OVERDUE_BADGE = StatusBadge("error", "Overdue")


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
            site_zone_text(resolved.due_at)
            if resolved.due_at is not None
            else "No deadline"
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
) -> list[DeadlineRow]:
    """One row per item that has a deadline, in the order of `titles`, then the time limit.

    An item with no due instant still gets a row when a cohort or the learner overrode it
    to have none, so the educator sees the override."""
    rows = [
        _row(title, item_id, resolved, item_id in completed_ids, now)
        for item_id, title in titles.items()
        if (resolved := deadlines.items.get(item_id)) is not None and _has_row(resolved)
    ]
    if _has_row(deadlines.time_limit):
        rows.append(_row(TIME_LIMIT_LABEL, None, deadlines.time_limit, False, now))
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
        ]

    @staticmethod
    def get_row_label(row: object) -> str:
        return cast(DeadlineRow, row).label


class LearnerCourseDeadlinesPanel(DataTablePanel):
    """The learner's dated items and time limit with their effective deadlines. Shown only
    to a viewer who may see the learner's deadlines."""

    model = CourseProgress
    title = "Deadlines"
    data_table = LearnerCourseDeadlinesTable
    table_key = "learner_course_deadlines"
    refresh_events = (LEARNER_CHANGED,)

    def has_permission(self, request: HttpRequest) -> bool:
        return super().has_permission(request) and can(
            request.user, VIEW_DEADLINES, cast(CourseProgress, self.instance).learner
        )

    def get_row_sequence(self, request: HttpRequest) -> Sequence[object]:
        record = cast(CourseProgress, self.instance)
        deadlines = self.ctx.once(
            ("course_deadlines", record.pk), lambda: course_deadlines(record)
        )
        titles = {
            item.pk: item.child.title if item.child is not None else str(item.pk)
            for item in record.course.viewable_collection_items()
        }
        return deadline_rows(
            deadlines,
            titles,
            completed_collection_item_ids(record),
            timezone.now(),
        )

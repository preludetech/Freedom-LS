"""A record's deadlines boiled down to what a list row shows: the next deadline ahead, whether
one has already passed, and the open pause."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from freedom_ls.deadlines.models import CoursePause
from freedom_ls.deadlines.resolver import CourseDeadlines, course_deadlines_for
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import (
    completed_collection_item_ids_by_course_progress,
)


@dataclass(frozen=True)
class DeadlineSummary:
    # The earliest unmet deadline still ahead.
    next_due_at: datetime | None
    # Some unmet deadline has passed.
    is_overdue: bool
    # The open pause.
    pause: CoursePause | None


def deadline_summary(
    deadlines: CourseDeadlines,
    now: datetime,
    *,
    completed_ids: Collection[UUID],
    course_complete: bool,
) -> DeadlineSummary:
    """The summary of one record's deadlines.

    An item is met once its collection item id is in `completed_ids`; the time limit is met
    only when the course is complete."""
    unmet = [
        resolved.due_at
        for item_id, resolved in deadlines.items.items()
        if item_id not in completed_ids and resolved.due_at is not None
    ]
    if not course_complete and deadlines.time_limit.due_at is not None:
        unmet.append(deadlines.time_limit.due_at)
    ahead = [due_at for due_at in unmet if due_at >= now]
    return DeadlineSummary(
        next_due_at=min(ahead, default=None),
        is_overdue=any(due_at < now for due_at in unmet),
        pause=deadlines.pause,
    )


def deadline_summaries(
    records: Iterable[CourseProgress], now: datetime
) -> dict[UUID, DeadlineSummary]:
    """Each record's summary, keyed by record id, in a fixed number of queries whatever the
    number of records. The records carry their site and course."""
    records = list(records)
    deadlines = course_deadlines_for(records, now=now)
    completed = completed_collection_item_ids_by_course_progress(
        record.pk for record in records
    )
    return {
        record.pk: deadline_summary(
            deadlines[record.pk],
            now,
            completed_ids=completed.get(record.pk, set()),
            course_complete=record.completed_time is not None,
        )
        for record in records
    }

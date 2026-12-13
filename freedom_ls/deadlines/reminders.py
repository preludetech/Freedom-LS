"""The decisions behind a deadline reminder, as pure functions with no database access.

Which deadlines of a record are unmet, which reminder each gets at a given instant, and
the sentence a learner reads about them."""

from __future__ import annotations

from datetime import date, datetime
from typing import NamedTuple
from uuid import UUID

from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from freedom_ls.base.date_display import display_date
from freedom_ls.deadlines.models import DeadlineReminderKind, ExtensionTarget
from freedom_ls.deadlines.resolver import CourseDeadlines


class UnmetDeadline(NamedTuple):
    collection_item_id: UUID | None  # None is the course time limit
    due_at: datetime


class ReminderClaim(NamedTuple):
    collection_item_id: UUID | None
    kind: DeadlineReminderKind
    days_before: int
    due_at: datetime

    @property
    def target_kind(self) -> ExtensionTarget:
        """The payload's name for what the deadline is on: an item, or the time limit."""
        if self.collection_item_id is not None:
            return ExtensionTarget.COLLECTION_ITEM
        return ExtensionTarget.TIME_LIMIT


def unmet_deadlines(
    deadlines: CourseDeadlines, completed_item_ids: set[UUID]
) -> list[UnmetDeadline]:
    """Each incomplete collection item with a deadline, then the time limit when it has one."""
    unmet = [
        UnmetDeadline(item_id, resolved.due_at)
        for item_id, resolved in deadlines.items.items()
        if resolved.due_at is not None and item_id not in completed_item_ids
    ]
    if deadlines.time_limit.due_at is not None:
        unmet.append(UnmetDeadline(None, deadlines.time_limit.due_at))
    return unmet


def reminder_for(deadline: UnmetDeadline, now: datetime) -> ReminderClaim | None:
    """The reminder this deadline gets at `now`, or None when it gets none."""
    if now > deadline.due_at:
        return ReminderClaim(
            deadline.collection_item_id,
            DeadlineReminderKind.MISSED,
            0,
            deadline.due_at,
        )
    return None


def learner_summary(
    *,
    course_title: str,
    item_titles: list[str],
    local_date: date,
    time_limit: bool,
) -> str:
    """The sentence a learner reads about the missed deadlines that share a date.

    Says "deadline" and never "due" or "overdue". `local_date` is the deadline's date in
    the site's zone."""
    date_text = display_date(local_date)
    if time_limit:
        return _("Your time to finish %(course)s ended on %(date)s.") % {
            "course": course_title,
            "date": date_text,
        }
    if len(item_titles) == 1:
        return _("The deadline for %(item)s in %(course)s passed on %(date)s.") % {
            "item": item_titles[0],
            "course": course_title,
            "date": date_text,
        }
    return ngettext(
        "The deadline for %(count)d item in %(course)s passed on %(date)s.",
        "The deadline for %(count)d items in %(course)s passed on %(date)s.",
        len(item_titles),
    ) % {"count": len(item_titles), "course": course_title, "date": date_text}

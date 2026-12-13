"""The decisions behind a deadline reminder, as pure functions with no database access.

Which deadlines of a record are unmet, which reminder each gets at a given instant, and
the sentence a learner reads about them."""

from __future__ import annotations

from datetime import datetime, time
from typing import NamedTuple
from uuid import UUID
from zoneinfo import ZoneInfo

from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from freedom_ls.base.date_display import display_date, display_time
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


def reminder_for(
    deadline: UnmetDeadline, now: datetime, zone: ZoneInfo
) -> ReminderClaim | None:
    """The reminder this deadline gets at `now`, or None when it gets none.

    A deadline that has passed is missed. One still ahead is due today when its date in the
    site's `zone` is today's date there, which can differ from the server's date."""
    if now > deadline.due_at:
        kind = DeadlineReminderKind.MISSED
    elif deadline.due_at.astimezone(zone).date() == now.astimezone(zone).date():
        kind = DeadlineReminderKind.DUE_TODAY
    else:
        return None
    return ReminderClaim(deadline.collection_item_id, kind, 0, deadline.due_at)


def learner_summary(
    *,
    kind: DeadlineReminderKind,
    course_title: str,
    item_title: str | None,
    count: int,
    due_at: datetime,
    zone: ZoneInfo,
    time_limit: bool = False,
) -> str:
    """The sentence a learner reads about the deadlines of one kind that share a date.

    Says "deadline" and never "due" or "overdue". `item_title` names the item when the group
    is a single collection item; `count` is the number of items otherwise. A single item
    whose deadline carries a time of day gets that time, read in the site's `zone`."""
    local = due_at.astimezone(zone)
    values = {
        "course": course_title,
        "date": display_date(local.date()),
        "item": item_title,
        "count": count,
    }
    if time_limit:
        return _time_limit_text(kind) % values
    if item_title is None:
        return _items_text(kind, count) % values
    if local.time() == time.max:
        return _item_text(kind, with_time=False) % values
    with timezone.override(zone):
        values["time"] = display_time(local)
    return _item_text(kind, with_time=True) % values


def _time_limit_text(kind: DeadlineReminderKind) -> str:
    if kind == DeadlineReminderKind.DUE_TODAY:
        return _("Your time to finish %(course)s ends today, %(date)s.")
    return _("Your time to finish %(course)s ended on %(date)s.")


def _items_text(kind: DeadlineReminderKind, count: int) -> str:
    if kind == DeadlineReminderKind.DUE_TODAY:
        return ngettext(
            "%(count)d item in %(course)s has a deadline today, %(date)s.",
            "%(count)d items in %(course)s have a deadline today, %(date)s.",
            count,
        )
    return ngettext(
        "The deadline for %(count)d item in %(course)s passed on %(date)s.",
        "The deadline for %(count)d items in %(course)s passed on %(date)s.",
        count,
    )


def _item_text(kind: DeadlineReminderKind, *, with_time: bool) -> str:
    if kind == DeadlineReminderKind.DUE_TODAY:
        if with_time:
            return _(
                "The deadline for %(item)s in %(course)s is today, %(date)s, at %(time)s."
            )
        return _("The deadline for %(item)s in %(course)s is today, %(date)s.")
    if with_time:
        return _(
            "The deadline for %(item)s in %(course)s passed on %(date)s, at %(time)s."
        )
    return _("The deadline for %(item)s in %(course)s passed on %(date)s.")

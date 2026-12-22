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

from freedom_ls.base.date_display import days_text, display_date, display_time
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


def days_until(due_at: datetime, now: datetime, zone: ZoneInfo) -> int:
    """Whole calendar days from today to the deadline's date, both read in the site's `zone`,
    which can differ from the server's date."""
    return (due_at.astimezone(zone).date() - now.astimezone(zone).date()).days


def reminder_for(
    deadline: UnmetDeadline,
    days_before: tuple[int, ...],
    now: datetime,
    zone: ZoneInfo,
) -> ReminderClaim | None:
    """The one reminder this deadline gets at `now`, the most relevant, or None.

    Missed once it has passed, due today on its date, otherwise approaching at the smallest
    days-before value that reaches it: a run between two values waits for the next, and a
    late run never raises an earlier kind than the current one."""
    item_id = deadline.collection_item_id
    if now > deadline.due_at:
        return ReminderClaim(item_id, DeadlineReminderKind.MISSED, 0, deadline.due_at)
    days = days_until(deadline.due_at, now, zone)
    if days == 0:
        return ReminderClaim(
            item_id, DeadlineReminderKind.DUE_TODAY, 0, deadline.due_at
        )
    reaching = [value for value in days_before if value >= days]
    if not reaching:
        return None
    return ReminderClaim(
        item_id, DeadlineReminderKind.APPROACHING, min(reaching), deadline.due_at
    )


def learner_summary(
    *,
    kind: DeadlineReminderKind,
    course_title: str,
    item_title: str | None,
    count: int,
    due_at: datetime,
    now: datetime,
    zone: ZoneInfo,
    time_limit: bool = False,
) -> str:
    """The sentence a learner reads about the deadlines of one kind that share a date.

    Says "deadline" and never "due" or "overdue". `item_title` names the item when the group
    is a single collection item; `count` is the number of items otherwise. A single item
    whose deadline carries a time of day gets that time, read in the site's `zone` and
    naming it, since the stored sentence reads the same for every learner. An
    approaching deadline says how far away it is, counted from `now`: the real distance,
    not the days-before value that triggered the reminder."""
    local = due_at.astimezone(zone)
    with_time = not time_limit and item_title is not None and local.time() != time.max
    values: dict[str, object] = {
        "course": course_title,
        "date": display_date(local.date()),
        "item": item_title,
        "count": count,
    }
    if with_time:
        values["time"] = _zoned_time(local, zone)
    if kind == DeadlineReminderKind.APPROACHING:
        days = days_until(due_at, now, zone)
        when = _approaching_when(local, zone, days, with_time=with_time)
        values["when"] = when
        # "tomorrow" stands without a preposition; a dated day takes "on".
        values["on_when"] = when if days == 1 else _("on %(when)s") % {"when": when}
        return _approaching_text(item_title, time_limit, count) % values
    if time_limit:
        return _time_limit_text(kind) % values
    if item_title is None:
        return _items_text(kind, count) % values
    return _item_text(kind, with_time=with_time) % values


def _zoned_time(local: datetime, zone: ZoneInfo) -> str:
    """The time of day with the zone named: "17:00 SAST"."""
    with timezone.override(zone):
        return f"{display_time(local)} {local.tzname()}"


def _approaching_when(
    local: datetime, zone: ZoneInfo, days: int, *, with_time: bool
) -> str:
    """The date a future deadline falls on, with how far away it is: "3 Nov 2026, in 5
    days", or "tomorrow, 3 Nov 2026" one day out."""
    date_text = display_date(local.date())
    if with_time:
        date_text = _("%(date)s, at %(time)s") % {
            "date": date_text,
            "time": _zoned_time(local, zone),
        }
    if days == 1:
        return _("tomorrow, %(date)s") % {"date": date_text}
    return _("%(date)s, in %(days)s") % {"date": date_text, "days": days_text(days)}


def _approaching_text(item_title: str | None, time_limit: bool, count: int) -> str:
    if time_limit:
        return _("Your time to finish %(course)s ends %(on_when)s.")
    if item_title is None:
        return ngettext(
            "%(count)d item in %(course)s has a deadline %(on_when)s.",
            "%(count)d items in %(course)s have a deadline %(on_when)s.",
            count,
        )
    return _("The deadline for %(item)s in %(course)s is %(when)s.")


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


def educator_summary(
    count: int, course_title: str, cohort_name: str | None = None
) -> str:
    """The sentence an educator reads about the learners who have missed a deadline in a
    course, of one cohort when `cohort_name` is given."""
    values = {"count": count, "cohort": cohort_name, "course": course_title}
    if cohort_name is None:
        return (
            ngettext(
                "%(count)d learner has missed a deadline in %(course)s.",
                "%(count)d learners have missed a deadline in %(course)s.",
                count,
            )
            % values
        )
    return (
        ngettext(
            "%(count)d learner in %(cohort)s has missed a deadline in %(course)s.",
            "%(count)d learners in %(cohort)s have missed a deadline in %(course)s.",
            count,
        )
        % values
    )

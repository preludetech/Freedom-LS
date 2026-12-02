"""The presence rule: how often a learner must interact with a course page."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.models import CoursePart, Topic
from freedom_ls.content_engine.models.courses import live_collection_items
from freedom_ls.form_engine.models import Form

if TYPE_CHECKING:
    from freedom_ls.content_engine.models import ContentCollectionItem, Course

DEFAULT_WARNING_SECONDS = 60


@dataclass(frozen=True)
class PresenceRule:
    interval_seconds: int
    warning_seconds: int
    exit: PresenceExit


def _own_rule(holder: Topic | Form | CoursePart) -> PresenceRule | None:
    """The rule the holder's own columns state, with the defaults applied. An interval
    of None or 0 is no rule."""
    interval = holder.presence_interval_seconds
    if not interval:
        return None
    return PresenceRule(
        interval_seconds=interval,
        warning_seconds=holder.presence_warning_seconds or DEFAULT_WARNING_SECONDS,
        exit=PresenceExit(holder.presence_exit or PresenceExit.DASHBOARD),
    )


def resolve_presence_rule(
    course: Course, collection_item: ContentCollectionItem
) -> PresenceRule | None:
    """The rule a placement answers to. A child that states an interval speaks for
    itself, whole: its warning and exit are not borrowed from its part, and an
    interval of 0 turns the part's rule off for it. Otherwise the part holding the
    placement supplies its own rule."""
    child = collection_item.child
    if child is None:
        return None
    if child.presence_interval_seconds is not None:
        return _own_rule(child)
    part = _part_holding(course, collection_item)
    return None if part is None else _own_rule(part)


def _part_holding(
    course: Course, collection_item: ContentCollectionItem
) -> CoursePart | None:
    """The part whose placement list holds this placement.

    Matched by placement pk, not by content: a topic placed in two parts has two
    placements, and each answers to its own part.
    """
    for part_placement in live_collection_items(course):
        part = part_placement.child
        if isinstance(part, CoursePart) and any(
            placement.pk == collection_item.pk
            for placement in live_collection_items(part)
        ):
            return part
    return None


def enforced_presence_rule(
    course: Course,
    collection_item: ContentCollectionItem,
    *,
    paused: bool,
    closed: bool,
) -> PresenceRule | None:
    """The rule a page enforces. A paused or closed page asks nothing of the learner."""
    if paused or closed:
        return None
    return resolve_presence_rule(course, collection_item)


def presence_duration_text(seconds: int) -> str:
    """A span of seconds as words: 150 is "2 minutes 30 seconds"."""
    minutes, remainder = divmod(seconds, 60)
    parts = []
    if minutes:
        parts.append(f"{minutes} minute{'' if minutes == 1 else 's'}")
    if remainder or not minutes:
        parts.append(f"{remainder} second{'' if remainder == 1 else 's'}")
    return " ".join(parts)

"""The presence rule: how often a learner must interact with a course page."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.models import Topic

if TYPE_CHECKING:
    from freedom_ls.content_engine.models import ContentCollectionItem, Course

DEFAULT_WARNING_SECONDS = 60


@dataclass(frozen=True)
class PresenceRule:
    interval_seconds: int
    warning_seconds: int
    exit: PresenceExit


def _own_rule(holder: Topic) -> PresenceRule | None:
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
    child = collection_item.child
    return _own_rule(child) if isinstance(child, Topic) else None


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

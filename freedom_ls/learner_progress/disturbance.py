"""What a disturbance does to a quiz sitting at a placement."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from freedom_ls.form_engine.enums import Disturbance

if TYPE_CHECKING:
    from freedom_ls.learner_progress.models import CourseFormAttempt


@dataclass(frozen=True)
class DisturbanceRule:
    """The outcome of a disturbance (auto-fail or auto-mark) and the presence
    timeout the placement is configured with."""

    outcome: Disturbance
    timeout_seconds: int


def presence_server_tolerance(timeout_seconds: int) -> timedelta:
    """How long past a lapse the server waits before it acts. The page exits
    on time by its own clock; this margin covers the ping throttle window and
    a slow round trip, so the server never beats a page that is about to exit."""
    return timedelta(seconds=min(timeout_seconds // 4, 5) + 10)


def _last_interaction(course_form_attempt: CourseFormAttempt) -> datetime:
    # A sitting nobody has interacted with since it began counts from its start.
    return (
        course_form_attempt.last_interaction_at
        or course_form_attempt.form_progress.start_time
    )


def pause_spared(
    course_form_attempt: CourseFormAttempt, spared_before: datetime | None
) -> bool:
    """Whether a pause interrupted the sitting: nothing has touched it since
    the pause began, so the learner did not leave it."""
    return (
        spared_before is not None
        and _last_interaction(course_form_attempt) <= spared_before
    )


def away_at(
    course_form_attempt: CourseFormAttempt,
    now: datetime,
    *,
    spared_before: datetime | None,
) -> datetime | None:
    """The instant the sitting became away, or None when it is not away."""
    timeout = course_form_attempt.presence_timeout_seconds
    if timeout is None or pause_spared(course_form_attempt, spared_before):
        return None
    instant = _last_interaction(course_form_attempt) + timedelta(seconds=timeout)
    return instant if now > instant + presence_server_tolerance(timeout) else None

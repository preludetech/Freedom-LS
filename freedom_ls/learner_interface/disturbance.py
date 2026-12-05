"""Ending the open quiz sittings of a learner who has left them."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import TYPE_CHECKING

import sentry_sdk

from django.db.models import QuerySet

from freedom_ls.deadlines.queries import latest_pause_start
from freedom_ls.form_engine.enums import DisturbanceKind
from freedom_ls.learner_interface.presence import disturbance_rule_for
from freedom_ls.learner_progress.disturbance import DisturbanceRule, pause_spared
from freedom_ls.learner_progress.models import CourseFormAttempt

if TYPE_CHECKING:
    from freedom_ls.accounts.models import User


def _open_attempts(
    attempts: QuerySet[CourseFormAttempt],
) -> QuerySet[CourseFormAttempt]:
    """The open course form attempts in the queryset that still have a placement."""
    return attempts.filter(
        form_progress__completed_time__isnull=True, collection_item__isnull=False
    ).select_related(
        "form_progress__form", "course_progress__course", "collection_item"
    )


def _rule_for(attempt: CourseFormAttempt) -> DisturbanceRule | None:
    if attempt.collection_item is None:
        return None
    return disturbance_rule_for(
        attempt.course_progress.course,
        attempt.collection_item,
        attempt.form_progress.form,
    )


def _complete_each(
    attempts: QuerySet[CourseFormAttempt],
    complete: Callable[[CourseFormAttempt, DisturbanceRule], bool],
) -> tuple[int, int]:
    """Run `complete` on every open ruled attempt and return how many it
    completed and how many failed. A failure is reported and the rest carry
    on: one malformed quiz must not strand the others, or fail a sign-out."""
    completed = failed = 0
    for attempt in _open_attempts(attempts):
        try:
            rule = _rule_for(attempt)
            if rule is not None and complete(attempt, rule):
                completed += 1
        except Exception as exc:
            sentry_sdk.capture_exception(exc)
            failed += 1
    return completed, failed


def disturb_open_sittings_on_logout(user: User, now: datetime) -> None:
    # The base manager: the receiver also runs for logouts outside a learner page.
    _complete_each(
        CourseFormAttempt._base_manager.filter(form_progress__user=user),
        lambda attempt, rule: (
            not pause_spared(attempt, latest_pause_start(attempt.course_progress))
            and attempt.form_progress.complete_disturbed(
                DisturbanceKind.LOGOUT, now, rule.outcome
            )
        ),
    )

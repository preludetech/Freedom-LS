"""Ending the open quiz sittings of a learner who has left them."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, NamedTuple

import sentry_sdk

from django.db.models import (
    DateTimeField,
    ExpressionWrapper,
    F,
    QuerySet,
    Value,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from freedom_ls.deadlines.queries import latest_pause_start
from freedom_ls.form_engine.enums import DisturbanceKind
from freedom_ls.learner_interface.presence import disturbance_rule_for
from freedom_ls.learner_progress.disturbance import (
    DisturbanceRule,
    away_at,
    pause_spared,
)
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


class DisturbedSittingSweep(NamedTuple):
    completed: int
    failed: int


def _possibly_away(now: datetime) -> QuerySet[CourseFormAttempt]:
    # Coarse on purpose: the tolerance and the pause rule are applied per row by
    # away_at, so they have one definition.
    return (
        CourseFormAttempt._base_manager.filter(presence_timeout_seconds__isnull=False)
        .annotate(
            lapse=ExpressionWrapper(
                Coalesce("last_interaction_at", "form_progress__start_time")
                + F("presence_timeout_seconds") * Value(timedelta(seconds=1)),
                output_field=DateTimeField(),
            )
        )
        .filter(lapse__lt=now)
    )


def _complete_if_away(attempt: CourseFormAttempt, rule: DisturbanceRule) -> bool:
    instant = away_at(
        attempt,
        timezone.now(),
        spared_before=latest_pause_start(attempt.course_progress),
    )
    # No lock of the sweep's own: complete() locks the sitting and releases it
    # before its receivers write the course progress record, which a request
    # locks first.
    return instant is not None and attempt.form_progress.complete_disturbed(
        DisturbanceKind.AWAY, instant, rule.outcome
    )


def complete_disturbed_sittings() -> DisturbedSittingSweep:
    """Complete every open sitting, on every site, whose learner has been away
    past its presence timeout, with disturbance kind `away`. Writes no AutoExit."""
    return DisturbedSittingSweep(
        *_complete_each(_possibly_away(timezone.now()), _complete_if_away)
    )

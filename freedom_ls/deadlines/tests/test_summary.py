"""The deadline summary: freedom_ls/deadlines/summary.py."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from freedom_ls.deadlines.models import CoursePause
from freedom_ls.deadlines.resolver import (
    NO_DEADLINE,
    CourseDeadlines,
    DeadlineSource,
    ResolvedDeadline,
)
from freedom_ls.deadlines.summary import DeadlineSummary, deadline_summary

NOW = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)


def _due(days: int) -> ResolvedDeadline:
    return ResolvedDeadline(
        due_at=NOW + timedelta(days=days), source=DeadlineSource.CONTENT
    )


def _deadlines(
    items: dict[UUID, ResolvedDeadline] | None = None,
    time_limit: ResolvedDeadline = NO_DEADLINE,
    pause: CoursePause | None = None,
) -> CourseDeadlines:
    return CourseDeadlines(
        items=items or {}, time_limit=time_limit, zone=ZoneInfo("UTC"), pause=pause
    )


def _summary(
    deadlines: CourseDeadlines,
    completed_ids: set[UUID] | None = None,
    course_complete: bool = False,
) -> DeadlineSummary:
    return deadline_summary(
        deadlines,
        NOW,
        completed_ids=completed_ids or set(),
        course_complete=course_complete,
    )


def test_the_next_deadline_is_the_earliest_unmet_one_still_ahead() -> None:
    first, second = uuid4(), uuid4()

    summary = _summary(_deadlines({first: _due(5), second: _due(2)}, _due(9)))

    assert summary.next_due_at == NOW + timedelta(days=2)
    assert not summary.is_overdue


def test_an_unmet_deadline_that_has_passed_makes_the_summary_overdue() -> None:
    late, ahead = uuid4(), uuid4()

    summary = _summary(_deadlines({late: _due(-1), ahead: _due(3)}))

    assert summary.is_overdue
    assert summary.next_due_at == NOW + timedelta(days=3)


def test_a_completed_item_is_ignored() -> None:
    done = uuid4()

    summary = _summary(_deadlines({done: _due(-1)}), completed_ids={done})

    assert summary == DeadlineSummary(next_due_at=None, is_overdue=False, pause=None)


def test_the_time_limit_is_unmet_until_the_course_is_complete() -> None:
    deadlines = _deadlines(time_limit=_due(-2))

    assert _summary(deadlines).is_overdue
    assert not _summary(deadlines, course_complete=True).is_overdue


def test_a_deadline_set_to_none_is_not_a_deadline() -> None:
    summary = _summary(_deadlines({uuid4(): NO_DEADLINE}))

    assert summary.next_due_at is None
    assert not summary.is_overdue


def test_no_deadlines_gives_an_empty_summary() -> None:
    assert _summary(_deadlines()) == DeadlineSummary(
        next_due_at=None, is_overdue=False, pause=None
    )


def test_the_open_pause_is_carried_with_and_without_a_planned_resume() -> None:
    without = CoursePause(started_at=NOW, reason="Leave")
    with_resume = CoursePause(
        started_at=NOW, reason="Leave", planned_resume_on=date(2026, 4, 1)
    )

    assert _summary(_deadlines(pause=without)).pause is without
    assert _summary(_deadlines(pause=with_resume)).pause is with_resume

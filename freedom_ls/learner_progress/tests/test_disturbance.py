"""When a quiz sitting counts as away, and when a pause spares it."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
import time_machine

from freedom_ls.learner_progress.disturbance import away_at
from freedom_ls.learner_progress.factories import CourseFormAttemptFactory

LAST_INTERACTION = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)
TIMEOUT = 100
# A 100 second timeout is 10 + min(100 // 4, 5) = 15 seconds of tolerance.
LAPSE = LAST_INTERACTION + timedelta(seconds=TIMEOUT)


def _attempt(**fields: object):
    return CourseFormAttemptFactory(
        last_interaction_at=LAST_INTERACTION, presence_timeout_seconds=TIMEOUT, **fields
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("seconds_after_lapse", "is_away"),
    [(0, False), (15, False), (16, True)],
)
def test_a_sitting_is_away_only_past_the_lapse_and_the_tolerance(
    mock_site_context, seconds_after_lapse: int, is_away: bool
) -> None:
    attempt = _attempt()

    result = away_at(
        attempt,
        LAPSE + timedelta(seconds=seconds_after_lapse),
        spared_before=None,
    )

    assert (result == LAPSE) is is_away
    assert (result is None) is not is_away


@pytest.mark.django_db
def test_a_sitting_with_no_stored_timeout_is_never_away(mock_site_context) -> None:
    attempt = CourseFormAttemptFactory(last_interaction_at=LAST_INTERACTION)

    assert away_at(attempt, LAPSE + timedelta(days=1), spared_before=None) is None


@pytest.mark.django_db
@pytest.mark.parametrize("pause_offset_seconds", [0, 30])
def test_a_sitting_untouched_since_a_pause_began_is_spared(
    mock_site_context, pause_offset_seconds: int
) -> None:
    attempt = _attempt()
    pause_start = LAST_INTERACTION + timedelta(seconds=pause_offset_seconds)

    assert (
        away_at(attempt, LAPSE + timedelta(days=1), spared_before=pause_start) is None
    )


@pytest.mark.django_db
def test_a_sitting_touched_after_a_pause_began_is_not_spared(
    mock_site_context,
) -> None:
    attempt = _attempt()
    pause_start = LAST_INTERACTION - timedelta(seconds=1)

    result = away_at(attempt, LAPSE + timedelta(days=1), spared_before=pause_start)

    assert result == LAPSE


@pytest.mark.django_db
def test_a_sitting_never_interacted_with_counts_from_its_start(
    mock_site_context,
) -> None:
    attempt = CourseFormAttemptFactory(presence_timeout_seconds=TIMEOUT)
    start = datetime(2026, 5, 4, 9, 0, tzinfo=UTC)
    form_progress = attempt.form_progress
    form_progress.start_time = start
    form_progress.save()

    with time_machine.travel(start, tick=False):
        result = away_at(attempt, start + timedelta(days=1), spared_before=None)

    assert result == start + timedelta(seconds=TIMEOUT)

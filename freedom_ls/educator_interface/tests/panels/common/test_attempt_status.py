"""Tests for freedom_ls.educator_interface.panels.common.attempt_status."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from panel_framework.views import StatusBadge

from freedom_ls.educator_interface.panels.common.attempt_status import (
    AttemptStatusLines,
    attempt_status_lines,
    attempt_status_text,
)
from freedom_ls.learner_progress.attempts import AttemptDecision, AttemptRefusal

OPENS_AT = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("decision", "attempt_count", "expected"),
    [
        pytest.param(None, 2, AttemptStatusLines("2"), id="no-decision"),
        pytest.param(
            AttemptDecision(used=2, max_attempts=3, left=1),
            2,
            AttemptStatusLines("2 of 3 used", left_text="1 left"),
            id="capped-with-attempts-left",
        ),
        pytest.param(
            AttemptDecision(used=2, max_attempts=0, left=None),
            2,
            AttemptStatusLines("2"),
            id="uncapped",
        ),
        pytest.param(
            AttemptDecision(used=1, max_attempts=3, left=2),
            4,
            AttemptStatusLines("1 of 3 used", left_text="2 left"),
            id="capped-shows-the-decisions-own-count",
        ),
        pytest.param(
            AttemptDecision(
                used=1, max_attempts=3, left=2, refusal=AttemptRefusal.PASSED
            ),
            1,
            AttemptStatusLines("1 of 3 used"),
            id="passed-with-a-cap-has-no-left-line",
        ),
        pytest.param(
            AttemptDecision(
                used=3,
                max_attempts=3,
                left=0,
                refusal=AttemptRefusal.NO_ATTEMPTS_LEFT,
            ),
            3,
            AttemptStatusLines(
                "3 of 3 used", badge=StatusBadge("error", "No attempts left")
            ),
            id="no-attempts-left-shows-the-badge-and-no-left-line",
        ),
        pytest.param(
            AttemptDecision(
                used=1,
                max_attempts=3,
                left=2,
                opens_at=OPENS_AT,
                refusal=AttemptRefusal.WAITING,
            ),
            1,
            AttemptStatusLines("1 of 3 used", left_text="2 left", opens_at=OPENS_AT),
            id="waiting-with-a-cap-shows-left-and-when-it-opens",
        ),
        pytest.param(
            AttemptDecision(
                used=2,
                max_attempts=0,
                left=None,
                opens_at=OPENS_AT,
                refusal=AttemptRefusal.WAITING,
            ),
            2,
            AttemptStatusLines("2", opens_at=OPENS_AT),
            id="waiting-without-a-cap-shows-the-count-and-when-it-opens",
        ),
        pytest.param(
            AttemptDecision(
                used=2, max_attempts=0, left=None, refusal=AttemptRefusal.PASSED
            ),
            2,
            AttemptStatusLines("2"),
            id="passed-without-a-cap-shows-the-count",
        ),
    ],
)
def test_attempt_status_lines(
    decision: AttemptDecision | None,
    attempt_count: int,
    expected: AttemptStatusLines,
) -> None:
    assert attempt_status_lines(decision, attempt_count) == expected


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(
            AttemptStatusLines("2 of 3 used", left_text="1 left"),
            "2 of 3 used, 1 left",
            id="attempts-left",
        ),
        pytest.param(
            AttemptStatusLines(
                "3 of 3 used",
                badge=StatusBadge("error", "No attempts left"),
            ),
            "3 of 3 used, no attempts left",
            id="spent",
        ),
        pytest.param(AttemptStatusLines("3 of 3 used"), "3 of 3 used", id="passed"),
        pytest.param(AttemptStatusLines("2"), "2", id="wait-only-quiz"),
    ],
)
def test_attempt_status_text(lines: AttemptStatusLines, expected: str) -> None:
    assert attempt_status_text(lines) == expected

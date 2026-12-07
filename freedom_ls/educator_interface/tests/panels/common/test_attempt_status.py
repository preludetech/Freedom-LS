"""Tests for freedom_ls.educator_interface.panels.common.attempt_status."""

from __future__ import annotations

import pytest

from freedom_ls.educator_interface.panels.common.attempt_status import (
    AttemptStatusLines,
    attempt_status_lines,
)
from freedom_ls.learner_progress.attempts import AttemptDecision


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
    ],
)
def test_attempt_status_lines(
    decision: AttemptDecision | None,
    attempt_count: int,
    expected: AttemptStatusLines,
) -> None:
    assert attempt_status_lines(decision, attempt_count) == expected

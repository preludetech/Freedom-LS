"""Tests for the progress status a recomputed completion falls in."""

from __future__ import annotations

import pytest

from freedom_ls.reports.statuses import ProgressStatus, progress_status


@pytest.mark.parametrize(
    ("completion", "has_any_progress", "expected"),
    [
        (0, False, ProgressStatus.NOT_STARTED),
        (0, True, ProgressStatus.IN_PROGRESS),
        (50, False, ProgressStatus.IN_PROGRESS),
        (50, True, ProgressStatus.IN_PROGRESS),
        (100, True, ProgressStatus.COMPLETE),
    ],
)
def test_a_completion_percentage_and_recorded_activity_map_to_a_status(
    completion: int, has_any_progress: bool, expected: ProgressStatus
) -> None:
    assert progress_status(completion, has_any_progress) is expected


def test_the_status_labels_are_the_words_educators_read() -> None:
    assert [status.label for status in ProgressStatus] == [
        "Not started",
        "In progress",
        "Complete",
    ]

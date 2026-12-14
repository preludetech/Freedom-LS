"""The one definition of a learner's progress status, shared by every surface."""

from __future__ import annotations

from django.db.models import TextChoices


class ProgressStatus(TextChoices):
    NOT_STARTED = "not_started", "Not started"
    IN_PROGRESS = "in_progress", "In progress"
    COMPLETE = "complete", "Complete"


def progress_status(
    completion_percentage: int, has_any_progress: bool
) -> ProgressStatus:
    """The status a recomputed completion percentage and the learner's
    recorded activity fall in.

    "Not started" means nothing recorded at all: a failed quiz sitting or an
    opened topic completes nothing, yet the learner has begun, so any record
    reads in progress even at 0%. Never "complete" before every item is done.
    """
    if completion_percentage >= 100:
        return ProgressStatus.COMPLETE
    if completion_percentage <= 0 and not has_any_progress:
        return ProgressStatus.NOT_STARTED
    return ProgressStatus.IN_PROGRESS

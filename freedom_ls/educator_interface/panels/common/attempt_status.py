"""The wording of a learner's attempt status at a quiz."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from panel_framework.views import StatusBadge

from freedom_ls.learner_progress.attempts import AttemptDecision

__all__ = ["AttemptStatusLines", "attempt_status_lines"]


@dataclass(frozen=True)
class AttemptStatusLines:
    """An attempt status as the lines an educator page prints, top to bottom."""

    first_line: str
    left_text: str | None = None
    badge: StatusBadge | None = None
    opens_at: datetime | None = None


def attempt_status_lines(
    decision: AttemptDecision | None, attempt_count: int
) -> AttemptStatusLines:
    """The one source of the attempt status wording, for the Quiz results cell,
    its card and the attempt review page.

    `attempt_count` is what a quiz with no cap shows; a capped quiz shows the
    decision's own count, which is the count at the placement the rule judged."""
    if decision is None:
        return AttemptStatusLines(first_line=str(attempt_count))
    capped = decision.max_attempts > 0
    first_line = (
        f"{decision.used} of {decision.max_attempts} used"
        if capped
        else str(attempt_count)
    )
    return AttemptStatusLines(
        first_line, left_text=f"{decision.left} left" if capped else None
    )

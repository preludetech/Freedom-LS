"""The wording of a learner's attempt status at a quiz."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from panel_framework.views import StatusBadge

from freedom_ls.learner_progress.attempts import AttemptDecision, AttemptRefusal
from freedom_ls.reports.at_risk import NoAttemptsLeftRule

__all__ = ["AttemptStatusLines", "attempt_status_lines", "attempt_status_text"]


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
    if decision.refusal is AttemptRefusal.NO_ATTEMPTS_LEFT:
        # The badge is the at-risk flag's own, so the cell and the flag beside
        # the learner's name cannot drift apart in wording or tone.
        return AttemptStatusLines(
            first_line,
            badge=StatusBadge(NoAttemptsLeftRule.severity, NoAttemptsLeftRule.label),
        )
    if decision.refusal is AttemptRefusal.PASSED:
        # A passed quiz is finished with: what is left no longer matters.
        return AttemptStatusLines(first_line)
    return AttemptStatusLines(
        first_line,
        left_text=f"{decision.left} left" if capped else None,
        # Set only while a wait runs.
        opens_at=decision.opens_at,
    )


def attempt_status_text(lines: AttemptStatusLines) -> str:
    """The status on one line, for a details row, which has room for neither a
    badge nor a second line."""
    if lines.badge is not None:
        return f"{lines.first_line}, {lines.badge.label.lower()}"
    if lines.left_text:
        return f"{lines.first_line}, {lines.left_text}"
    return lines.first_line

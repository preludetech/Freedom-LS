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
    # The first line without "used", for a row whose label already says it.
    count: str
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
        return AttemptStatusLines(str(attempt_count), str(attempt_count))
    capped = decision.max_attempts > 0
    count = (
        f"{decision.used} of {decision.max_attempts}" if capped else str(attempt_count)
    )
    first_line = f"{count} used" if capped else count
    if decision.refusal is AttemptRefusal.NO_ATTEMPTS_LEFT:
        # The badge is the at-risk flag's own, so the cell and the flag beside
        # the learner's name cannot drift apart in wording or tone.
        return AttemptStatusLines(
            first_line,
            count,
            badge=StatusBadge(NoAttemptsLeftRule.severity, NoAttemptsLeftRule.label),
        )
    if decision.refusal is AttemptRefusal.PASSED:
        # A passed quiz is finished with: what is left no longer matters.
        return AttemptStatusLines(first_line, count)
    return AttemptStatusLines(
        first_line,
        count,
        # Set only while a wait runs.
        opens_at=decision.opens_at,
    )


def attempt_status_text(lines: AttemptStatusLines) -> str:
    """The status on one line, for a details row labelled as attempts used, which
    has room for neither a badge nor a second line."""
    if lines.badge is not None:
        return f"{lines.count}, {lines.badge.label.lower()}"
    return lines.count

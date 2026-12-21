"""At-risk rule protocol and the rule set the cohort report evaluates.

A rule is a small object: a stable `id`, a human-readable `label`, a
`severity`, and an `evaluate(learner)` method returning a reason string or
None. Adding, removing or reordering a rule is a one-line change to
AT_RISK_RULES at the foot of this module, and needs no edit to the gathering
or rendering code.

`LearnerDetailLike` is a structural stand-in for the real per-learner report
row, `freedom_ls.reports.gather.LearnerDetail`. It carries only the fields the
rules below actually read. Because `typing.Protocol` is duck-typed, the real
dataclass needs no inheritance from it — it only needs to expose the same
attributes. `report_generated_at` is the single instant the whole report (and
therefore every rule) is evaluated against, so two rules can never disagree
about what "now" was.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Protocol

from django.utils.text import get_text_list

from freedom_ls.learner_progress.attempts import AttemptRefusal

if TYPE_CHECKING:
    from freedom_ls.learner_progress.attempts import AttemptDecision


class QuizResultLike(Protocol):
    """The subset of a per-quiz outcome the base rules read."""

    @property
    def completed_at(self) -> datetime | None: ...
    @property
    def passed(self) -> bool | None: ...
    @property
    def counted_completed_at(self) -> datetime | None: ...
    @property
    def counted_passed(self) -> bool | None: ...
    @property
    def title(self) -> str: ...
    @property
    def attempt_status(self) -> AttemptDecision | None: ...
    @property
    def pass_percentage(self) -> int | None: ...


class LearnerDetailLike(Protocol):
    """The subset of a per-learner report row the base rules read.

    Read-only properties, so a frozen dataclass satisfies it.
    """

    @property
    def has_any_progress(self) -> bool: ...
    @property
    def completed_item_count(self) -> int: ...
    @property
    def total_item_count(self) -> int: ...
    @property
    def last_completed_at(self) -> datetime | None: ...
    @property
    def report_generated_at(self) -> datetime: ...
    @property
    def quiz_results(self) -> Sequence[QuizResultLike]: ...


class AtRiskRule(Protocol):
    """A single at-risk check: identity, display label, severity, evaluator."""

    id: str
    label: str
    severity: str
    # False when the reason only restates the label, so a screen or download
    # that shows the label as a badge can leave the reason out.
    reason_adds_information: bool

    def evaluate(self, learner: LearnerDetailLike) -> str | None: ...

    # A rule may also define `flag_label(self, learner) -> str` to word its
    # badge per learner (naming the quiz, say). It is optional and not part of
    # this protocol, so a downstream rule need not define it; without it the
    # badge reads `label`.


# How heavily the report draws a rule's flags: a role token name, so a badge
# is coloured by the theme rather than by this module.
SEVERITY_ERROR = "error"
SEVERITY_WARNING = "warning"


class NoRecordedActivityRule:
    id = "no_activity"
    label = "No recorded activity"
    severity = SEVERITY_ERROR
    reason_adds_information = False

    def evaluate(self, learner: LearnerDetailLike) -> str | None:
        # A learner with no course items to complete -- a cohort registered
        # for no course, or for an empty one -- has nothing to have started,
        # so there is no activity to miss.
        if learner.total_item_count == 0 or learner.has_any_progress:
            return None
        return "Has not started any course item."


class FailedLatestQuizAttemptRule:
    id = "failed_latest_quiz"
    label = "Failed most recent quiz"
    severity = SEVERITY_ERROR
    reason_adds_information = False

    def evaluate(self, learner: LearnerDetailLike) -> str | None:
        latest: QuizResultLike | None = None
        latest_completed_at: datetime | None = None
        for result in learner.quiz_results:
            completed_at = result.counted_completed_at
            if completed_at is None:
                continue
            if latest_completed_at is None or completed_at > latest_completed_at:
                latest = result
                latest_completed_at = completed_at
        # A quiz with quiz_pass_percentage unset yields passed=None: no pass
        # mark, no verdict, no flag.
        if latest is not None and latest.counted_passed is False:
            return "Failed their most recent quiz attempt."
        return None


class InactiveForDaysRule:
    id = "inactive"
    label = "No activity recently"
    severity = SEVERITY_WARNING
    reason_adds_information = True

    def __init__(self, days: int = 7) -> None:
        self.days = days

    def evaluate(self, learner: LearnerDetailLike) -> str | None:
        # A learner with no completions at all is NoRecordedActivityRule's
        # concern, not this one.
        if learner.last_completed_at is None:
            return None
        # Finishing everything ends the activity rather than lapsing it, so a
        # complete learner is never inactive however long ago they finished.
        if learner.completed_item_count >= learner.total_item_count:
            return None
        elapsed = learner.report_generated_at - learner.last_completed_at
        if elapsed <= timedelta(days=self.days):
            return None
        return f"No activity recorded in over {self.days} days."


class NoAttemptsLeftRule:
    id = "no_attempts_left"
    label = "No attempts left"
    severity = SEVERITY_ERROR
    reason_adds_information = False

    def _exhausted_quiz_titles(self, learner: LearnerDetailLike) -> list[str]:
        # Asked of the refusal, never of the count: a learner who passed on
        # their last allowed sitting has none left either and is not at risk.
        # A quiz with no pass mark has no sitting that can pass, so using every
        # attempt there is no sign of trouble: no pass mark, no flag.
        return [
            result.title
            for result in learner.quiz_results
            if result.pass_percentage is not None
            and result.attempt_status is not None
            and result.attempt_status.refusal is AttemptRefusal.NO_ATTEMPTS_LEFT
        ]

    def evaluate(self, learner: LearnerDetailLike) -> str | None:
        titles = self._exhausted_quiz_titles(learner)
        if not titles:
            return None
        return f"No attempts left at {get_text_list(titles, 'and')}."

    def flag_label(self, learner: LearnerDetailLike) -> str:
        titles = self._exhausted_quiz_titles(learner)
        return f"No attempts left: {get_text_list(titles, 'and')}"


AT_RISK_RULES: list[AtRiskRule] = [
    NoRecordedActivityRule(),
    FailedLatestQuizAttemptRule(),
    InactiveForDaysRule(days=7),
    NoAttemptsLeftRule(),
]

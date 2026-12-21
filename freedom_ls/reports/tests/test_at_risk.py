"""Tests for the at-risk rules (freedom_ls.reports.at_risk)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

import pytest
import time_machine

from django.utils import timezone

from freedom_ls.learner_progress.attempts import AttemptDecision, AttemptRefusal
from freedom_ls.reports.at_risk import (
    AT_RISK_RULES,
    FailedLatestQuizAttemptRule,
    InactiveForDaysRule,
    NoAttemptsLeftRule,
    NoRecordedActivityRule,
)


@dataclass
class _QuizResult:
    completed_at: datetime | None = None
    passed: bool | None = None
    counted_completed_at: datetime | None = None
    counted_passed: bool | None = None
    title: str = "A quiz"
    attempt_status: AttemptDecision | None = None
    pass_percentage: int | None = 80


@dataclass
class _Learner:
    """A minimal stand-in for the future gather.LearnerDetail, built by hand.

    Only carries the fields the base at-risk rules read.
    """

    has_any_progress: bool = True
    completed_item_count: int = 0
    total_item_count: int = 5
    last_completed_at: datetime | None = None
    report_generated_at: datetime = field(default_factory=timezone.now)
    quiz_results: list[_QuizResult] = field(default_factory=list)


class TestNoRecordedActivityRule:
    def test_flags_learner_with_no_progress(self) -> None:
        learner = _Learner(has_any_progress=False)

        reason = NoRecordedActivityRule().evaluate(learner)

        assert reason == "Has not started any course item."

    def test_silent_for_learner_with_progress(self) -> None:
        learner = _Learner(has_any_progress=True)

        reason = NoRecordedActivityRule().evaluate(learner)

        assert reason is None

    def test_silent_for_learner_with_nothing_to_do(self) -> None:
        """No course items to start means nothing has been left unstarted."""
        learner = _Learner(has_any_progress=False, total_item_count=0)

        reason = NoRecordedActivityRule().evaluate(learner)

        assert reason is None


class TestFailedLatestQuizAttemptRule:
    def test_label_is_short_enough_for_a_badge_on_a_phone_card(self) -> None:
        """The label used to read "Failed most recent quiz attempt", which overflowed a card at 375px."""
        assert FailedLatestQuizAttemptRule.label == "Failed most recent quiz"

    def test_silent_when_no_quiz_results(self) -> None:
        learner = _Learner(quiz_results=[])

        reason = FailedLatestQuizAttemptRule().evaluate(learner)

        assert reason is None

    def test_silent_when_latest_attempt_passed(self) -> None:
        now = timezone.now()
        learner = _Learner(
            quiz_results=[_QuizResult(counted_completed_at=now, counted_passed=True)]
        )

        reason = FailedLatestQuizAttemptRule().evaluate(learner)

        assert reason is None

    def test_flags_when_latest_attempt_failed(self) -> None:
        now = timezone.now()
        learner = _Learner(
            quiz_results=[_QuizResult(counted_completed_at=now, counted_passed=False)]
        )

        reason = FailedLatestQuizAttemptRule().evaluate(learner)

        assert reason == "Failed their most recent quiz attempt."

    def test_silent_when_latest_attempt_has_no_pass_mark(self) -> None:
        now = timezone.now()
        learner = _Learner(
            quiz_results=[_QuizResult(counted_completed_at=now, counted_passed=None)]
        )

        reason = FailedLatestQuizAttemptRule().evaluate(learner)

        assert reason is None

    def test_judges_only_the_most_recent_attempt_by_completion_time(self) -> None:
        earlier = timezone.now()
        later = earlier + timedelta(hours=1)
        learner = _Learner(
            quiz_results=[
                _QuizResult(counted_completed_at=later, counted_passed=True),
                _QuizResult(counted_completed_at=earlier, counted_passed=False),
            ]
        )

        reason = FailedLatestQuizAttemptRule().evaluate(learner)

        assert reason is None

    def test_silent_when_the_quiz_has_no_counted_sitting(self) -> None:
        """A quiz whose only sitting a course restart ended has nothing to judge."""
        learner = _Learner(
            quiz_results=[
                _QuizResult(
                    completed_at=timezone.now(),
                    passed=False,
                    counted_completed_at=None,
                    counted_passed=None,
                )
            ]
        )

        reason = FailedLatestQuizAttemptRule().evaluate(learner)

        assert reason is None

    def test_judges_the_counted_sitting_not_a_later_failed_restart_sitting(
        self,
    ) -> None:
        now = timezone.now()
        learner = _Learner(
            quiz_results=[
                _QuizResult(
                    completed_at=now,
                    passed=False,
                    counted_completed_at=now - timedelta(hours=1),
                    counted_passed=True,
                )
            ]
        )

        reason = FailedLatestQuizAttemptRule().evaluate(learner)

        assert reason is None

    def test_flags_when_the_counted_sitting_failed(self) -> None:
        now = timezone.now()
        learner = _Learner(
            quiz_results=[
                _QuizResult(
                    completed_at=now,
                    passed=None,
                    counted_completed_at=now - timedelta(hours=1),
                    counted_passed=False,
                )
            ]
        )

        reason = FailedLatestQuizAttemptRule().evaluate(learner)

        assert reason == "Failed their most recent quiz attempt."


class TestInactiveForDaysRule:
    def test_silent_when_learner_has_no_completions_at_all(self) -> None:
        learner = _Learner(last_completed_at=None)

        reason = InactiveForDaysRule(days=7).evaluate(learner)

        assert reason is None

    def test_silent_at_exactly_the_threshold(self) -> None:
        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            last_completed_at = timezone.now()
        with time_machine.travel("2026-01-08T00:00:00Z", tick=False):
            now = timezone.now()
        learner = _Learner(last_completed_at=last_completed_at, report_generated_at=now)

        reason = InactiveForDaysRule(days=7).evaluate(learner)

        assert reason is None

    def test_flags_one_day_past_the_threshold(self) -> None:
        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            last_completed_at = timezone.now()
        with time_machine.travel("2026-01-09T00:00:00Z", tick=False):
            now = timezone.now()
        learner = _Learner(last_completed_at=last_completed_at, report_generated_at=now)

        reason = InactiveForDaysRule(days=7).evaluate(learner)

        assert reason == "No activity recorded in over 7 days."

    def test_silent_once_everything_is_complete(self) -> None:
        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            last_completed_at = timezone.now()
        with time_machine.travel("2026-01-31T00:00:00Z", tick=False):
            now = timezone.now()
        learner = _Learner(
            completed_item_count=5,
            total_item_count=5,
            last_completed_at=last_completed_at,
            report_generated_at=now,
        )

        reason = InactiveForDaysRule(days=7).evaluate(learner)

        assert reason is None

    def test_threshold_is_a_constructor_parameter(self) -> None:
        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            last_completed_at = timezone.now()
        with time_machine.travel("2026-01-05T00:00:00Z", tick=False):
            now = timezone.now()
        learner = _Learner(last_completed_at=last_completed_at, report_generated_at=now)

        reason = InactiveForDaysRule(days=3).evaluate(learner)

        assert reason == "No activity recorded in over 3 days."


class TestAtRiskRules:
    def test_a_learner_can_trip_more_than_one_rule(self) -> None:
        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            last_completed_at = timezone.now()
        with time_machine.travel("2026-01-09T00:00:00Z", tick=False):
            now = timezone.now()
        learner = _Learner(
            has_any_progress=True,
            last_completed_at=last_completed_at,
            report_generated_at=now,
            quiz_results=[
                _QuizResult(
                    counted_completed_at=last_completed_at, counted_passed=False
                )
            ],
        )

        reasons = {rule.id: rule.evaluate(learner) for rule in AT_RISK_RULES}
        tripped = {rule_id for rule_id, reason in reasons.items() if reason is not None}

        assert tripped == {"failed_latest_quiz", "inactive"}


_SPENT = AttemptDecision(
    used=3, max_attempts=3, left=0, refusal=AttemptRefusal.NO_ATTEMPTS_LEFT
)


class TestNoAttemptsLeftRule:
    def test_flags_a_quiz_with_no_attempts_left_and_names_it(self) -> None:
        learner = _Learner(
            quiz_results=[_QuizResult(title="Navigation quiz", attempt_status=_SPENT)]
        )

        reason = NoAttemptsLeftRule().evaluate(learner)

        assert reason == "No attempts left at Navigation quiz."

    @pytest.mark.parametrize(
        "status",
        [
            # Passed on the last allowed sitting: none left, but not at risk.
            AttemptDecision(
                used=3, max_attempts=3, left=0, refusal=AttemptRefusal.PASSED
            ),
            AttemptDecision(
                used=1, max_attempts=3, left=2, refusal=AttemptRefusal.WAITING
            ),
            None,
            AttemptDecision(used=2, max_attempts=0, left=None, refusal=None),
        ],
        ids=["passed-on-last", "waiting", "not-attempt-limited", "wait-only"],
    )
    def test_silent_unless_the_refusal_is_no_attempts_left(
        self, status: AttemptDecision | None
    ) -> None:
        learner = _Learner(quiz_results=[_QuizResult(attempt_status=status)])

        reason = NoAttemptsLeftRule().evaluate(learner)

        assert reason is None

    def test_silent_for_a_quiz_with_no_pass_mark(self) -> None:
        # With no pass mark no sitting can pass, so using every attempt is not
        # a sign of trouble.
        learner = _Learner(
            quiz_results=[_QuizResult(attempt_status=_SPENT, pass_percentage=None)]
        )

        reason = NoAttemptsLeftRule().evaluate(learner)

        assert reason is None

    def test_names_every_spent_quiz(self) -> None:
        learner = _Learner(
            quiz_results=[
                _QuizResult(title="Navigation quiz", attempt_status=_SPENT),
                _QuizResult(title="Weather quiz", attempt_status=_SPENT),
            ]
        )

        reason = NoAttemptsLeftRule().evaluate(learner)

        assert reason == "No attempts left at Navigation quiz and Weather quiz."

    def test_the_badge_label_names_every_spent_quiz(self) -> None:
        learner = _Learner(
            quiz_results=[
                _QuizResult(title="Navigation quiz", attempt_status=_SPENT),
                _QuizResult(title="Weather quiz", attempt_status=_SPENT),
            ]
        )

        label = NoAttemptsLeftRule().flag_label(learner)

        assert label == "No attempts left: Navigation quiz and Weather quiz"

    def test_the_badge_label_names_a_single_quiz(self) -> None:
        learner = _Learner(
            quiz_results=[_QuizResult(title="Navigation quiz", attempt_status=_SPENT)]
        )

        label = NoAttemptsLeftRule().flag_label(learner)

        assert label == "No attempts left: Navigation quiz"

    def test_the_reason_only_restates_the_badge(self) -> None:
        assert NoAttemptsLeftRule.reason_adds_information is False

    def test_is_one_of_the_evaluated_rules(self) -> None:
        assert any(isinstance(rule, NoAttemptsLeftRule) for rule in AT_RISK_RULES)

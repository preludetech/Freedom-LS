"""Giving extra attempts: learner_progress/extra_attempts.py."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import cast
from unittest.mock import patch

import pytest

from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH, AuditLogEntry
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.form_engine.models import Form, FormProgress, FormQuestion
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_progress.attempts import (
    AttemptDecision,
    AttemptRefused,
    attempt_decision,
    start_attempt,
    start_refusal,
)
from freedom_ls.learner_progress.extra_attempts import (
    ExtraAttemptsError,
    extra_attempts_changed,
    give_extra_attempts,
)
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, ExtraAttemptEntry
from freedom_ls.learner_progress.tests.quiz_fixtures import ScoredQuiz, SitQuiz

pytestmark = pytest.mark.django_db


@dataclass
class Capped:
    """A quiz that allows two sittings, a record whose learner has used both
    and staff who may give extra attempts."""

    record: CourseProgress
    collection_item: ContentCollectionItem
    form: Form
    actor: User

    def give(self, **overrides: object) -> ExtraAttemptEntry:
        arguments: dict[str, object] = {
            "actor": self.actor,
            "count": 1,
            "reason": "Lost power mid-quiz",
            "start_now": False,
            "expected_course_progress_id": self.record.pk,
        }
        return give_extra_attempts(
            self.record, self.collection_item, **{**arguments, **overrides}
        )

    def decision(self) -> AttemptDecision:
        return attempt_decision(
            self.record, self.collection_item, self.form, timezone.now()
        )


@pytest.fixture
def capped(
    course_with_scored_quiz: Callable[..., ScoredQuiz], sit_quiz: SitQuiz
) -> Capped:
    course, form, question, _right, wrong = course_with_scored_quiz()
    Form.objects.filter(pk=form.pk).update(max_attempts=2)
    form.refresh_from_db()
    record: CourseProgress = CourseProgressFactory(course=course)
    collection_item = ContentCollectionItem.objects.get(
        collection_id=course.id, child_id=form.id
    )
    for _ in range(2):
        sit_quiz(record, form, question, wrong)
    return Capped(record, collection_item, form, cast(User, UserFactory(staff=True)))


def _question_of(form: Form) -> FormQuestion:
    question: FormQuestion = FormQuestion.objects.get(form_page__form=form)
    return question


def _written() -> tuple[int, int]:
    return ExtraAttemptEntry.objects.count(), AuditLogEntry.objects.count()


def test_a_give_raises_the_allowance_and_clears_no_attempts_left(
    capped: Capped,
) -> None:
    capped.give(count=2)

    decision = capped.decision()

    assert (decision.used, decision.max_attempts, decision.left, decision.refusal) == (
        2,
        4,
        2,
        None,
    )


def test_a_give_writes_the_row_with_the_actor_and_reason(capped: Capped) -> None:
    entry = capped.give(count=3, reason="  Faulty question  ")

    assert (
        entry.kind,
        entry.count,
        entry.reason,
        entry.actor,
        entry.actor_label,
        entry.course_progress,
        entry.collection_item,
        entry.waives_wait_after,
    ) == (
        ExtraAttemptEntry.Kind.GIVEN,
        3,
        "Faulty question",
        capped.actor,
        capped.actor.display_name,
        capped.record,
        capped.collection_item,
        None,
    )


def test_a_give_writes_one_audit_entry_with_the_allowance_before_and_after(
    capped: Capped,
) -> None:
    capped.give(count=2)

    audit = AuditLogEntry.objects.get(action="extra_attempts.given")
    learner = capped.record.learner
    assert (
        audit.actor,
        audit.target_label,
        audit.reason,
        audit.organisation,
        audit.details,
    ) == (
        capped.actor,
        f"{capped.form.title}, extra attempts",
        "Lost power mid-quiz",
        learner.organisation,
        {
            "quiz_title": capped.form.title,
            "collection_item_id": str(capped.collection_item.pk),
            "count": 2,
            "quiz_max_attempts": 2,
            "allowance_before": 2,
            "allowance_after": 4,
            "attempts_used": 2,
            "start_now": False,
            "replaced_wait_ends": None,
        },
    )
    assert f"freedom_ls_learner_management.learner:{learner.pk}" in audit.subjects


def test_after_a_give_the_learner_can_start_and_the_sitting_is_created(
    capped: Capped,
) -> None:
    assert start_refusal(capped.record, capped.collection_item, timezone.now())

    capped.give()
    sitting = start_attempt(capped.record, capped.collection_item, disturbance=None)

    assert (sitting.completed_time, sitting.form) == (None, capped.form)


def _with_a_running_wait(capped: Capped) -> None:
    Form.objects.filter(pk=capped.form.pk).update(retry_wait_minutes=[60])
    capped.form.refresh_from_db()


def test_start_now_with_no_running_wait_is_refused_and_writes_nothing(
    capped: Capped,
) -> None:
    with pytest.raises(ExtraAttemptsError, match="has already ended"):
        capped.give(start_now=True)

    assert _written() == (0, 0)


def test_start_now_ends_the_running_wait_and_records_it(capped: Capped) -> None:
    _with_a_running_wait(capped)
    wait_ends = capped.decision().wait_ends
    assert wait_ends is not None

    entry = capped.give(start_now=True)

    assert entry.waives_wait_after == 2
    assert start_refusal(capped.record, capped.collection_item, timezone.now()) is None
    audit = AuditLogEntry.objects.get(action="extra_attempts.given")
    assert audit.details["start_now"] is True
    assert audit.details["replaced_wait_ends"] == wait_ends.isoformat()


def test_a_give_without_start_now_leaves_the_wait_running(capped: Capped) -> None:
    _with_a_running_wait(capped)

    entry = capped.give()

    assert entry.waives_wait_after is None
    refusal = start_refusal(capped.record, capped.collection_item, timezone.now())
    assert refusal is not None
    assert refusal.wait_ends is not None


def test_the_allowance_is_spent_again_after_the_given_attempts_are_used(
    capped: Capped, sit_quiz: SitQuiz
) -> None:
    capped.give()
    question = _question_of(capped.form)
    sit_quiz(capped.record, capped.form, question, question.options.get(correct=False))

    with pytest.raises(AttemptRefused):
        start_attempt(capped.record, capped.collection_item, disturbance=None)


@pytest.mark.parametrize("count", [0, 6, -1])
def test_a_count_outside_one_to_five_is_refused_and_writes_nothing(
    capped: Capped, count: int
) -> None:
    with pytest.raises(ExtraAttemptsError, match="between 1 and 5"):
        capped.give(count=count)

    assert _written() == (0, 0)


@pytest.mark.parametrize("reason", ["", "   ", "x" * (REASON_LENGTH + 1)])
def test_a_blank_or_overlong_reason_is_refused_and_writes_nothing(
    capped: Capped, reason: str
) -> None:
    with pytest.raises(ExtraAttemptsError):
        capped.give(reason=reason)

    assert _written() == (0, 0)


def test_a_give_on_the_actors_own_run_is_refused(capped: Capped) -> None:
    with pytest.raises(ExtraAttemptsError, match="cannot give yourself"):
        capped.give(actor=capped.record.learner.user)

    assert _written() == (0, 0)


def test_a_give_at_a_quiz_with_no_cap_is_refused(capped: Capped) -> None:
    Form.objects.filter(pk=capped.form.pk).update(max_attempts=0)
    capped.collection_item.refresh_from_db()

    with pytest.raises(ExtraAttemptsError, match="no longer limits attempts"):
        capped.give()

    assert _written() == (0, 0)


def test_a_give_with_no_placement_is_refused(capped: Capped) -> None:
    with pytest.raises(ExtraAttemptsError, match="no longer limits attempts"):
        give_extra_attempts(
            capped.record,
            None,
            actor=capped.actor,
            count=1,
            reason="Power cut",
            start_now=False,
            expected_course_progress_id=capped.record.pk,
        )

    assert _written() == (0, 0)


def test_a_give_naming_another_run_than_the_dialog_opened_on_is_refused(
    capped: Capped,
) -> None:
    other = CourseProgressFactory(course=capped.record.course)

    with pytest.raises(ExtraAttemptsError, match="was restarted"):
        capped.give(expected_course_progress_id=other.pk)

    assert _written() == (0, 0)


def test_a_give_on_a_run_a_restart_closed_is_refused(capped: Capped) -> None:
    restart_course(
        capped.record.learner,
        capped.record.course,
        actor=capped.actor,
        reason="Fresh start",
    )

    with pytest.raises(ExtraAttemptsError, match="was restarted"):
        capped.give()

    assert (
        ExtraAttemptEntry.objects.count(),
        AuditLogEntry.objects.filter(action="extra_attempts.given").count(),
    ) == (0, 0)


def test_a_give_to_a_learner_who_has_passed_is_refused(
    capped: Capped, sit_quiz: SitQuiz
) -> None:
    question = _question_of(capped.form)
    sit_quiz(capped.record, capped.form, question, question.options.get(correct=True))

    with pytest.raises(ExtraAttemptsError, match="has passed this quiz"):
        capped.give()

    assert _written() == (0, 0)


def test_an_expired_open_sitting_is_completed_before_the_count_is_taken(
    capped: Capped,
) -> None:
    Form.objects.filter(pk=capped.form.pk).update(max_attempts=3, time_limit_minutes=5)
    capped.form.refresh_from_db()
    open_attempt = CourseFormAttemptFactory(
        course_progress=capped.record,
        collection_item=capped.collection_item,
        form=capped.form,
    )
    FormProgress.objects.filter(pk=open_attempt.form_progress_id).update(
        start_time=timezone.now() - timedelta(minutes=30)
    )

    capped.give()

    open_attempt.form_progress.refresh_from_db()
    entry = AuditLogEntry.objects.get(action="extra_attempts.given")
    assert (
        open_attempt.form_progress.completed_time is not None,
        entry.details["attempts_used"],
    ) == (True, 3)


def test_the_signal_is_sent_once_on_commit_with_the_run(
    capped: Capped, django_capture_on_commit_callbacks: Callable
) -> None:
    received: list[tuple[object, object]] = []

    def receiver(
        sender: object, course_progress: CourseProgress, **kwargs: object
    ) -> None:
        received.append((sender, course_progress))

    extra_attempts_changed.connect(receiver, weak=False)
    try:
        with django_capture_on_commit_callbacks(execute=True):
            capped.give()
            assert received == []
    finally:
        extra_attempts_changed.disconnect(receiver)

    assert received == [(CourseProgress, capped.record)]


def test_the_signal_is_not_sent_for_a_refusal(
    capped: Capped, django_capture_on_commit_callbacks: Callable
) -> None:
    with (
        patch.object(extra_attempts_changed, "send") as send,
        django_capture_on_commit_callbacks(execute=True),
        pytest.raises(ExtraAttemptsError),
    ):
        capped.give(count=0)

    send.assert_not_called()


def test_deleting_the_actor_keeps_the_entry_and_its_label(capped: Capped) -> None:
    entry = capped.give()
    label = capped.actor.display_name

    capped.actor.delete()
    entry.refresh_from_db()

    assert (entry.actor, entry.actor_label) == (None, label)

"""Giving extra attempts: learner_progress/extra_attempts.py."""

from __future__ import annotations

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta
from typing import cast
from unittest.mock import patch

import pytest

from django.db import connection
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH, AuditLogEntry
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.form_engine.models import Form, FormProgress, FormQuestion
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_progress.attempts import (
    AttemptDecision,
    AttemptRefusal,
    AttemptRefused,
    attempt_decision,
    start_attempt,
    start_refusal,
)
from freedom_ls.learner_progress.extra_attempts import (
    ExtraAttemptsCode,
    ExtraAttemptsError,
    extra_attempts_changed,
    give_extra_attempts,
    restarted_message,
    revoke_extra_attempts,
    unused_message,
)
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
    ExtraAttemptEntryFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, ExtraAttemptEntry
from freedom_ls.learner_progress.tests.helpers import course_progress_record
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

    def revoke(self, **overrides: object) -> ExtraAttemptEntry:
        arguments: dict[str, object] = {
            "actor": self.actor,
            "count": 1,
            "reason": "Given by mistake",
            "expected_course_progress_id": self.record.pk,
        }
        return revoke_extra_attempts(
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
        audit.reason,
        audit.organisation,
        audit.details,
    ) == (
        capped.actor,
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
            "wait_already_ended": False,
        },
    )
    assert capped.form.title in audit.target_label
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
    with pytest.raises(ExtraAttemptsError) as refused:
        capped.give(start_now=True)

    assert refused.value.code is ExtraAttemptsCode.NO_RUNNING_WAIT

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


def test_a_give_after_a_revoked_start_now_records_the_wait_as_already_ended(
    capped: Capped,
) -> None:
    _with_a_running_wait(capped)
    capped.give(start_now=True)
    capped.revoke(count=1)

    capped.give()

    first, last = AuditLogEntry.objects.filter(action="extra_attempts.given").order_by(
        "created_at"
    )
    assert first.details["wait_already_ended"] is False
    assert last.details["wait_already_ended"] is True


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
    with pytest.raises(ExtraAttemptsError) as refused:
        capped.give(count=count)

    assert refused.value.code is ExtraAttemptsCode.COUNT_OUT_OF_RANGE

    assert _written() == (0, 0)


@pytest.mark.parametrize("reason", ["", "   ", "x" * (REASON_LENGTH + 1)])
def test_a_blank_or_overlong_reason_is_refused_and_writes_nothing(
    capped: Capped, reason: str
) -> None:
    with pytest.raises(ExtraAttemptsError):
        capped.give(reason=reason)

    assert _written() == (0, 0)


def test_a_give_on_the_actors_own_run_is_refused(capped: Capped) -> None:
    with pytest.raises(ExtraAttemptsError) as refused:
        capped.give(actor=capped.record.learner.user)

    assert refused.value.code is ExtraAttemptsCode.OWN_RUN

    assert _written() == (0, 0)


def test_a_give_at_a_quiz_with_no_cap_is_refused(capped: Capped) -> None:
    Form.objects.filter(pk=capped.form.pk).update(max_attempts=0)
    capped.collection_item.refresh_from_db()

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.give()

    assert refused.value.code is ExtraAttemptsCode.NO_ATTEMPT_LIMIT

    assert _written() == (0, 0)


def test_a_give_with_no_placement_is_refused(capped: Capped) -> None:
    with pytest.raises(ExtraAttemptsError) as refused:
        give_extra_attempts(
            capped.record,
            None,
            actor=capped.actor,
            count=1,
            reason="Power cut",
            start_now=False,
            expected_course_progress_id=capped.record.pk,
        )

    assert refused.value.code is ExtraAttemptsCode.NO_ATTEMPT_LIMIT

    assert _written() == (0, 0)


def test_a_give_naming_another_run_than_the_dialog_opened_on_is_refused(
    capped: Capped,
) -> None:
    other = CourseProgressFactory(course=capped.record.course)

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.give(expected_course_progress_id=other.pk)

    assert refused.value.code is ExtraAttemptsCode.RUN_RESTARTED

    assert _written() == (0, 0)


def test_a_give_on_a_run_a_restart_closed_is_refused(capped: Capped) -> None:
    restart_course(
        capped.record.learner,
        capped.record.course,
        actor=capped.actor,
        reason="Fresh start",
    )

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.give()

    assert refused.value.code is ExtraAttemptsCode.RUN_RESTARTED

    assert (
        ExtraAttemptEntry.objects.count(),
        AuditLogEntry.objects.filter(action="extra_attempts.given").count(),
    ) == (0, 0)


def test_a_give_to_a_learner_who_has_passed_is_refused(
    capped: Capped, sit_quiz: SitQuiz
) -> None:
    question = _question_of(capped.form)
    sit_quiz(capped.record, capped.form, question, question.options.get(correct=True))

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.give()

    assert refused.value.code is ExtraAttemptsCode.LEARNER_PASSED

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


def test_a_revoke_writes_the_row_and_one_audit_entry(capped: Capped) -> None:
    capped.give(count=3)

    entry = capped.revoke(count=2, reason="  Given by mistake  ")

    audit = AuditLogEntry.objects.get(action="extra_attempts.revoked")
    assert (
        entry.kind,
        entry.count,
        entry.reason,
        entry.actor,
        entry.waives_wait_after,
    ) == (
        ExtraAttemptEntry.Kind.REVOKED,
        2,
        "Given by mistake",
        capped.actor,
        None,
    )
    assert audit.reason == "Given by mistake"
    assert capped.form.title in audit.target_label
    assert (
        audit.details["count"],
        audit.details["allowance_before"],
        audit.details["allowance_after"],
        audit.details["attempts_used"],
    ) == (2, 5, 3, 2)
    assert (
        ExtraAttemptEntry.objects.filter(kind=ExtraAttemptEntry.Kind.REVOKED).count()
    ) == 1


def test_a_revoke_back_to_zero_restores_no_attempts_left(capped: Capped) -> None:
    capped.give(count=2)

    capped.revoke(count=2)

    assert capped.decision().refusal is AttemptRefusal.NO_ATTEMPTS_LEFT


def test_a_revoke_of_more_than_the_unused_number_is_refused(capped: Capped) -> None:
    capped.give(count=2)
    written = _written()

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.revoke(count=3)

    assert refused.value.code is ExtraAttemptsCode.MORE_THAN_UNUSED
    assert str(refused.value) == unused_message(
        capped.record.learner.user.display_name, 2
    )

    assert _written() == written


def test_a_refused_revoke_says_attempt_in_the_singular_for_one_unused(
    capped: Capped,
) -> None:
    """The refusal read "only 1 unused extra attempts left" with a count of one."""
    capped.give(count=1)

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.revoke(count=2)

    assert refused.value.code is ExtraAttemptsCode.MORE_THAN_UNUSED
    words = str(refused.value).rstrip(".").split()
    assert {"1", "attempt"} <= set(words)
    assert "attempts" not in words


def test_a_revoke_after_the_learner_started_a_sitting_counts_it_as_taken(
    capped: Capped,
) -> None:
    capped.give(count=1)
    start_attempt(capped.record, capped.collection_item, disturbance=None)
    written = _written()

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.revoke()

    assert refused.value.code is ExtraAttemptsCode.MORE_THAN_UNUSED
    assert str(refused.value) == unused_message(
        capped.record.learner.user.display_name, 0
    )

    assert _written() == written


@pytest.mark.parametrize("count", [0, -1])
def test_a_revoke_of_no_attempts_is_refused_and_writes_nothing(
    capped: Capped, count: int
) -> None:
    capped.give(count=2)
    written = _written()

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.revoke(count=count)

    assert refused.value.code is ExtraAttemptsCode.MORE_THAN_UNUSED
    assert str(refused.value) == unused_message(
        capped.record.learner.user.display_name, 2
    )

    assert _written() == written


def test_a_revoke_is_allowed_after_the_learner_has_passed(
    capped: Capped, sit_quiz: SitQuiz
) -> None:
    capped.give(count=2)
    question = _question_of(capped.form)
    sit_quiz(capped.record, capped.form, question, question.options.get(correct=True))

    capped.revoke()

    assert capped.decision().max_attempts == 3


@pytest.mark.parametrize("reason", ["", "   ", "x" * (REASON_LENGTH + 1)])
def test_a_revoke_with_a_blank_or_overlong_reason_is_refused(
    capped: Capped, reason: str
) -> None:
    capped.give(count=2)
    written = _written()

    with pytest.raises(ExtraAttemptsError):
        capped.revoke(reason=reason)

    assert _written() == written


def test_a_revoke_on_the_actors_own_run_is_refused(capped: Capped) -> None:
    capped.give(count=2)
    written = _written()

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.revoke(actor=capped.record.learner.user)

    assert refused.value.code is ExtraAttemptsCode.OWN_RUN

    assert _written() == written


def test_a_revoke_naming_another_run_than_the_dialog_opened_on_is_refused(
    capped: Capped,
) -> None:
    capped.give(count=2)
    other = CourseProgressFactory(course=capped.record.course)
    written = _written()

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.revoke(expected_course_progress_id=other.pk)

    assert refused.value.code is ExtraAttemptsCode.RUN_RESTARTED

    assert _written() == written


def test_a_revoke_on_a_run_a_restart_closed_is_refused(capped: Capped) -> None:
    capped.give(count=2)
    restart_course(
        capped.record.learner,
        capped.record.course,
        actor=capped.actor,
        reason="Fresh start",
    )
    written = _written()

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.revoke()

    assert refused.value.code is ExtraAttemptsCode.RUN_RESTARTED
    assert str(refused.value) == restarted_message(
        capped.record.learner.user.display_name, "revoke"
    )

    assert _written() == written


def test_a_revoke_at_a_quiz_with_no_cap_is_refused(capped: Capped) -> None:
    capped.give(count=2)
    Form.objects.filter(pk=capped.form.pk).update(max_attempts=0)
    capped.collection_item.refresh_from_db()
    written = _written()

    with pytest.raises(ExtraAttemptsError) as refused:
        capped.revoke()

    assert refused.value.code is ExtraAttemptsCode.NO_ATTEMPT_LIMIT

    assert _written() == written


def test_a_revoke_with_no_placement_is_refused(capped: Capped) -> None:
    with pytest.raises(ExtraAttemptsError) as refused:
        revoke_extra_attempts(
            capped.record,
            None,
            actor=capped.actor,
            count=1,
            reason="Power cut",
            expected_course_progress_id=capped.record.pk,
        )

    assert refused.value.code is ExtraAttemptsCode.NO_ATTEMPT_LIMIT

    assert _written() == (0, 0)


def test_a_revoke_completes_an_expired_open_sitting_before_counting(
    capped: Capped,
) -> None:
    Form.objects.filter(pk=capped.form.pk).update(max_attempts=2, time_limit_minutes=5)
    capped.form.refresh_from_db()
    capped.give(count=2)
    start_attempt(capped.record, capped.collection_item, disturbance=None)
    FormProgress.objects.filter(course_attempt__course_progress=capped.record).filter(
        completed_time__isnull=True
    ).update(start_time=timezone.now() - timedelta(minutes=30))

    # The expired sitting is now used, so one of the two is spent.
    with pytest.raises(ExtraAttemptsError) as refused:
        capped.revoke(count=2)

    assert refused.value.code is ExtraAttemptsCode.MORE_THAN_UNUSED
    assert str(refused.value) == unused_message(
        capped.record.learner.user.display_name, 1
    )


def test_the_signal_is_sent_once_on_commit_for_a_revoke(
    capped: Capped, django_capture_on_commit_callbacks: Callable
) -> None:
    capped.give(count=2)
    received: list[CourseProgress] = []

    def receiver(
        sender: object, course_progress: CourseProgress, **kwargs: object
    ) -> None:
        received.append(course_progress)

    extra_attempts_changed.connect(receiver, weak=False)
    try:
        with django_capture_on_commit_callbacks(execute=True):
            capped.revoke()
            assert received == []
    finally:
        extra_attempts_changed.disconnect(receiver)

    assert received == [capped.record]


def test_the_signal_is_not_sent_for_a_refused_revoke(
    capped: Capped, django_capture_on_commit_callbacks: Callable
) -> None:
    with (
        patch.object(extra_attempts_changed, "send") as send,
        django_capture_on_commit_callbacks(execute=True),
        pytest.raises(ExtraAttemptsError),
    ):
        capped.revoke()

    send.assert_not_called()


# transaction=True: the start and the revoke run in two threads, each on its own
# connection, so the lock on the course progress row is what orders them.
@pytest.mark.django_db(transaction=True)
def test_a_start_and_a_revoke_racing_for_the_last_unused_attempt_serialise(
    mock_site_context: object,
    course_with_scored_quiz: Callable[..., ScoredQuiz],
    sit_quiz: SitQuiz,
) -> None:
    course, form, question, _right, wrong = course_with_scored_quiz()
    Form.objects.filter(pk=form.pk).update(max_attempts=1)
    form.refresh_from_db()
    record = course_progress_record(course, UserFactory())
    collection_item = ContentCollectionItem.objects.get(
        collection_id=course.id, child_id=form.id
    )
    sit_quiz(record, form, question, wrong)
    ExtraAttemptEntryFactory(
        course_progress=record,
        collection_item=collection_item,
        kind=ExtraAttemptEntry.Kind.GIVEN,
        count=1,
    )
    actor = UserFactory(staff=True)
    sittings_before = FormProgress.objects.count()
    barrier = threading.Barrier(2)

    def _start() -> str:
        try:
            barrier.wait()
            start_attempt(
                CourseProgress._base_manager.get(pk=record.pk),
                ContentCollectionItem._base_manager.get(pk=collection_item.pk),
                disturbance=None,
            )
            return "started"
        except AttemptRefused:
            return "start refused"
        finally:
            connection.close()

    def _revoke() -> str:
        try:
            barrier.wait()
            revoke_extra_attempts(
                CourseProgress._base_manager.get(pk=record.pk),
                ContentCollectionItem._base_manager.get(pk=collection_item.pk),
                actor=actor,
                count=1,
                reason="Given by mistake",
                expected_course_progress_id=record.pk,
            )
            return "revoked"
        except ExtraAttemptsError:
            return "revoke refused"
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = sorted(
            future.result() for future in [pool.submit(_start), pool.submit(_revoke)]
        )

    revokes = ExtraAttemptEntry.objects.filter(kind=ExtraAttemptEntry.Kind.REVOKED)
    assert outcomes in (
        ["revoked", "start refused"],
        ["revoke refused", "started"],
    )
    assert (FormProgress.objects.count() - sittings_before) + revokes.count() == 1

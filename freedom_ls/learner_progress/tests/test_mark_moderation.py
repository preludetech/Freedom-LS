"""Contracts of the mark moderation service: what it records, and every case
it refuses without writing anything."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from unittest.mock import patch
from uuid import uuid4

import pytest

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH, AuditLogEntry
from freedom_ls.comms.models import Notification
from freedom_ls.form_engine.factories import (
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    MARK_MODERATION_REASON_LENGTH,
    FormProgress,
    FormQuestion,
    FormStrategy,
    MarkModeration,
)
from freedom_ls.form_engine.queries import quiz_verdict
from freedom_ls.form_engine.signals import form_attempt_moderated
from freedom_ls.learner_progress.mark_moderation import (
    MarkModerationError,
    moderate_mark,
)
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.learner_progress.tests.quiz_fixtures import ScoredQuiz, SitQuiz

REASON = "The marker overlooked a correct answer."


@dataclass
class ModeratedQuiz:
    """A quiz of three questions the learner got right, wrong and wrong."""

    sitting: FormProgress
    right: FormQuestion
    wrong: FormQuestion
    other_wrong: FormQuestion
    learner: User
    moderator: User


def test_the_reason_limit_is_the_audit_log_limit() -> None:
    assert MARK_MODERATION_REASON_LENGTH == REASON_LENGTH


@pytest.fixture
def quiz(
    course_with_scored_quiz: Callable[..., ScoredQuiz], sit_quiz: SitQuiz
) -> ModeratedQuiz:
    course, form, right, right_option, _wrong_option = course_with_scored_quiz(
        pass_percentage=60
    )
    page = right.form_page
    wrong, other_wrong = (
        FormQuestionFactory(form_page=page, type="multiple_choice", order=order)
        for order in (1, 2)
    )
    for question in (wrong, other_wrong):
        QuestionOptionFactory(question=question, correct=True, order=0)
        QuestionOptionFactory(question=question, correct=False, order=1)
    learner = UserFactory()
    record = course_progress_record(course, learner)
    sitting = sit_quiz(record, form, right, right_option)
    sitting.refresh_from_db()
    return ModeratedQuiz(sitting, right, wrong, other_wrong, learner, UserFactory())


def _moderate(quiz: ModeratedQuiz, question: FormQuestion, **overrides: object):
    arguments: dict[str, object] = {
        "sitting": quiz.sitting,
        "question": question,
        "awarded": True,
        "moderator": quiz.moderator,
        "reason": REASON,
        "expected_current_id": None,
    }
    return moderate_mark(**{**arguments, **overrides})


def _nothing_written(quiz: ModeratedQuiz) -> None:
    quiz.sitting.refresh_from_db()
    assert MarkModeration.objects.count() == 0
    assert quiz.sitting.moderated_scores is None
    assert not AuditLogEntry.unscoped.filter(action="mark.moderated").exists()


@pytest.mark.django_db
class TestModerateMarkRefusals:
    def test_an_open_sitting_is_refused(self, quiz: ModeratedQuiz) -> None:
        quiz.sitting.completed_time = None
        quiz.sitting.save(update_fields=["completed_time"])

        with pytest.raises(MarkModerationError):
            _moderate(quiz, quiz.wrong)

        _nothing_written(quiz)

    def test_a_form_that_is_not_a_quiz_is_refused(self, quiz: ModeratedQuiz) -> None:
        form = quiz.sitting.form
        form.strategy = FormStrategy.UNSCORED
        form.save()

        with pytest.raises(MarkModerationError):
            _moderate(quiz, quiz.wrong)

        _nothing_written(quiz)

    def test_a_question_outside_the_sitting_is_refused(
        self, quiz: ModeratedQuiz
    ) -> None:
        stranger = FormQuestionFactory(type="multiple_choice")
        QuestionOptionFactory(question=stranger, correct=True)

        with pytest.raises(MarkModerationError):
            _moderate(quiz, stranger)

        _nothing_written(quiz)

    def test_a_question_the_system_does_not_mark_is_refused(
        self, quiz: ModeratedQuiz
    ) -> None:
        unmarked = FormQuestionFactory(
            form_page=quiz.right.form_page, type="multiple_choice", order=9
        )
        QuestionOptionFactory(question=unmarked, correct=None)

        with pytest.raises(MarkModerationError):
            _moderate(quiz, unmarked)

        _nothing_written(quiz)

    @pytest.mark.parametrize("superuser", [False, True], ids=["staff", "superuser"])
    def test_the_learners_own_sitting_is_refused(
        self, quiz: ModeratedQuiz, superuser: bool
    ) -> None:
        quiz.learner.is_superuser = superuser
        quiz.learner.save()

        with pytest.raises(MarkModerationError):
            _moderate(quiz, quiz.wrong, moderator=quiz.learner)

        _nothing_written(quiz)

    @pytest.mark.parametrize(
        "reason",
        ["", "   ", "x" * (REASON_LENGTH + 1)],
        ids=["blank", "whitespace", "too-long"],
    )
    def test_a_reason_that_is_blank_or_too_long_is_refused(
        self, quiz: ModeratedQuiz, reason: str
    ) -> None:
        with pytest.raises(MarkModerationError):
            _moderate(quiz, quiz.wrong, reason=reason)

        _nothing_written(quiz)

    def test_a_change_that_leaves_the_mark_as_it_is_refused(
        self, quiz: ModeratedQuiz
    ) -> None:
        with pytest.raises(MarkModerationError):
            _moderate(quiz, quiz.wrong, awarded=False)

        _nothing_written(quiz)

    def test_a_stale_expected_current_is_refused(self, quiz: ModeratedQuiz) -> None:
        _moderate(quiz, quiz.wrong)
        quiz.sitting.refresh_from_db()
        scores_after_first = quiz.sitting.moderated_scores

        with pytest.raises(MarkModerationError):
            _moderate(quiz, quiz.wrong, awarded=False, expected_current_id=None)

        quiz.sitting.refresh_from_db()
        assert MarkModeration.objects.count() == 1
        assert quiz.sitting.moderated_scores == scores_after_first
        assert AuditLogEntry.unscoped.filter(action="mark.moderated").count() == 1

    def test_an_expected_current_that_names_no_row_is_refused(
        self, quiz: ModeratedQuiz
    ) -> None:
        with pytest.raises(MarkModerationError):
            _moderate(quiz, quiz.wrong, expected_current_id=uuid4())

        _nothing_written(quiz)


@pytest.mark.django_db
class TestModerateMarkRecords:
    def test_a_mark_moderation_writes_one_row_and_one_audit_entry(
        self, quiz: ModeratedQuiz
    ) -> None:
        row = _moderate(quiz, quiz.wrong)

        entry = AuditLogEntry.unscoped.get(action="mark.moderated")
        assert MarkModeration.objects.get() == row
        assert (row.awarded, row.system_mark, row.reason) == (True, False, REASON)
        assert row.moderator_label == quiz.moderator.display_name
        assert entry.reason == REASON
        assert entry.actor == quiz.moderator
        assert entry.details == {
            "question_id": str(quiz.wrong.id),
            "question_number": 2,
            "question_label": quiz.wrong.question,
            "form_title": quiz.sitting.form.title,
            "attempt_number": 1,
            "system_mark": False,
            "old_mark": False,
            "new_mark": True,
            "old_score": 1,
            "new_score": 2,
            "max_score": 3,
        }

    def test_the_system_scores_are_left_untouched(self, quiz: ModeratedQuiz) -> None:
        before = quiz.sitting.scores

        _moderate(quiz, quiz.wrong)

        quiz.sitting.refresh_from_db()
        assert quiz.sitting.scores == before

    def test_a_long_question_label_is_cut_with_an_ellipsis(
        self, quiz: ModeratedQuiz
    ) -> None:
        quiz.wrong.question = "**Why** " + "word " * 40
        quiz.wrong.save()

        _moderate(quiz, quiz.wrong)

        label = AuditLogEntry.unscoped.get(action="mark.moderated").details[
            "question_label"
        ]
        assert len(label) <= 80
        assert label.endswith("…")
        assert "*" not in label

    def test_award_moves_the_moderated_score_up_and_the_verdict_with_it(
        self, quiz: ModeratedQuiz
    ) -> None:
        assert quiz_verdict(quiz.sitting.form, quiz.sitting) is False

        _moderate(quiz, quiz.wrong)

        quiz.sitting.refresh_from_db()
        assert quiz.sitting.moderated_scores == {"score": 2, "max_score": 3}
        assert quiz_verdict(quiz.sitting.form, quiz.sitting) is True

    def test_removing_a_correct_mark_moves_the_moderated_score_down(
        self, quiz: ModeratedQuiz
    ) -> None:
        _moderate(quiz, quiz.right, awarded=False)

        quiz.sitting.refresh_from_db()
        assert quiz.sitting.moderated_scores == {"score": 0, "max_score": 3}

    def test_replacing_a_mark_moderation_keeps_the_earlier_row(
        self, quiz: ModeratedQuiz
    ) -> None:
        first = _moderate(quiz, quiz.wrong)

        second = _moderate(
            quiz, quiz.wrong, awarded=False, expected_current_id=first.pk
        )

        quiz.sitting.refresh_from_db()
        assert MarkModeration.objects.count() == 2
        assert second.system_mark is False
        assert quiz.sitting.moderated_scores == {"score": 1, "max_score": 3}

    def test_reversing_every_mark_moderation_keeps_a_pair_equal_to_the_scores(
        self, quiz: ModeratedQuiz
    ) -> None:
        first = _moderate(quiz, quiz.wrong)
        _moderate(quiz, quiz.wrong, awarded=False, expected_current_id=first.pk)

        quiz.sitting.refresh_from_db()
        assert quiz.sitting.moderated_scores == quiz.sitting.scores
        assert quiz.sitting.is_moderated is True

    def test_two_questions_add_up(self, quiz: ModeratedQuiz) -> None:
        _moderate(quiz, quiz.wrong)
        _moderate(quiz, quiz.other_wrong)
        _moderate(quiz, quiz.right, awarded=False)

        quiz.sitting.refresh_from_db()
        assert quiz.sitting.moderated_scores == {"score": 2, "max_score": 3}

    def test_a_sitting_with_no_served_paper_can_be_moderated(
        self, quiz: ModeratedQuiz
    ) -> None:
        FormProgress.objects.filter(pk=quiz.sitting.pk).update(served_paper=None)
        quiz.sitting.refresh_from_db()

        _moderate(quiz, quiz.wrong)

        quiz.sitting.refresh_from_db()
        assert quiz.sitting.moderated_scores == {"score": 2, "max_score": 3}


@pytest.mark.django_db
class TestFormAttemptModeratedSignal:
    def test_it_fires_once_on_commit_with_the_sitting_and_the_row(
        self, quiz: ModeratedQuiz, django_capture_on_commit_callbacks: Callable
    ) -> None:
        received: list[dict[str, object]] = []

        def receiver(sender: object, **kwargs: object) -> None:
            received.append({"sender": sender, **kwargs})

        form_attempt_moderated.connect(receiver, weak=False)
        try:
            with django_capture_on_commit_callbacks(execute=True) as callbacks:
                row = _moderate(quiz, quiz.right, awarded=False)
                assert received == []
        finally:
            form_attempt_moderated.disconnect(receiver)

        assert len(callbacks) == 1
        assert len(received) == 1
        assert received[0]["sender"] is FormProgress
        assert received[0]["attempt"] == quiz.sitting
        assert received[0]["mark_moderation"] == row

    def test_it_does_not_fire_on_a_refusal(
        self, quiz: ModeratedQuiz, django_capture_on_commit_callbacks: Callable
    ) -> None:
        with (
            patch.object(form_attempt_moderated, "send") as send,
            django_capture_on_commit_callbacks(execute=True),
            pytest.raises(MarkModerationError),
        ):
            _moderate(quiz, quiz.wrong, reason=" ")

        send.assert_not_called()

    def test_it_does_not_fire_when_the_surrounding_transaction_rolls_back(
        self, quiz: ModeratedQuiz, django_capture_on_commit_callbacks: Callable
    ) -> None:
        # Captured but never executed, as when the transaction rolls back.
        with (
            patch.object(form_attempt_moderated, "send") as send,
            django_capture_on_commit_callbacks(execute=False),
        ):
            _moderate(quiz, quiz.wrong)

        send.assert_not_called()


def _notifications(quiz: ModeratedQuiz) -> list[Notification]:
    return list(
        Notification.objects.filter(user=quiz.learner, category="mark.moderated")
    )


@pytest.mark.django_db
class TestMarkModerationNotification:
    def test_a_fail_to_pass_flip_notifies_the_learner_once(
        self, quiz: ModeratedQuiz, django_capture_on_commit_callbacks: Callable
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            _moderate(quiz, quiz.wrong)

        (notification,) = _notifications(quiz)
        assert notification.target == quiz.sitting
        assert notification.site_id == quiz.sitting.site_id
        assert notification.data["summary"] == (
            f"Your result for {quiz.sitting.form.title} has changed. "
            "Attempt 1 is now passed, with a score of 2/3."
        )

    def test_a_pass_to_fail_flip_notifies_the_learner_once(
        self, quiz: ModeratedQuiz, django_capture_on_commit_callbacks: Callable
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            first = _moderate(quiz, quiz.wrong)
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            _moderate(quiz, quiz.wrong, awarded=False, expected_current_id=first.pk)

        (notification,) = _notifications(quiz)
        assert notification.data["summary"].endswith(
            "Attempt 1 is now not passed, with a score of 1/3."
        )

    def test_a_mark_moderation_that_leaves_the_verdict_notifies_no_one(
        self, quiz: ModeratedQuiz, django_capture_on_commit_callbacks: Callable
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            _moderate(quiz, quiz.right, awarded=False)

        assert _notifications(quiz) == []

    def test_a_quiz_with_no_pass_mark_notifies_no_one(
        self, quiz: ModeratedQuiz, django_capture_on_commit_callbacks: Callable
    ) -> None:
        form = quiz.sitting.form
        form.quiz_pass_percentage = None
        form.save()

        with django_capture_on_commit_callbacks(execute=True):
            _moderate(quiz, quiz.wrong)

        assert _notifications(quiz) == []

    def test_a_rolled_back_flip_notifies_no_one(
        self, quiz: ModeratedQuiz, django_capture_on_commit_callbacks: Callable
    ) -> None:
        with django_capture_on_commit_callbacks(execute=False):
            _moderate(quiz, quiz.wrong)

        assert _notifications(quiz) == []

    def test_a_second_flip_while_the_first_is_unread_updates_that_row(
        self, quiz: ModeratedQuiz, django_capture_on_commit_callbacks: Callable
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            first = _moderate(quiz, quiz.wrong)
        with django_capture_on_commit_callbacks(execute=True):
            _moderate(quiz, quiz.wrong, awarded=False, expected_current_id=first.pk)

        (notification,) = _notifications(quiz)
        assert "is now not passed" in notification.data["summary"]

    def test_an_earlier_sitting_gets_no_attempt_sentence(
        self,
        quiz: ModeratedQuiz,
        sit_quiz: SitQuiz,
        django_capture_on_commit_callbacks: Callable,
    ) -> None:
        record = quiz.sitting.course_attempt.course_progress
        sit_quiz(record, quiz.sitting.form, quiz.right, quiz.right.options.first())

        with django_capture_on_commit_callbacks(execute=True):
            _moderate(quiz, quiz.wrong)

        (notification,) = _notifications(quiz)
        assert notification.data["summary"] == (
            f"Your result for {quiz.sitting.form.title} has changed."
        )

"""Recording a mark moderation: one change to one question's mark in one
completed quiz sitting."""

from __future__ import annotations

import html
import re
from uuid import UUID

from django.db import transaction
from django.db.models import prefetch_related_objects
from django.utils.html import strip_tags

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.form_engine.conditions import (
    SERVED_TREE_LOOKUPS,
    answers_by_question,
    sitting_path,
)
from freedom_ls.form_engine.models import (
    FormProgress,
    FormQuestion,
    FormStrategy,
    MarkModeration,
)
from freedom_ls.form_engine.scoring import (
    effective_mark,
    moderated_scores_for,
    question_system_verdict,
)
from freedom_ls.form_engine.signals import form_attempt_moderated
from freedom_ls.learner_progress.attempt_numbers import attempt_number_of
from freedom_ls.learner_progress.models import CourseFormAttempt
from freedom_ls.markdown_rendering.markdown_utils import render_markdown

QUESTION_LABEL_LENGTH = 80


class MarkModerationError(ValueError):
    """A mark moderation refused, with a message staff can act on."""


def question_label(question: FormQuestion) -> str:
    """The question's text without markup, cut to `QUESTION_LABEL_LENGTH`."""
    text = html.unescape(strip_tags(render_markdown(question.question, None)))
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= QUESTION_LABEL_LENGTH:
        return text
    return text[: QUESTION_LABEL_LENGTH - 1].rstrip() + "…"


def moderate_mark(
    *,
    sitting: FormProgress,
    question: FormQuestion,
    awarded: bool,
    moderator: User,
    reason: str,
    expected_current_id: UUID | None,
) -> MarkModeration:
    """Record `awarded` as the mark of `question` in `sitting`.

    `expected_current_id` is the id of the mark moderation the moderator saw as
    current (None when there was none); a different current row means another
    moderator changed the question since. Raises `MarkModerationError` when
    the change is refused, leaving nothing written.
    """
    with transaction.atomic():
        sitting = (
            FormProgress.objects.select_for_update(of=("self",))
            .select_related("form")
            .get(pk=sitting.pk)
        )
        reason = reason.strip()
        if sitting.completed_time is None:
            raise MarkModerationError(
                "Only a completed attempt can have a mark moderated."
            )
        if sitting.form.strategy != FormStrategy.QUIZ:
            raise MarkModerationError("Only a quiz attempt can have a mark moderated.")
        if not sitting.scores:
            raise MarkModerationError("This attempt has no score to moderate.")
        if sitting.user_id == moderator.pk:
            raise MarkModerationError("You cannot moderate a mark on your own attempt.")
        if not reason:
            raise MarkModerationError("Give a reason for the change.")
        if len(reason) > REASON_LENGTH:
            raise MarkModerationError(
                f"The reason must be at most {REASON_LENGTH} characters."
            )

        prefetch_related_objects([sitting.form], *SERVED_TREE_LOOKUPS)
        answers = answers_by_question(sitting)
        path = sitting_path(sitting, answers)
        questions = sitting._quiz_questions(path)
        if question.id not in {q.id for q in questions}:
            raise MarkModerationError("That question is not part of this attempt.")
        verdict = question_system_verdict(question, answers, path)
        if verdict == "not_marked":
            raise MarkModerationError("That question has no marked answer.")
        system_correct = verdict == "correct"

        moderations = sitting.current_mark_moderations()
        current = moderations.get(question.id)
        if expected_current_id != (current.pk if current else None):
            raise MarkModerationError(
                "This mark was changed since you opened it. Reload and try again."
            )
        old_mark = effective_mark(system_correct, current)
        if old_mark == awarded:
            raise MarkModerationError(
                "The mark is already "
                f"{'awarded' if awarded else 'removed'}; nothing to change."
            )

        # The effective pair before, so the audit entry records the change.
        old_scores = sitting.effective_scores()
        course_attempt = CourseFormAttempt.objects.select_related(
            "course_progress__learner__organisation"
        ).get(form_progress=sitting)
        learner = course_attempt.course_progress.learner

        row = MarkModeration.objects.create(
            form_progress=sitting,
            question=question,
            awarded=awarded,
            system_mark=system_correct,
            moderator=moderator,
            moderator_label=moderator.display_name,
            reason=reason,
        )
        sitting.moderated_scores = moderated_scores_for(
            sitting.scores, {**moderations, question.id: row}.values()
        )
        sitting.save(update_fields=["moderated_scores"])

        positions = (
            path.question_positions()
            if sitting.served_paper is not None
            else {q.id: n for n, q in enumerate(questions, start=1)}
        )
        attempt_number = attempt_number_of(sitting)
        record_entry(
            action="mark.moderated",
            actor=moderator,
            target=sitting,
            target_label=f"{sitting.form.title}, attempt {attempt_number}",
            organisation=learner.organisation,
            subjects=[learner],
            reason=reason,
            details={
                "question_id": str(question.id),
                "question_number": positions[question.id],
                "question_label": question_label(question),
                "form_title": sitting.form.title,
                "attempt_number": attempt_number,
                "system_mark": system_correct,
                "old_mark": old_mark,
                "new_mark": awarded,
                "old_score": (old_scores or {}).get("score"),
                "new_score": sitting.moderated_scores["score"],
                "max_score": sitting.moderated_scores["max_score"],
            },
        )
        # After commit: a receiver must read the committed marks, and a mark
        # moderation that rolls back must announce nothing.
        transaction.on_commit(
            lambda: form_attempt_moderated.send(
                sender=FormProgress, attempt=sitting, mark_moderation=row
            )
        )
        return row

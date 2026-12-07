from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Literal
from uuid import UUID

if TYPE_CHECKING:
    from .conditions import SittingPath
    from .models import FormQuestion, MarkModeration, QuestionAnswer, QuestionOption

QuestionVerdict = Literal["correct", "incorrect", "not_marked"]


def is_quiz_answer_correct(
    selected_option_ids: set[UUID], options: Iterable[QuestionOption]
) -> bool:
    """Exact-match scoring: every correct option selected, no incorrect one.

    `QuestionOption.correct` is nullable. `True` is required, `False` is forbidden,
    `None` is neither - an option nobody marked up is not evidence either way.
    A question with no correct option cannot be answered correctly; that keeps
    free-text questions (which have no options at all) scoring zero, as they do today.
    """
    required = {o.id for o in options if o.correct is True}
    forbidden = {o.id for o in options if o.correct is False}
    if not required:
        return False
    return required <= selected_option_ids and not (selected_option_ids & forbidden)


def evaluate_quiz_answers(
    answer_rows: Iterable[tuple[UUID, UUID, set[UUID]]],
    options_by_pair: Mapping[tuple[UUID, UUID], list[QuestionOption]],
) -> dict[tuple[UUID, UUID], bool]:
    """Correctness for many (attempt, question) pairs. `options_by_pair` holds the
    options each pair was offered. Issues no queries."""
    return {
        (form_progress_id, question_id): is_quiz_answer_correct(
            selected_option_ids,
            options_by_pair.get((form_progress_id, question_id), []),
        )
        for form_progress_id, question_id, selected_option_ids in answer_rows
    }


def question_system_verdict(
    question: FormQuestion,
    answers: Mapping[UUID, QuestionAnswer],
    path: SittingPath,
) -> QuestionVerdict:
    """How the sitting's answer to `question` is marked by the system today.

    Judged against the options the recomputed score uses, so the verdict agrees
    with what `stored_score_outdated` compares against: an option added since
    the sitting counts, and a retired option it was never served does not.
    A question with no correct option is "not_marked". Reads only the
    prefetched answers and options.
    """
    # Local import: models imports this module.
    from .models import marking_options

    options = marking_options(question, path)
    answer = answers.get(question.id)
    selected_ids = (
        {option.id for option in answer.selected_options.all()} if answer else set()
    )
    if not any(option.correct is True for option in options):
        return "not_marked"
    if is_quiz_answer_correct(selected_ids, options):
        return "correct"
    return "incorrect"


def effective_mark(system_correct: bool, current: MarkModeration | None) -> bool:
    """The mark a question carries: the current mark moderation's, else the system's."""
    return current.awarded if current is not None else system_correct


def moderated_scores_for(
    scores: Mapping[str, int], moderations: Iterable[MarkModeration]
) -> dict[str, int]:
    """The effective pair: `scores` adjusted by each question's current mark
    moderation. A question moderated back to its system mark adds nothing."""
    return {
        "score": scores["score"]
        + sum(int(m.awarded) - int(m.system_mark) for m in moderations),
        "max_score": scores["max_score"],
    }

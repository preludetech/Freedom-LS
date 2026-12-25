from __future__ import annotations

import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast

import pytest
import time_machine
from pytest_django.fixtures import DjangoAssertNumQueries

from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import connection, transaction
from django.db.models import ProtectedError, RestrictedError
from django.http import QueryDict
from django.test import override_settings
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_base.models import BaseContent
from freedom_ls.form_engine.conditions import answers_by_question, current_path
from freedom_ls.form_engine.enums import Disturbance, DisturbanceKind
from freedom_ls.form_engine.factories import (
    FormContentFactory,
    FormDeclarationFactory,
    FormFactory,
    FormPageFactory,
    FormProgressFactory,
    FormQuestionFactory,
    MarkModerationFactory,
    QuestionAnswerFactory,
    QuestionAnswerFileFactory,
    QuestionOptionFactory,
    served_paper_of,
)
from freedom_ls.form_engine.models import (
    DECLARATION_APPEND_ONLY,
    DISTURBANCE_MISMATCH,
    MARK_MODERATION_APPEND_ONLY,
    NOT_SCORED_AS_QUIZ,
    QUIZ_HAS_NO_QUESTIONS,
    QUIZ_NOT_SCORED_YET,
    TIME_UP_LEAD,
    VERSION_BACKED_READ_ONLY,
    CompletionReason,
    Form,
    FormContent,
    FormDeclaration,
    FormPage,
    FormProgress,
    FormQuestion,
    FormQuestionVersion,
    FormStrategy,
    MarkModeration,
    QuestionAnswer,
    QuestionAnswerFile,
    QuestionOption,
    answered_options,
    answered_questions,
    is_quiz,
    latest_versions,
    marking_options,
    question_answer_file_upload_to,
    quiz_percentage_of,
    save_question_version,
)
from freedom_ls.form_engine.queries import attempt_completes_form, quiz_verdict
from freedom_ls.form_engine.signals import form_attempt_completed
from freedom_ls.form_engine.tests.helpers import (
    VersionedQuiz,
    revise_question,
    revise_to_version_two,
    versioned_quiz,
)
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire
from freedom_ls.tests.site_context import site_context

# QuestionAnswer.question is PROTECTed against FormQuestion deletion.


@pytest.mark.django_db
def test_deleting_a_form_question_with_an_answer_is_blocked(mock_site_context):
    answer = QuestionAnswerFactory()

    with pytest.raises(ProtectedError), transaction.atomic():
        answer.question.delete()


# A stored answer file is PII. Its key is namespaced by the applicant so an
# erasure request has a prefix to sweep, and nothing may abandon an object in the
# bucket: removing an answer, deleting the applicant, or replacing the file all
# have to take the old object with them.


@pytest.fixture
def answer_file(mock_site_context) -> QuestionAnswerFile:
    answer_file: QuestionAnswerFile = QuestionAnswerFileFactory()
    return answer_file


@pytest.mark.django_db
def test_the_stored_key_is_namespaced_by_the_applicant(mock_site_context, answer_file):
    user_id = answer_file.answer.form_progress.user_id

    assert answer_file.file.name.startswith(f"user_uploads/{user_id}/form_answers/")


@pytest.mark.django_db
def test_the_key_takes_its_extension_from_the_name_fls_chose(
    mock_site_context, answer_file
):
    """The applicant's own filename never reaches a storage key."""
    key = question_answer_file_upload_to(answer_file, "file.pdf")

    assert key.endswith(f"{answer_file.pk}.pdf")


@pytest.mark.django_db
def test_removing_the_answer_deletes_the_stored_object(
    mock_site_context, answer_file, django_capture_on_commit_callbacks
):
    storage, name = answer_file.file.storage, answer_file.file.name
    answer = answer_file.answer

    with django_capture_on_commit_callbacks(execute=True):
        answer.delete()

    assert storage.exists(name) is False


@pytest.mark.django_db
def test_removing_the_answer_deletes_the_answer_row(mock_site_context, answer_file):
    answer = answer_file.answer

    answer.delete()

    assert QuestionAnswerFile.objects.filter(pk=answer_file.pk).exists() is False


@pytest.mark.django_db
def test_deleting_the_applicant_deletes_the_stored_object(
    mock_site_context, answer_file, django_capture_on_commit_callbacks
):
    storage, name = answer_file.file.storage, answer_file.file.name

    with django_capture_on_commit_callbacks(execute=True):
        answer_file.answer.form_progress.user.delete()

    assert storage.exists(name) is False


@pytest.mark.django_db
def test_replacing_a_jpg_with_a_pdf_leaves_one_object_behind(
    mock_site_context, answer_file
):
    storage, original = answer_file.file.storage, answer_file.file.name

    answer_file.file.save("file.pdf", ContentFile(b"%PDF-1.4\n"), save=True)

    assert storage.exists(original) is False


@pytest.mark.django_db
def test_replacing_a_jpg_with_another_jpg_leaves_one_object_behind(
    mock_site_context, answer_file
):
    """user_uploads never overwrites, so the replacement lands at a suffixed
    sibling key rather than on top of the old object. The sweep is what stops
    the old one being abandoned in the bucket.
    """
    storage, original = answer_file.file.storage, answer_file.file.name

    answer_file.file.save("file.jpg", ContentFile(b"replacement"), save=True)

    assert storage.exists(original) is False


@pytest.mark.django_db
def test_a_file_belongs_to_exactly_one_answer(mock_site_context):
    page = FormPageFactory(order=0)
    form_progress = FormProgressFactory(form=page.form, user=UserFactory())
    answer = QuestionAnswerFactory(form_progress=form_progress)
    QuestionAnswerFileFactory(answer=answer)

    assert answer.answer_file is not None


# Tests for which page a FormProgress attempt resumes on.


def _page_with_question(form: Form, order: int) -> tuple[FormPage, FormQuestion]:
    """One page carrying a single short-text question."""
    page: FormPage = FormPageFactory(form=form, title=f"Page {order + 1}", order=order)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, question=f"Question {order + 1}", type="short_text", order=0
    )
    return page, question


def _current_page_number(form_progress: FormProgress) -> int:
    answered_ids = set(form_progress.answers.values_list("question_id", flat=True))
    return form_progress.get_current_page_number(
        current_path(form_progress), answered_ids
    )


@pytest.mark.django_db
def test_get_current_page_number_no_answers(mock_site_context):
    """An attempt with nothing answered resumes on the first page."""
    form = FormFactory()
    _page_with_question(form, order=0)
    _page_with_question(form, order=1)

    form_progress: FormProgress = FormProgressFactory(user=UserFactory(), form=form)

    assert _current_page_number(form_progress) == 1


@pytest.mark.django_db
def test_get_current_page_number_partially_answered(mock_site_context):
    """An attempt resumes on the first page still holding an unanswered question."""
    form = FormFactory()
    _page, question_1 = _page_with_question(form, order=0)
    _page_with_question(form, order=1)
    _page_with_question(form, order=2)

    form_progress: FormProgress = FormProgressFactory(user=UserFactory(), form=form)
    QuestionAnswerFactory(
        form_progress=form_progress, question=question_1, text_answer="Answer 1"
    )

    assert _current_page_number(form_progress) == 2


@pytest.mark.django_db
def test_get_current_page_number_all_answered(mock_site_context):
    """With every question answered, the attempt resumes on the last page."""
    form = FormFactory()
    _page_1, question_1 = _page_with_question(form, order=0)
    _page_2, question_2 = _page_with_question(form, order=1)

    form_progress: FormProgress = FormProgressFactory(user=UserFactory(), form=form)
    QuestionAnswerFactory(
        form_progress=form_progress, question=question_1, text_answer="Answer 1"
    )
    QuestionAnswerFactory(
        form_progress=form_progress, question=question_2, text_answer="Answer 2"
    )

    assert _current_page_number(form_progress) == 2


@pytest.mark.django_db
def test_get_current_page_number_page_with_text_only(mock_site_context):
    """A page carrying only content has nothing to answer, so it is not resumed on."""
    form = FormFactory()
    text_only_page = FormPageFactory(form=form, title="Page 1", order=0)
    FormContentFactory(form_page=text_only_page, content="Intro text", order=0)
    _page_with_question(form, order=1)

    form_progress: FormProgress = FormProgressFactory(user=UserFactory(), form=form)

    assert _current_page_number(form_progress) == 2


@pytest.mark.django_db
def test_get_current_page_number_skips_an_off_path_pages_unanswered_question(
    mock_site_context,
):
    """A page the answers have closed is not somewhere the attempt can be stuck."""
    form = FormFactory()
    page_one = FormPageFactory(form=form, order=0)
    choice = FormQuestionFactory(form_page=page_one, type="multiple_choice", order=0)
    yes = QuestionOptionFactory(question=choice, value="yes", order=0)
    no = QuestionOptionFactory(question=choice, value="no", order=1)
    page_two = FormPageFactory(form=form, order=1, condition_option=yes)
    FormQuestionFactory(form_page=page_two, type="short_text", order=0)
    page_three = FormPageFactory(form=form, order=2)
    FormQuestionFactory(form_page=page_three, type="short_text", order=0)
    form_progress: FormProgress = FormProgressFactory(user=UserFactory(), form=form)
    answer = QuestionAnswerFactory(
        form_progress=form_progress, question=choice, text_answer=""
    )
    answer.selected_options.set([no])

    assert _current_page_number(form_progress) == 3


@pytest.mark.django_db
def test_record_page_reached_remembers_the_furthest_page(mock_site_context):
    form: Form = FormFactory()
    pages = [FormPageFactory(form=form, order=order) for order in range(3)]
    form_progress: FormProgress = FormProgressFactory(form=form)
    form_progress.record_page_reached(3, current_path(form_progress))

    form_progress.record_page_reached(1, current_path(form_progress))

    form_progress.refresh_from_db()
    assert form_progress.furthest_page == pages[2]


@pytest.fixture
def served_out_of_order(mock_site_context: object) -> FormProgress:
    """A quiz sitting served its three pages as 3, 1, 2."""
    form: Form = FormFactory(strategy=FormStrategy.QUIZ)
    pages: list[FormPage] = [
        FormPageFactory(form=form, order=order) for order in range(3)
    ]
    progress: FormProgress = FormProgressFactory(form=form)
    progress.served_paper = served_paper_of(
        [(pages[2], []), (pages[0], []), (pages[1], [])]
    )
    progress.save()
    return progress


@pytest.mark.django_db
def test_record_page_reached_moves_forward_by_served_position(served_out_of_order):
    served_out_of_order.record_page_reached(3, current_path(served_out_of_order))

    served_out_of_order.record_page_reached(1, current_path(served_out_of_order))

    served_out_of_order.refresh_from_db()
    assert served_out_of_order.furthest_page.order == 0


@pytest.mark.django_db
def test_record_page_reached_does_not_step_back_in_served_order(served_out_of_order):
    served_out_of_order.record_page_reached(2, current_path(served_out_of_order))

    served_out_of_order.record_page_reached(1, current_path(served_out_of_order))

    served_out_of_order.refresh_from_db()
    assert served_out_of_order.furthest_page.order == 1


@pytest.mark.django_db
def test_complete_writes_the_served_paper_of_an_open_quiz_sitting(mock_site_context):
    form: Form = FormFactory(strategy=FormStrategy.QUIZ)
    FormPageFactory(form=form, order=0)
    progress: FormProgress = FormProgressFactory(form=form)

    progress.complete()

    progress.refresh_from_db()
    assert progress.served_paper is not None


@pytest.mark.django_db
def test_complete_writes_no_served_paper_for_a_non_quiz_form(mock_site_context):
    form: Form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    FormPageFactory(form=form, order=0)
    progress: FormProgress = FormProgressFactory(form=form)

    progress.complete()

    progress.refresh_from_db()
    assert progress.served_paper is None


@dataclass
class TwoQuestionQuiz:
    form: Form
    first: FormQuestion
    second: FormQuestion
    first_right: QuestionOption
    second_right: QuestionOption
    progress: FormProgress


@pytest.fixture
def two_question_quiz(mock_site_context: object) -> TwoQuestionQuiz:
    """A quiz of two single-option questions; the learner answered the first rightly."""
    form: Form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=100)
    page = FormPageFactory(form=form, order=0)
    first: FormQuestion = FormQuestionFactory(
        form_page=page, type="multiple_choice", order=0
    )
    second: FormQuestion = FormQuestionFactory(
        form_page=page, type="multiple_choice", order=1
    )
    first_right = QuestionOptionFactory(question=first, correct=True, order=0)
    second_right = QuestionOptionFactory(question=second, correct=True, order=0)
    progress: FormProgress = FormProgressFactory(form=form)
    QuestionAnswerFactory(form_progress=progress, question=first).selected_options.add(
        first_right
    )
    return TwoQuestionQuiz(form, first, second, first_right, second_right, progress)


def _serve_only_the_first_question(quiz: TwoQuestionQuiz) -> None:
    page = quiz.first.form_page
    quiz.progress.served_paper = served_paper_of(
        [(page, [quiz.first])], {quiz.first: [quiz.first_right]}
    )
    quiz.progress.save()


@pytest.mark.django_db
def test_a_paper_that_omits_a_question_scores_only_the_served_question(
    two_question_quiz,
):
    _serve_only_the_first_question(two_question_quiz)

    two_question_quiz.progress.complete()

    two_question_quiz.progress.refresh_from_db()
    assert two_question_quiz.progress.scores == {"score": 1, "max_score": 1}


@pytest.mark.django_db
def test_a_paper_that_omits_a_question_makes_the_percentage_and_pass_follow_the_served_one(
    two_question_quiz,
):
    _serve_only_the_first_question(two_question_quiz)
    two_question_quiz.progress.complete()

    two_question_quiz.progress.refresh_from_db()

    assert two_question_quiz.progress.quiz_percentage() == 100
    assert two_question_quiz.progress.passed() is True


@pytest.mark.django_db
def test_a_paper_that_omits_a_question_leaves_it_out_of_the_incorrect_answers(
    two_question_quiz,
):
    _serve_only_the_first_question(two_question_quiz)
    two_question_quiz.progress.complete()

    incorrect = two_question_quiz.progress.get_incorrect_quiz_answers()

    assert incorrect == []


@pytest.mark.django_db
def test_a_served_question_deleted_after_the_paper_was_written_shrinks_max_score(
    two_question_quiz,
):
    two_question_quiz.progress.complete()
    two_question_quiz.progress.refresh_from_db()
    two_question_quiz.second_right.delete()
    two_question_quiz.second.delete()

    scores = two_question_quiz.progress.compute_quiz_scores()

    assert scores == {"score": 1, "max_score": 1}


@pytest.mark.django_db
def test_a_sitting_with_no_paper_scores_over_the_whole_form(two_question_quiz):
    scores = two_question_quiz.progress.compute_quiz_scores()

    assert scores == {"score": 1, "max_score": 2}


@pytest.mark.django_db
def test_complete_scores_the_served_questions_and_still_writes_asked(
    two_question_quiz,
):
    _serve_only_the_first_question(two_question_quiz)

    two_question_quiz.progress.complete()

    two_question_quiz.progress.refresh_from_db()
    assert two_question_quiz.progress.asked is not None
    assert two_question_quiz.progress.asked["questions"] == [
        str(two_question_quiz.first.id)
    ]


# Tests for FormProgress.complete() idempotency.


@pytest.mark.django_db
def test_complete_sets_completed_time(mock_site_context):
    """Completing an attempt stamps it with the time it finished."""
    progress = FormProgressFactory(user=UserFactory(), form=FormFactory())

    progress.complete()

    assert progress.completed_time is not None


@pytest.mark.django_db
def test_complete_twice_does_not_change_completed_time(mock_site_context):
    """Completing an already-completed attempt leaves its finishing time alone."""
    progress = FormProgressFactory(user=UserFactory(), form=FormFactory())
    progress.complete()
    first_completed_time = progress.completed_time

    progress.complete()
    assert progress.completed_time == first_completed_time


@pytest.mark.django_db
def test_complete_twice_does_not_re_score(mock_site_context):
    """Completing an already-completed attempt does not re-score it.

    The stored scores are replaced with a value scoring could never produce, so
    a second run would be visible.
    """
    progress = FormProgressFactory(user=UserFactory(), form=FormFactory())
    progress.complete()
    FormProgress.objects.filter(pk=progress.pk).update(
        scores={"score": 999, "max_score": 999}
    )
    progress.refresh_from_db()

    progress.complete()

    assert progress.scores == {"score": 999, "max_score": 999}


@dataclass
class GatedSitting:
    progress: FormProgress
    gate: FormQuestion
    on_path: FormQuestion
    off_path: FormQuestion


@pytest.fixture
def gated_sitting(mock_site_context) -> GatedSitting:
    """Page 1 asks a yes/no question answered "no"; page 2 is open only on "yes",
    and both pages hold an answered question."""
    form: Form = FormFactory()
    page_one = FormPageFactory(form=form, order=0)
    gate = FormQuestionFactory(form_page=page_one, type="multiple_choice", order=0)
    yes = QuestionOptionFactory(question=gate, value="yes", order=0)
    no = QuestionOptionFactory(question=gate, value="no", order=1)
    on_path = FormQuestionFactory(form_page=page_one, type="short_text", order=1)
    page_two = FormPageFactory(form=form, order=1, condition_option=yes)
    off_path = FormQuestionFactory(form_page=page_two, type="short_text", order=0)
    progress = FormProgressFactory(form=form, user=UserFactory())
    QuestionAnswerFactory(form_progress=progress, question=gate).selected_options.set(
        [no]
    )
    QuestionAnswerFactory(form_progress=progress, question=on_path)
    QuestionAnswerFactory(form_progress=progress, question=off_path)
    return GatedSitting(progress, gate, on_path, off_path)


@pytest.mark.django_db
def test_complete_deletes_the_answers_to_off_path_questions(gated_sitting):
    gated_sitting.progress.complete()

    assert not gated_sitting.progress.answers.filter(
        question=gated_sitting.off_path
    ).exists()


@pytest.mark.django_db
def test_complete_keeps_the_answers_to_on_path_questions(gated_sitting):
    gated_sitting.progress.complete()

    assert set(
        gated_sitting.progress.answers.values_list("question_id", flat=True)
    ) == {
        gated_sitting.gate.id,
        gated_sitting.on_path.id,
    }


@pytest.mark.django_db
def test_complete_keeps_the_answer_to_a_question_moved_to_another_form(
    gated_sitting,
):
    moved = gated_sitting.off_path
    moved.form_page = FormPageFactory(form=FormFactory())
    moved.save()

    gated_sitting.progress.complete()

    assert gated_sitting.progress.answers.filter(question=moved).exists()


@pytest.mark.django_db
def test_complete_records_the_path_the_sitting_was_asked(gated_sitting):
    expected = current_path(gated_sitting.progress).as_asked()

    gated_sitting.progress.complete()

    gated_sitting.progress.refresh_from_db()
    assert gated_sitting.progress.asked == expected


@pytest.mark.django_db
def test_complete_twice_leaves_the_recorded_path_alone(gated_sitting):
    gated_sitting.progress.complete()
    gated_sitting.progress.refresh_from_db()
    recorded = gated_sitting.progress.asked

    gated_sitting.progress.complete()

    gated_sitting.progress.refresh_from_db()
    assert gated_sitting.progress.asked == recorded


@pytest.mark.django_db
def test_form_attempt_completed_is_sent_after_the_row_is_written(gated_sitting):
    seen: list[dict[str, list[str]]] = []

    def _read_stored_row(
        sender: type[FormProgress], attempt: FormProgress, **kwargs: object
    ) -> None:
        seen.append(FormProgress.objects.get(pk=attempt.pk).asked)

    form_attempt_completed.connect(_read_stored_row)
    try:
        gated_sitting.progress.complete()
    finally:
        form_attempt_completed.disconnect(_read_stored_row)

    assert seen == [current_path(gated_sitting.progress).as_asked()]


# Free-text questions inside a ``strategy: QUIZ`` form.
#
# Authored content is not supposed to put a ``short_text``/``long_text`` question
# in a scored quiz — no demo course does. When it happens anyway, such a question
# has no options at all, so it can be neither matched against a correct set nor
# echoed back through ``selected_options``: it must not produce a review card.


def _quiz_with_free_text(
    question_type: str,
) -> tuple[Form, FormQuestion, QuestionOption, FormQuestion]:
    """A quiz with one answered-correctly choice question and one free-text question."""
    form: Form = FormFactory(strategy=FormStrategy.QUIZ)
    page = FormPageFactory(form=form, order=0)
    choice_question: FormQuestion = FormQuestionFactory(
        form_page=page, type="multiple_choice", order=0
    )
    correct_option: QuestionOption = QuestionOptionFactory(
        question=choice_question, correct=True
    )
    QuestionOptionFactory(question=choice_question, correct=False)
    free_text_question: FormQuestion = FormQuestionFactory(
        form_page=page, type=question_type, question="Explain your reasoning", order=1
    )
    return form, choice_question, correct_option, free_text_question


@pytest.mark.parametrize("question_type", ["short_text", "long_text"])
@pytest.mark.django_db
def test_free_text_question_produces_no_incorrect_answer_card(
    mock_site_context, question_type
):
    user = UserFactory()
    form, choice_question, correct_option, free_text_question = _quiz_with_free_text(
        question_type
    )
    form_progress = FormProgressFactory(user=user, form=form)
    choice_answer = QuestionAnswerFactory(
        form_progress=form_progress, question=choice_question
    )
    choice_answer.selected_options.add(correct_option)
    QuestionAnswerFactory(
        form_progress=form_progress,
        question=free_text_question,
        text_answer="Because the current has nowhere else to go.",
    )

    incorrect = form_progress.get_incorrect_quiz_answers()

    assert incorrect == []


@pytest.mark.django_db
def test_free_text_question_still_counts_toward_the_quiz_max_score(mock_site_context):
    """The score ceiling is deliberately left alone: an unscoreable question
    still raises max_score, so such a quiz cannot reach 100%."""
    user = UserFactory()
    form, choice_question, correct_option, _free_text = _quiz_with_free_text(
        "short_text"
    )
    form_progress = FormProgressFactory(user=user, form=form)
    answer = QuestionAnswerFactory(
        form_progress=form_progress, question=choice_question
    )
    answer.selected_options.add(correct_option)

    form_progress.score_quiz()

    form_progress.refresh_from_db()
    assert form_progress.scores == {"score": 1, "max_score": 2}


@pytest.mark.django_db
def test_complete_stamps_a_sitting_that_has_no_user(mock_site_context):
    progress = FormProgressFactory(user=None)

    progress.complete()

    assert progress.completed_time is not None


@pytest.mark.django_db
def test_a_file_on_a_user_less_sitting_is_stored_under_the_anonymous_prefix(
    mock_site_context,
):
    form_progress = FormProgressFactory(user=None)
    answer_file: QuestionAnswerFile = QuestionAnswerFileFactory(
        answer__form_progress=form_progress
    )

    assert str(answer_file.file.name).startswith(
        f"user_uploads/anonymous/{form_progress.pk}/form_answers/"
    )


@pytest.mark.django_db
def test_a_user_less_sitting_is_labelled_anonymous(mock_site_context):
    sitting = FormProgressFactory(user=None)

    assert str(sitting).startswith("Anonymous - ")


@pytest.mark.django_db
def test_deleting_an_option_that_gates_a_page_is_blocked(mock_site_context):
    option = QuestionOptionFactory()
    FormPageFactory(condition_option=option)

    with pytest.raises(RestrictedError), transaction.atomic():
        option.delete()


@pytest.mark.django_db
def test_deleting_a_form_removes_the_pages_gated_by_its_own_options(
    mock_site_context,
):
    option = QuestionOptionFactory()
    form = option.question.form_page.form
    gated = FormPageFactory(form=form, condition_option=option)

    form.delete()

    assert not FormPage.objects.filter(pk=gated.pk).exists()
    assert not QuestionOption.objects.filter(pk=option.pk).exists()


def _three_question_quiz(
    middle_type: str = "multiple_choice",
) -> tuple[FormProgress, list[FormQuestion]]:
    """An unanswered quiz sitting of three questions on one page, with no served paper."""
    form: Form = FormFactory(strategy=FormStrategy.QUIZ)
    page = FormPageFactory(form=form, order=0)
    questions: list[FormQuestion] = [
        FormQuestionFactory(form_page=page, type=question_type, order=order)
        for order, question_type in enumerate(
            ["multiple_choice", middle_type, "multiple_choice"]
        )
    ]
    for question in questions:
        if question.type == "multiple_choice":
            QuestionOptionFactory(question=question, correct=True, order=0)
    progress: FormProgress = FormProgressFactory(form=form)
    return progress, questions


def _serve_in_order(progress: FormProgress, served: list[FormQuestion]) -> None:
    progress.served_paper = served_paper_of(
        [(served[0].form_page, [*served])],
        {q: list(q.options.all()) for q in served if q.type == "multiple_choice"},
    )
    progress.save()


@pytest.mark.django_db
def test_incorrect_answers_carry_the_number_the_learner_was_shown(
    mock_site_context: object,
) -> None:
    progress, (first, second, third) = _three_question_quiz()
    _serve_in_order(progress, [third, first, second])

    incorrect = progress.get_incorrect_quiz_answers()

    assert [(item["question"], item["number"]) for item in incorrect] == [
        (third, 1),
        (first, 2),
        (second, 3),
    ]


@pytest.mark.django_db
def test_incorrect_answers_drop_a_question_a_mark_moderation_awarded(
    mock_site_context: object,
) -> None:
    progress, (first, second, third) = _three_question_quiz()
    MarkModerationFactory(form_progress=progress, question=second, awarded=True)

    incorrect = progress.get_incorrect_quiz_answers()

    assert [item["question"] for item in incorrect] == [first, third]


@pytest.mark.django_db
def test_incorrect_answers_add_a_question_a_mark_moderation_removed(
    mock_site_context: object,
) -> None:
    progress, (first, _second, _third) = _three_question_quiz()
    right = first.options.get(correct=True)
    QuestionAnswerFactory(form_progress=progress, question=first).selected_options.add(
        right
    )
    MarkModerationFactory(
        form_progress=progress,
        question=first,
        awarded=False,
        system_mark=True,
    )

    incorrect = progress.get_incorrect_quiz_answers()

    assert first in [item["question"] for item in incorrect]


@pytest.mark.django_db
def test_incorrect_answers_follow_only_the_latest_mark_moderation_of_a_question(
    mock_site_context: object,
) -> None:
    progress, (_first, second, _third) = _three_question_quiz()
    MarkModerationFactory(
        form_progress=progress, question=second, awarded=False, system_mark=False
    )
    MarkModerationFactory(form_progress=progress, question=second, awarded=True)

    incorrect = progress.get_incorrect_quiz_answers()

    assert second not in [item["question"] for item in incorrect]


@pytest.mark.django_db
def test_incorrect_answers_without_a_served_paper_carry_the_authored_number(
    mock_site_context: object,
) -> None:
    progress, (first, second, third) = _three_question_quiz()

    incorrect = progress.get_incorrect_quiz_answers()

    assert [(item["question"], item["number"]) for item in incorrect] == [
        (first, 1),
        (second, 2),
        (third, 3),
    ]


@pytest.mark.django_db
def test_incorrect_answers_without_a_served_paper_number_among_retired_questions_too(
    mock_site_context: object,
) -> None:
    progress, (first, second, third) = _three_question_quiz()
    retire(first)

    incorrect = progress.get_incorrect_quiz_answers()

    assert [(item["question"], item["number"]) for item in incorrect] == [
        (first, 1),
        (second, 2),
        (third, 3),
    ]


@pytest.mark.django_db
def test_incorrect_answers_numbers_skip_a_free_text_question(
    mock_site_context: object,
) -> None:
    progress, (first, free_text, third) = _three_question_quiz("short_text")
    _serve_in_order(progress, [third, free_text, first])

    incorrect = progress.get_incorrect_quiz_answers()

    assert [(item["question"], item["number"]) for item in incorrect] == [
        (third, 1),
        (first, 3),
    ]


@pytest.mark.django_db
def test_incorrect_answers_list_options_in_the_order_the_learner_was_shown(
    mock_site_context: object,
) -> None:
    form: Form = FormFactory(strategy=FormStrategy.QUIZ)
    page: FormPage = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="checkboxes", order=0
    )
    options: list[QuestionOption] = [
        QuestionOptionFactory(question=question, order=order, correct=correct)
        for order, correct in enumerate([True, False, True, False])
    ]
    a, b, c, d = options
    progress: FormProgress = FormProgressFactory(form=form)
    progress.served_paper = served_paper_of(
        [(page, [question])], {question: [d, c, b, a]}
    )
    progress.save()
    answer = QuestionAnswerFactory(form_progress=progress, question=question)
    answer.selected_options.set([b, d])

    (item,) = progress.get_incorrect_quiz_answers()

    assert item["learner_selected"] == [d, b]
    assert item["correct_options"] == [c, a]


@pytest.mark.django_db
def test_incorrect_answers_without_a_served_paper_list_options_in_authored_order(
    mock_site_context: object,
) -> None:
    form: Form = FormFactory(strategy=FormStrategy.QUIZ)
    page: FormPage = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="checkboxes", order=0
    )
    options: list[QuestionOption] = [
        QuestionOptionFactory(question=question, order=order, correct=correct)
        for order, correct in enumerate([True, False, True, False])
    ]
    a, b, c, d = options
    progress: FormProgress = FormProgressFactory(form=form)
    answer = QuestionAnswerFactory(form_progress=progress, question=question)
    answer.selected_options.set([d, b])

    (item,) = progress.get_incorrect_quiz_answers()

    assert item["learner_selected"] == [b, d]
    assert item["correct_options"] == [a, c]


@pytest.mark.django_db
def test_a_page_draw_of_zero_fails_validation(mock_site_context: object) -> None:
    page = FormPageFactory.build(draw=0)

    with pytest.raises(ValidationError) as excinfo:
        page.full_clean(exclude=["form", "site", "condition_option"])

    assert "draw" in excinfo.value.message_dict


def _even_drawing_page(draw: int | None = 1) -> FormPage:
    """A page of two groups, each a content block and two questions."""
    page: FormPage = FormPageFactory(
        form=FormFactory(strategy=FormStrategy.QUIZ), draw=draw
    )
    order = 0
    for group in ("a", "b"):
        FormContentFactory(form_page=page, order=order, group=group)
        FormQuestionFactory(form_page=page, order=order + 1, group=group)
        FormQuestionFactory(form_page=page, order=order + 2, group=group)
        order += 3
    return page


@pytest.mark.django_db
def test_adding_a_loose_question_to_a_drawing_page_fails_validation(
    mock_site_context: object,
) -> None:
    page = _even_drawing_page()
    loose = FormQuestionFactory.build(form_page=page, order=6)

    with pytest.raises(ValidationError) as excinfo:
        loose.clean()

    assert excinfo.value.code == "uneven_drawing_units"


@pytest.mark.django_db
def test_moving_a_question_out_of_its_group_on_a_drawing_page_fails_validation(
    mock_site_context: object,
) -> None:
    page = _even_drawing_page()
    question = page.questions.get(order=2)
    question.order = 10

    with pytest.raises(ValidationError) as excinfo:
        question.clean()

    assert excinfo.value.code == "uneven_drawing_units"


@pytest.mark.django_db
def test_a_content_block_with_no_question_on_a_drawing_page_fails_validation(
    mock_site_context: object,
) -> None:
    page = _even_drawing_page()
    stray = FormContentFactory.build(form_page=page, order=6)

    with pytest.raises(ValidationError) as excinfo:
        stray.clean()

    assert excinfo.value.code == "content_block_without_question"


@pytest.mark.django_db
def test_an_edit_that_keeps_a_drawing_page_even_passes_validation(
    mock_site_context: object,
) -> None:
    page = _even_drawing_page()
    question = page.questions.get(order=2)
    question.question = "Reworded"

    question.clean()


@pytest.mark.django_db
def test_uneven_units_are_allowed_on_a_page_with_no_draw(
    mock_site_context: object,
) -> None:
    page = _even_drawing_page(draw=None)
    loose = FormQuestionFactory.build(form_page=page, order=6)

    loose.clean()


def _quiz_with_questions(question_count: int, answered_rightly: int) -> FormProgress:
    """A served quiz sitting whose first `answered_rightly` questions are answered rightly."""
    form: Form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
    page: FormPage = FormPageFactory(form=form, order=0)
    progress: FormProgress = FormProgressFactory(form=form)
    questions: list[FormQuestion] = []
    for order in range(question_count):
        question: FormQuestion = FormQuestionFactory(
            form_page=page, type="multiple_choice", order=order
        )
        right: QuestionOption = QuestionOptionFactory(
            question=question, correct=True, order=0
        )
        QuestionOptionFactory(question=question, correct=False, order=1)
        questions.append(question)
        if order < answered_rightly:
            QuestionAnswerFactory(
                form_progress=progress, question=question
            ).selected_options.add(right)
    content: list[FormContent | FormQuestion] = [*questions]
    progress.served_paper = served_paper_of(
        [(page, content)],
        {question: list(question.options.order_by("order")) for question in questions},
    )
    progress.save()
    reloaded: FormProgress = FormProgress.objects.get(pk=progress.pk)
    return reloaded


@pytest.mark.django_db
def test_compute_quiz_scores_counts_the_rightly_answered_questions(
    mock_site_context: Site,
) -> None:
    progress = _quiz_with_questions(question_count=3, answered_rightly=2)

    scores = progress.compute_quiz_scores()

    assert scores == {"score": 2, "max_score": 3}


@pytest.mark.django_db
def test_compute_quiz_scores_applies_the_current_mark_moderations_on_request(
    mock_site_context: Site,
) -> None:
    progress = _quiz_with_questions(question_count=3, answered_rightly=2)
    answered_rightly = {
        answer.question_id
        for answer in progress.answers.all()
        if answer.selected_options.filter(correct=True).exists()
    }
    (wrong,) = progress.form.pages.get().questions.exclude(pk__in=answered_rightly)
    MarkModerationFactory(
        form_progress=progress, question=wrong, awarded=True, system_mark=False
    )

    default = progress.compute_quiz_scores()
    moderated = progress.compute_quiz_scores(apply_moderation=True)

    assert (default, moderated) == (
        {"score": 2, "max_score": 3},
        {"score": 3, "max_score": 3},
    )


@pytest.mark.django_db
def test_compute_quiz_scores_reads_the_answers_it_is_given(
    mock_site_context: Site,
) -> None:
    progress = _quiz_with_questions(question_count=3, answered_rightly=2)
    answers = answers_by_question(progress)

    scores = progress.compute_quiz_scores(answers=answers)

    assert scores == {"score": 2, "max_score": 3}


@pytest.mark.django_db
def test_compute_quiz_scores_with_answers_stays_within_a_query_bound_as_questions_grow(
    mock_site_context: Site, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    progress = _quiz_with_questions(question_count=12, answered_rightly=12)
    answers = answers_by_question(progress)

    with django_assert_max_num_queries(6):
        scores = progress.compute_quiz_scores(answers=answers)

    assert scores == {"score": 12, "max_score": 12}


@pytest.mark.django_db
def test_the_size_of_a_stored_file_is_its_byte_count(
    answer_file: QuestionAnswerFile,
) -> None:
    assert answer_file.size_or_none == len(b"stored bytes")


@pytest.mark.django_db
def test_the_size_of_a_file_missing_from_storage_is_none(
    answer_file: QuestionAnswerFile,
) -> None:
    answer_file.file.storage.delete(answer_file.file.name)

    assert answer_file.size_or_none is None


@pytest.mark.django_db
def test_rendered_explanation_renders_markdown(mock_site_context) -> None:
    question = FormQuestionFactory(explanation="It is **bold** because.")

    assert "<strong>bold</strong>" in question.rendered_explanation()


@pytest.mark.django_db
def test_effective_declaration_text_is_the_authors_text_when_set(
    mock_site_context: object,
) -> None:
    form = FormFactory(declaration_text="Author wording.")

    assert form.effective_declaration_text() == "Author wording."


@pytest.mark.django_db
def test_effective_declaration_text_is_the_site_default_when_the_author_left_it_empty(
    mock_site_context: object,
) -> None:
    form = FormFactory(declaration_text="")

    with override_settings(FORM_DECLARATION_DEFAULT_TEXT="Project wording."):
        assert form.effective_declaration_text() == "Project wording."


@pytest.mark.django_db
def test_saving_a_stored_declaration_again_raises(mock_site_context: object) -> None:
    declaration = FormDeclarationFactory()
    declaration.typed_name = "Changed Name"

    with pytest.raises(ValueError, match=re.escape(DECLARATION_APPEND_ONLY)):
        declaration.save()


@pytest.mark.django_db
def test_queryset_update_of_declarations_raises(mock_site_context: object) -> None:
    FormDeclarationFactory()

    with pytest.raises(ValueError, match=re.escape(DECLARATION_APPEND_ONLY)):
        FormDeclaration.objects.update(typed_name="Changed Name")


@pytest.mark.django_db
def test_bulk_update_of_declarations_raises(mock_site_context: object) -> None:
    declaration = FormDeclarationFactory()
    declaration.typed_name = "Changed Name"

    with pytest.raises(ValueError, match=re.escape(DECLARATION_APPEND_ONLY)):
        FormDeclaration.objects.bulk_update([declaration], ["typed_name"])


@pytest.mark.django_db
def test_declarations_of_another_site_are_not_listed(mock_site_context: object) -> None:
    FormDeclarationFactory()
    with site_context(SiteFactory(domain="other.example.com", name="Other")):
        FormDeclarationFactory()

    assert FormDeclaration.objects.count() == 1


@pytest.mark.django_db
def test_deleting_the_form_progress_deletes_its_declaration(
    mock_site_context: object,
) -> None:
    declaration = FormDeclarationFactory()

    declaration.form_progress.delete()

    assert FormDeclaration.objects.count() == 0


@pytest.mark.django_db
def test_deleting_the_user_deletes_the_declaration(mock_site_context: object) -> None:
    declaration = FormDeclarationFactory()

    declaration.form_progress.user.delete()

    assert FormDeclaration.objects.count() == 0


@pytest.mark.django_db
@pytest.mark.parametrize(
    "factory", [FormFactory, FormPageFactory, FormContentFactory, FormQuestionFactory]
)
def test_not_retired_returns_the_live_form_rows_and_leaves_out_a_retired_one(
    mock_site_context: object, factory: Callable[[], BaseContent]
) -> None:
    live = factory()
    retired = retire(factory())
    model = type(live)

    assert list(model.objects.not_retired()) == [live]
    assert set(model.objects.all()) == {live, retired}


@pytest.mark.django_db
def test_not_retired_leaves_out_a_retired_question_option(
    mock_site_context: object,
) -> None:
    question = FormQuestionFactory()
    live = QuestionOptionFactory(question=question)
    to_retire: QuestionOption = QuestionOptionFactory(question=question)
    retired = retire(to_retire)

    assert list(QuestionOption.objects.not_retired()) == [live]
    assert set(question.options.all()) == {live, retired}


@pytest.mark.django_db
def test_is_retired_on_a_question_option_follows_retired_at(
    mock_site_context: object,
) -> None:
    option: QuestionOption = QuestionOptionFactory()

    assert (option.is_retired, retire(option).is_retired) == (False, True)


@dataclass
class RetiredCorrectOption:
    form: Form
    page: FormPage
    question: FormQuestion
    kept_correct: QuestionOption
    retired_correct: QuestionOption
    progress: FormProgress


@pytest.fixture
def retired_correct_option(mock_site_context: object) -> RetiredCorrectOption:
    """A one-question quiz whose second correct option has retired; the learner
    ticked only the first."""
    form: Form = FormFactory(strategy=FormStrategy.QUIZ)
    page: FormPage = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="checkboxes", order=0
    )
    kept_correct = QuestionOptionFactory(question=question, order=0, correct=True)
    retired_correct = retire(
        cast(
            "QuestionOption",
            QuestionOptionFactory(question=question, order=1, correct=True),
        )
    )
    progress: FormProgress = FormProgressFactory(form=form)
    QuestionAnswerFactory(
        form_progress=progress, question=question
    ).selected_options.add(kept_correct)
    return RetiredCorrectOption(
        form, page, question, kept_correct, retired_correct, progress
    )


@pytest.mark.django_db
def test_a_retired_correct_option_left_off_the_paper_does_not_make_the_answer_wrong(
    retired_correct_option: RetiredCorrectOption,
) -> None:
    sitting = retired_correct_option
    sitting.progress.served_paper = served_paper_of(
        [(sitting.page, [sitting.question])],
        {sitting.question: [sitting.kept_correct]},
    )
    sitting.progress.save()

    scores = sitting.progress.compute_quiz_scores()

    assert scores == {"score": 1, "max_score": 1}


@pytest.mark.django_db
def test_a_retired_correct_option_left_off_the_paper_is_not_listed_as_missed(
    retired_correct_option: RetiredCorrectOption,
) -> None:
    sitting = retired_correct_option
    sitting.progress.served_paper = served_paper_of(
        [(sitting.page, [sitting.question])],
        {sitting.question: [sitting.kept_correct]},
    )
    sitting.progress.save()

    assert sitting.progress.get_incorrect_quiz_answers() == []


@pytest.mark.django_db
def test_a_missed_question_lists_only_the_correct_options_the_paper_offered(
    retired_correct_option: RetiredCorrectOption,
) -> None:
    sitting = retired_correct_option
    sitting.progress.served_paper = served_paper_of(
        [(sitting.page, [sitting.question])],
        {sitting.question: [sitting.kept_correct]},
    )
    sitting.progress.save()
    sitting.progress.answers.get().selected_options.clear()

    (item,) = sitting.progress.get_incorrect_quiz_answers()

    assert item["correct_options"] == [sitting.kept_correct]


@pytest.mark.django_db
def test_a_live_correct_option_added_since_the_paper_lists_the_question_as_missed(
    retired_correct_option: RetiredCorrectOption,
) -> None:
    sitting = retired_correct_option
    sitting.progress.served_paper = served_paper_of(
        [(sitting.page, [sitting.question])],
        {sitting.question: [sitting.kept_correct]},
    )
    sitting.progress.save()
    added = QuestionOptionFactory(question=sitting.question, order=2, correct=True)

    (item,) = sitting.progress.get_incorrect_quiz_answers()

    assert sitting.progress.compute_quiz_scores()["score"] == 0
    assert item["correct_options"] == [sitting.kept_correct, added]


@pytest.mark.django_db
def test_a_sitting_with_no_paper_is_scored_on_every_option_retired_ones_included(
    retired_correct_option: RetiredCorrectOption,
) -> None:
    scores = retired_correct_option.progress.compute_quiz_scores()

    assert scores == {"score": 0, "max_score": 1}


@pytest.mark.django_db
def test_a_sitting_with_no_paper_is_still_marked_on_a_retired_question_and_page(
    retired_correct_option: RetiredCorrectOption,
) -> None:
    sitting = retired_correct_option
    retire(cast("FormQuestion", FormQuestionFactory(form_page=sitting.page, order=1)))
    retired_page = retire(cast("FormPage", FormPageFactory(form=sitting.form, order=1)))
    FormQuestionFactory(form_page=retired_page, order=0)

    scores = sitting.progress.compute_quiz_scores()

    assert scores["max_score"] == 3


@pytest.mark.django_db
def test_a_sitting_with_a_paper_is_still_marked_on_a_question_retired_after_it_started(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    page = two_question_quiz.first.form_page
    two_question_quiz.progress.served_paper = served_paper_of(
        [(page, [two_question_quiz.first, two_question_quiz.second])],
        {
            two_question_quiz.first: [two_question_quiz.first_right],
            two_question_quiz.second: [two_question_quiz.second_right],
        },
    )
    two_question_quiz.progress.save()
    retire(two_question_quiz.second)

    scores = two_question_quiz.progress.compute_quiz_scores()

    assert scores == {"score": 1, "max_score": 2}


@pytest.mark.django_db
def test_category_value_sum_sums_only_the_options_the_path_offers(
    mock_site_context: object,
) -> None:
    form: Form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    page = FormPageFactory(form=form, order=0, category="theme")
    question = FormQuestionFactory(
        form_page=page, type="multiple_choice", order=0, category="topic"
    )
    chosen = QuestionOptionFactory(question=question, order=0, value="2")
    retire(
        cast(
            "QuestionOption",
            QuestionOptionFactory(question=question, order=1, value="9"),
        )
    )
    progress: FormProgress = FormProgressFactory(form=form)
    QuestionAnswerFactory(
        form_progress=progress, question=question
    ).selected_options.add(chosen)

    progress.complete()

    progress.refresh_from_db()
    assert (progress.scores or {})["theme"]["max_score"] == 2


@pytest.mark.django_db
def test_category_value_sum_counts_a_retired_option_the_sitting_chose_in_the_maximum(
    mock_site_context: object,
) -> None:
    form: Form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    page = FormPageFactory(form=form, order=0, category="theme")
    question = FormQuestionFactory(
        form_page=page, type="multiple_choice", order=0, category="topic"
    )
    QuestionOptionFactory(question=question, order=0, value="2")
    chosen: QuestionOption = QuestionOptionFactory(
        question=question, order=1, value="9"
    )
    progress: FormProgress = FormProgressFactory(form=form)
    QuestionAnswerFactory(
        form_progress=progress, question=question
    ).selected_options.add(chosen)
    retire(chosen)

    progress.complete()

    progress.refresh_from_db()
    theme = (progress.scores or {})["theme"]
    assert (theme["score"], theme["max_score"]) == (9, 9)


@pytest.mark.django_db
def test_completing_a_survey_keeps_the_answer_to_a_question_retired_mid_sitting(
    mock_site_context: object,
) -> None:
    form: Form = FormFactory(strategy=FormStrategy.UNSCORED)
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(form_page=page, order=0)
    FormQuestionFactory(form_page=page, order=1)
    progress: FormProgress = FormProgressFactory(form=form)
    answer = QuestionAnswerFactory(form_progress=progress, question=question)
    retire(question)

    progress.complete()

    progress.refresh_from_db()
    assert list(progress.answers.all()) == [answer]
    assert str(question.id) in (progress.asked or {})["questions"]


@pytest.mark.django_db
def test_question_number_skips_a_retired_question_and_a_retired_page(
    mock_site_context: object,
) -> None:
    form: Form = FormFactory()
    retired_page = retire(cast("FormPage", FormPageFactory(form=form, order=0)))
    FormQuestionFactory(form_page=retired_page, order=0)
    page = FormPageFactory(form=form, order=1)
    retire(cast("FormQuestion", FormQuestionFactory(form_page=page, order=0)))
    wanted = FormQuestionFactory(form_page=page, order=1)

    assert FormQuestion.objects.get(pk=wanted.pk).question_number() == 1


@pytest.mark.django_db
def test_question_number_of_a_retired_question_counts_every_question_before_it(
    mock_site_context: object,
) -> None:
    form: Form = FormFactory()
    retired_page = retire(cast("FormPage", FormPageFactory(form=form, order=0)))
    FormQuestionFactory(form_page=retired_page, order=0)
    page = FormPageFactory(form=form, order=1)
    FormQuestionFactory(form_page=page, order=0)
    gone = retire(cast("FormQuestion", FormQuestionFactory(form_page=page, order=1)))

    assert FormQuestion.objects.get(pk=gone.pk).question_number() == 3


@pytest.mark.django_db
def test_a_new_sitting_defaults_to_learner_submitted_with_no_recorded_limit(
    mock_site_context,
):
    sitting = FormProgressFactory(user=UserFactory())

    assert sitting.completion_reason == CompletionReason.LEARNER_SUBMITTED
    assert sitting.time_limit_minutes is None


# The quiz time limit: when a sitting expires, and how completing it records why.

START = datetime(2030, 1, 1, 12, 0, 0, tzinfo=UTC)
LIMIT_MINUTES = 30
EXPIRY = START + timedelta(minutes=LIMIT_MINUTES)


def _timed_sitting(limit: int | None = LIMIT_MINUTES, **kwargs: object) -> FormProgress:
    """A sitting that started at START, on a form with the given time limit."""
    sitting: FormProgress = FormProgressFactory(
        form=FormFactory(strategy=FormStrategy.QUIZ, time_limit_minutes=limit),
        **kwargs,
    )
    # start_time is auto_now_add, so only an update can place it.
    FormProgress.objects.filter(pk=sitting.pk).update(start_time=START)
    sitting.refresh_from_db()
    return sitting


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("offset", "expected"),
    [
        (timedelta(seconds=-1), False),
        (timedelta(0), False),
        (timedelta(seconds=1), True),
    ],
)
def test_is_expired_is_strict_at_the_sitting_expiry(
    mock_site_context, offset, expected
):
    sitting = _timed_sitting()

    assert sitting.is_expired(EXPIRY + offset) is expected


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("offset", "expected"),
    [
        (timedelta(seconds=-1), False),
        (timedelta(0), False),
        (timedelta(seconds=1), True),
        (timedelta(seconds=10), True),
        (timedelta(seconds=10, microseconds=1), False),
    ],
)
def test_in_grace_covers_ten_seconds_after_the_expiry(
    mock_site_context, offset, expected
):
    sitting = _timed_sitting()

    assert sitting.in_grace(EXPIRY + offset) is expected


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("offset", "expected"),
    [
        (timedelta(seconds=-6), False),
        (timedelta(seconds=-5), True),
        (timedelta(0), True),
        (timedelta(seconds=10), True),
        (timedelta(seconds=10, microseconds=1), False),
    ],
)
def test_accepts_time_up_runs_from_five_seconds_before_to_ten_after(
    mock_site_context, offset, expected
):
    sitting = _timed_sitting()

    assert sitting.accepts_time_up(EXPIRY + offset) is expected


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["is_expired", "in_grace", "accepts_time_up"])
def test_an_untimed_sitting_never_expires(mock_site_context, method):
    sitting = _timed_sitting(limit=None)

    assert getattr(sitting, method)(EXPIRY + timedelta(days=1)) is False


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["is_expired", "in_grace", "accepts_time_up"])
def test_a_completed_sitting_never_expires(mock_site_context, method):
    sitting = _timed_sitting(completed_time=START)

    assert getattr(sitting, method)(EXPIRY + timedelta(seconds=1)) is False


@pytest.mark.django_db
def test_expires_at_is_the_start_plus_the_limit(mock_site_context):
    assert _timed_sitting().expires_at() == EXPIRY


@pytest.mark.django_db
def test_an_untimed_sitting_has_no_expiry(mock_site_context):
    assert _timed_sitting(limit=None).expires_at() is None


@pytest.mark.django_db
def test_complete_defaults_to_learner_submitted(mock_site_context):
    sitting = _timed_sitting()

    with time_machine.travel(START + timedelta(minutes=1), tick=False):
        sitting.complete()

    assert sitting.completion_reason == CompletionReason.LEARNER_SUBMITTED


@pytest.mark.django_db
def test_complete_records_the_limit_in_force(mock_site_context):
    sitting = _timed_sitting()

    with time_machine.travel(START + timedelta(minutes=1), tick=False):
        sitting.complete()

    sitting.refresh_from_db()
    assert sitting.time_limit_minutes == LIMIT_MINUTES


@pytest.mark.django_db
def test_complete_records_no_limit_for_an_untimed_form(mock_site_context):
    sitting = _timed_sitting(limit=None)

    sitting.complete()

    sitting.refresh_from_db()
    assert sitting.time_limit_minutes is None


@pytest.mark.django_db
def test_a_lapsed_time_expired_completion_is_stamped_at_the_expiry(mock_site_context):
    sitting = _timed_sitting()

    with time_machine.travel(EXPIRY + timedelta(hours=3), tick=False):
        sitting.complete(CompletionReason.TIME_EXPIRED)

    assert sitting.completed_time == EXPIRY
    assert sitting.completion_reason == CompletionReason.TIME_EXPIRED


@pytest.mark.django_db
def test_an_early_time_expired_completion_is_stamped_now(mock_site_context):
    sitting = _timed_sitting()
    now = EXPIRY - timedelta(seconds=3)

    with time_machine.travel(now, tick=False):
        sitting.complete(CompletionReason.TIME_EXPIRED, time_up_lead=TIME_UP_LEAD)

    assert sitting.completed_time == now


@pytest.mark.django_db
def test_a_time_expired_completion_ahead_of_the_lead_stays_open(mock_site_context):
    sitting = _timed_sitting()

    with time_machine.travel(EXPIRY - timedelta(minutes=1), tick=False):
        sitting.complete(CompletionReason.TIME_EXPIRED, time_up_lead=TIME_UP_LEAD)

    assert FormProgress.objects.get(pk=sitting.pk).completed_time is None


@pytest.mark.django_db
def test_a_time_expired_completion_before_the_expiry_stays_open(mock_site_context):
    sitting = _timed_sitting()

    with time_machine.travel(EXPIRY - timedelta(seconds=3), tick=False):
        sitting.complete(CompletionReason.TIME_EXPIRED)

    assert FormProgress.objects.get(pk=sitting.pk).completed_time is None


@pytest.mark.django_db
def test_a_time_expired_completion_on_a_form_whose_limit_was_raised_stays_open(
    mock_site_context,
):
    stale = _timed_sitting()
    assert stale.form.time_limit_minutes == LIMIT_MINUTES
    Form.objects.filter(pk=stale.form_id).update(time_limit_minutes=60)

    with time_machine.travel(EXPIRY + timedelta(minutes=1), tick=False):
        completed = stale.complete_if_expired(timezone.now())

    assert completed is False
    assert FormProgress.objects.get(pk=stale.pk).completed_time is None


@pytest.mark.django_db
def test_a_manual_submit_after_the_expiry_is_recorded_as_time_expired(
    mock_site_context,
):
    sitting = _timed_sitting()

    with time_machine.travel(EXPIRY + timedelta(minutes=2), tick=False):
        sitting.complete(CompletionReason.LEARNER_SUBMITTED)

    assert sitting.completion_reason == CompletionReason.TIME_EXPIRED
    assert sitting.completed_time == EXPIRY


@pytest.mark.django_db
def test_a_second_completion_keeps_the_first_reason_and_time(mock_site_context):
    sitting = _timed_sitting()
    with time_machine.travel(START + timedelta(minutes=1), tick=False):
        sitting.complete()
    first_time = sitting.completed_time

    with time_machine.travel(EXPIRY + timedelta(hours=1), tick=False):
        sitting.complete(CompletionReason.TIME_EXPIRED)

    assert sitting.completed_time == first_time
    assert sitting.completion_reason == CompletionReason.LEARNER_SUBMITTED


@pytest.mark.django_db
def test_a_second_completion_sends_no_second_signal(mock_site_context):
    sitting = _timed_sitting()
    sent: list[FormProgress] = []

    def _record(sender: type[FormProgress], attempt: FormProgress, **kwargs) -> None:
        sent.append(attempt)

    form_attempt_completed.connect(_record)
    try:
        sitting.complete()
        sitting.complete()
    finally:
        form_attempt_completed.disconnect(_record)

    assert len(sent) == 1


@pytest.mark.django_db
def test_a_stale_copy_completes_against_the_forms_current_limit(mock_site_context):
    stale = _timed_sitting()
    assert stale.form.time_limit_minutes == LIMIT_MINUTES
    Form.objects.filter(pk=stale.form_id).update(time_limit_minutes=10)

    with time_machine.travel(START + timedelta(minutes=20), tick=False):
        stale.complete()

    assert stale.completion_reason == CompletionReason.TIME_EXPIRED
    assert stale.time_limit_minutes == 10


@pytest.mark.django_db
def test_a_time_expired_completion_on_a_form_whose_limit_was_removed_stays_open(
    mock_site_context,
):
    sitting = _timed_sitting()
    Form.objects.filter(pk=sitting.form_id).update(time_limit_minutes=None)

    with time_machine.travel(EXPIRY + timedelta(hours=1), tick=False):
        sitting.complete(CompletionReason.TIME_EXPIRED)

    assert sitting.completed_time is None
    assert FormProgress.objects.get(pk=sitting.pk).completed_time is None


@pytest.mark.django_db
def test_complete_if_expired_leaves_an_unexpired_sitting_open(mock_site_context):
    sitting = _timed_sitting()

    result = sitting.complete_if_expired(EXPIRY)

    assert result is False
    assert FormProgress.objects.get(pk=sitting.pk).completed_time is None


@pytest.mark.django_db
def test_complete_if_expired_completes_an_expired_sitting(mock_site_context):
    sitting = _timed_sitting()

    with time_machine.travel(EXPIRY + timedelta(seconds=1), tick=False):
        result = sitting.complete_if_expired(timezone.now())

    assert result is True
    assert sitting.completion_reason == CompletionReason.TIME_EXPIRED


def _time_the_quiz(quiz: TwoQuestionQuiz) -> FormProgress:
    FormProgress.objects.filter(pk=quiz.progress.pk).update(start_time=START)
    Form.objects.filter(pk=quiz.form.pk).update(time_limit_minutes=LIMIT_MINUTES)
    quiz.progress.refresh_from_db()
    return quiz.progress


@pytest.mark.django_db
def test_an_expired_sitting_with_no_answers_scores_zero_of_the_served_paper(
    two_question_quiz,
):
    two_question_quiz.progress.answers.all().delete()
    progress = _time_the_quiz(two_question_quiz)

    with time_machine.travel(EXPIRY + timedelta(minutes=1), tick=False):
        progress.complete(CompletionReason.TIME_EXPIRED)

    assert progress.scores == {"score": 0, "max_score": 2}


@pytest.mark.django_db
def test_an_expired_sitting_with_some_answers_marks_only_those(two_question_quiz):
    progress = _time_the_quiz(two_question_quiz)

    with time_machine.travel(EXPIRY + timedelta(minutes=1), tick=False):
        progress.complete(CompletionReason.TIME_EXPIRED)

    assert progress.scores == {"score": 1, "max_score": 2}


@pytest.mark.django_db(transaction=True)
def test_two_threads_completing_one_sitting_complete_it_once(mock_site_context):
    sitting = _timed_sitting()
    sent: list[FormProgress] = []

    def _record(sender: type[FormProgress], attempt: FormProgress, **kwargs) -> None:
        sent.append(attempt)

    def _complete(pk: int) -> None:
        try:
            FormProgress._base_manager.get(pk=pk).complete()
        finally:
            connection.close()

    form_attempt_completed.connect(_record)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            for future in [pool.submit(_complete, sitting.pk) for _ in range(2)]:
                future.result()
    finally:
        form_attempt_completed.disconnect(_record)

    assert len(sent) == 1


def _text_question(form: Form, order: int = 0) -> FormQuestion:
    page = FormPageFactory(form=form, order=order)
    question: FormQuestion = FormQuestionFactory(
        form_page=page, type="short_text", order=order
    )
    return question


def _post(questions: list[FormQuestion]) -> QueryDict:
    post = QueryDict(mutable=True)
    for question in questions:
        post[f"question_{question.id}"] = "an answer"
    return post


@pytest.mark.django_db
def test_latest_versions_returns_each_questions_highest_number(
    mock_site_context: Site, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    first: FormQuestion = FormQuestionFactory()
    second: FormQuestion = FormQuestionFactory()
    save_question_version(first, [], "c1")
    first.question = "Changed"
    first.save()
    save_question_version(first, [], "c2")
    save_question_version(second, [], "c1")

    with django_assert_max_num_queries(1):
        latest = latest_versions([first.id, second.id])

    assert {question_id: v.number for question_id, v in latest.items()} == {
        first.id: 2,
        second.id: 1,
    }


@pytest.mark.django_db
def test_save_answers_records_the_latest_version(mock_site_context: Site) -> None:
    form: Form = FormFactory()
    question = _text_question(form)
    save_question_version(question, [], "c1")
    question.question = "Changed"
    question.save()
    latest = save_question_version(question, [], "c2").version
    progress: FormProgress = FormProgressFactory(form=form)

    progress.save_answers([question], _post([question]))

    assert progress.answers.get().question_version == latest


@pytest.mark.django_db
def test_save_answers_rerecords_the_latest_version_on_a_later_save(
    mock_site_context: Site,
) -> None:
    form: Form = FormFactory()
    question = _text_question(form)
    first = save_question_version(question, [], "c1").version
    progress: FormProgress = FormProgressFactory(form=form)
    QuestionAnswerFactory(
        form_progress=progress, question=question, question_version=first
    )
    question.question = "Changed"
    question.save()
    latest = save_question_version(question, [], "c2").version

    progress.save_answers([question], _post([question]))

    assert progress.answers.get().question_version == latest


@pytest.mark.django_db
def test_save_answers_records_none_for_a_question_without_a_version(
    mock_site_context: Site,
) -> None:
    form: Form = FormFactory()
    question = _text_question(form)
    progress: FormProgress = FormProgressFactory(form=form)

    progress.save_answers([question], _post([question]))

    assert progress.answers.get().question_version is None


@pytest.mark.django_db
def test_save_answers_records_the_pinned_version_over_a_later_one(
    mock_site_context: Site,
) -> None:
    form: Form = FormFactory()
    question = _text_question(form)
    pinned = save_question_version(question, [], "c1").version
    question.question = "Changed"
    question.save()
    save_question_version(question, [], "c2")
    question.pinned_version = pinned
    progress: FormProgress = FormProgressFactory(form=form)

    progress.save_answers([question], _post([question]))

    assert progress.answers.get().question_version == pinned


def _two_versions(
    question: FormQuestion,
) -> tuple[FormQuestionVersion, FormQuestionVersion]:
    first = save_question_version(question, [], "c1").version
    question.question = "Changed"
    question.save()
    second = save_question_version(question, [], "c2").version
    assert first is not None
    assert second is not None
    return first, second


@pytest.mark.django_db
def test_save_answers_records_the_version_the_page_was_rendered_on(
    mock_site_context: Site,
) -> None:
    form: Form = FormFactory()
    question = _text_question(form)
    rendered, _latest = _two_versions(question)
    progress: FormProgress = FormProgressFactory(form=form)
    post = _post([question])
    post[f"rendered_version_{question.id}"] = str(rendered.id)

    progress.save_answers([question], post)

    assert progress.answers.get().question_version == rendered


@pytest.mark.django_db
@pytest.mark.parametrize(
    "posted", ["not-an-id", "7b0f3c1e-5d1b-4a57-9d0e-3f1c2b4a5d6e"]
)
def test_save_answers_records_the_latest_version_when_the_rendered_one_is_unknown(
    mock_site_context: Site, posted: str
) -> None:
    form: Form = FormFactory()
    question = _text_question(form)
    _first, latest = _two_versions(question)
    progress: FormProgress = FormProgressFactory(form=form)
    post = _post([question])
    post[f"rendered_version_{question.id}"] = posted

    progress.save_answers([question], post)

    assert progress.answers.get().question_version == latest


@pytest.mark.django_db
def test_save_answers_refuses_a_rendered_version_of_another_question(
    mock_site_context: Site,
) -> None:
    form: Form = FormFactory()
    question = _text_question(form)
    _first, latest = _two_versions(question)
    other = _text_question(form, 1)
    foreign = save_question_version(other, [], "c1").version
    assert foreign is not None
    progress: FormProgress = FormProgressFactory(form=form)
    post = _post([question])
    post[f"rendered_version_{question.id}"] = str(foreign.id)

    progress.save_answers([question], post)

    assert progress.answers.get().question_version == latest


@pytest.mark.django_db
def test_save_answers_records_the_pinned_version_over_the_rendered_one(
    mock_site_context: Site,
) -> None:
    form: Form = FormFactory()
    question = _text_question(form)
    pinned, later = _two_versions(question)
    question.pinned_version = pinned
    progress: FormProgress = FormProgressFactory(form=form)
    post = _post([question])
    post[f"rendered_version_{question.id}"] = str(later.id)

    progress.save_answers([question], post)

    assert progress.answers.get().question_version == pinned


# One query: the single lookup of every question's latest version.
BATCH_LOOKUP_QUERIES = 1
# Queries save_answers spends writing one answer (measured, no lookup included).
WRITE_QUERIES_PER_ANSWER = 7


@pytest.mark.django_db
@pytest.mark.parametrize("count", [2, 6])
def test_save_answers_looks_up_the_latest_versions_in_one_batch(
    mock_site_context: Site,
    count: int,
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    form: Form = FormFactory()
    questions = [_text_question(form, order) for order in range(count)]
    for question in questions:
        save_question_version(question, [], "c1")
    progress: FormProgress = FormProgressFactory(form=form)
    post = _post(questions)

    with django_assert_max_num_queries(
        BATCH_LOOKUP_QUERIES + WRITE_QUERIES_PER_ANSWER * count
    ):
        progress.save_answers(questions, post)

    assert progress.answers.count() == count


@pytest.fixture
def versioned_choice(mock_site_context: Site) -> FormQuestion:
    """A multiple-choice question with two options and version 1 saved."""
    question: FormQuestion = FormQuestionFactory(type="multiple_choice")
    QuestionOptionFactory(question=question, order=0, correct=True)
    QuestionOptionFactory(question=question, order=1, correct=False)
    save_question_version(question, list(question.options.all()), "c1")
    return question


def _version_backed(question: FormQuestion) -> FormQuestion:
    version = question.versions.get()
    return version.as_question(question)


@pytest.mark.django_db
def test_saving_a_version_backed_question_raises(versioned_choice: FormQuestion):
    backed = _version_backed(versioned_choice)

    with pytest.raises(ValueError, match=re.escape(VERSION_BACKED_READ_ONLY)):
        backed.save()


@pytest.mark.django_db
def test_deleting_a_version_backed_question_raises(versioned_choice: FormQuestion):
    backed = _version_backed(versioned_choice)

    with pytest.raises(ValueError, match=re.escape(VERSION_BACKED_READ_ONLY)):
        backed.delete()


@pytest.mark.django_db
def test_saving_a_version_backed_option_raises(versioned_choice: FormQuestion):
    option = _version_backed(versioned_choice).options.all()[0]

    with pytest.raises(ValueError, match=re.escape(VERSION_BACKED_READ_ONLY)):
        option.save()


@pytest.mark.django_db
def test_deleting_a_version_backed_option_raises(versioned_choice: FormQuestion):
    option = _version_backed(versioned_choice).options.all()[0]

    with pytest.raises(ValueError, match=re.escape(VERSION_BACKED_READ_ONLY)):
        option.delete()


@pytest.mark.django_db
def test_options_of_a_version_backed_question_are_the_versions_options(
    versioned_choice: FormQuestion,
    django_assert_num_queries: DjangoAssertNumQueries,
):
    QuestionOptionFactory(question=versioned_choice, order=2)
    backed = _version_backed(versioned_choice)

    with django_assert_num_queries(0):
        options = list(backed.options.all())

    assert [o.id for o in options] == [o.id for o in versioned_choice.options.all()[:2]]
    assert [o.correct for o in options] == [True, False]


@pytest.mark.django_db
def test_as_question_issues_no_query_for_a_question_loaded_with_its_page(
    versioned_choice: FormQuestion,
    django_assert_num_queries: DjangoAssertNumQueries,
):
    live = FormQuestion.objects.select_related("form_page").get(pk=versioned_choice.pk)
    version = versioned_choice.versions.get()

    with django_assert_num_queries(0):
        backed = version.as_question(live)

    assert backed.form_page == live.form_page


@pytest.mark.django_db
def test_save_answers_records_the_pinned_version_of_a_version_backed_question(
    versioned_choice: FormQuestion,
):
    backed = _version_backed(versioned_choice)
    revise_question(versioned_choice, question="Reworded")
    progress: FormProgress = FormProgressFactory(form=versioned_choice.form_page.form)
    post = QueryDict(mutable=True)
    post[f"question_{backed.id}"] = str(backed.options.all()[0].id)

    progress.save_answers([backed], post)

    assert progress.answers.get().question_version == backed.pinned_version


@pytest.mark.django_db
def test_marking_options_of_a_pinned_question_hold_no_option_added_later(
    versioned_choice: FormQuestion,
):
    backed = _version_backed(versioned_choice)
    QuestionOptionFactory(question=versioned_choice, order=2)

    options = marking_options(backed, None)

    assert [o.id for o in options] == [o.id for o in backed.options.all()]


def _answered_on_version_one(chosen: str) -> FormProgress:
    """A completed sitting on a paper pinned to version 1, whose learner chose the
    "right" or "wrong" option, with the question revised to version 2 afterwards."""
    quiz = versioned_quiz()
    progress: FormProgress = FormProgressFactory(
        form=quiz.form,
        served_paper=quiz.paper,
        scores={"score": 1 if chosen == "right" else 0, "max_score": 1},
    )
    QuestionAnswerFactory(
        form_progress=progress, question=quiz.question
    ).selected_options.add(quiz.right if chosen == "right" else quiz.wrong)
    revise_to_version_two(quiz)
    return progress


@pytest.mark.django_db
def test_compute_quiz_scores_of_a_sitting_on_a_revised_question_equals_the_stored_score(
    mock_site_context: object,
) -> None:
    progress = _answered_on_version_one("right")

    assert progress.compute_quiz_scores() == progress.scores


@pytest.mark.django_db
def test_get_incorrect_quiz_answers_names_the_correct_options_of_the_pinned_version(
    mock_site_context: object,
) -> None:
    progress = _answered_on_version_one("wrong")

    (item,) = progress.get_incorrect_quiz_answers()

    assert [o.text for o in item["correct_options"]] == ["Original right"]


@pytest.mark.django_db
def test_get_incorrect_quiz_answers_marks_the_learner_choice_by_the_pinned_version(
    mock_site_context: object,
) -> None:
    """The option the learner chose carried the revised version's correct flag, so
    a choice version 1 marked wrong was shown as correct."""
    progress = _answered_on_version_one("wrong")

    (item,) = progress.get_incorrect_quiz_answers()

    assert [(o.text, o.correct) for o in item["learner_selected"]] == [
        ("Original wrong", False)
    ]


def _answer_on_version_one(
    quiz: VersionedQuiz, option: QuestionOption
) -> QuestionAnswer:
    """An answer that selects `option` and records the question's version 1."""
    answer: QuestionAnswer = QuestionAnswerFactory(
        form_progress=FormProgressFactory(form=quiz.form),
        question=quiz.question,
        question_version=quiz.question.versions.get(number=1),
    )
    answer.selected_options.add(option)
    return answer


@pytest.mark.django_db
def test_answered_questions_returns_the_pinned_question_for_a_pinned_answer(
    mock_site_context: object,
) -> None:
    quiz = versioned_quiz()
    answer = _answer_on_version_one(quiz, quiz.right)
    revise_to_version_two(quiz)
    loaded = QuestionAnswer.objects.select_related("question").get(pk=answer.pk)

    question = answered_questions([loaded])[quiz.question.id]

    assert question.question == "Original wording"


@pytest.mark.django_db
def test_answered_questions_returns_the_live_question_for_an_unpinned_answer(
    mock_site_context: object,
) -> None:
    question = FormQuestionFactory(question="Live wording")
    answer = QuestionAnswerFactory(question=question)
    loaded = QuestionAnswer.objects.select_related("question").get(pk=answer.pk)

    answered = answered_questions([loaded])[question.id]

    assert answered.question == "Live wording"
    assert answered.pinned_version is None


@pytest.mark.django_db
def test_answered_questions_loads_the_versions_of_many_answers_in_one_query(
    mock_site_context: object, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    progress = FormProgressFactory()
    for _ in range(4):
        question = FormQuestionFactory()
        version = save_question_version(question, [], "c1").version
        QuestionAnswerFactory(
            form_progress=progress, question=question, question_version=version
        )
    answers = list(QuestionAnswer.objects.select_related("question").all())

    with django_assert_max_num_queries(1):
        answered_questions(answers)


@pytest.mark.django_db
def test_answered_questions_costs_no_query_when_the_versions_are_selected(
    mock_site_context: object, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    quiz = versioned_quiz()
    _answer_on_version_one(quiz, quiz.right)
    answers = list(
        QuestionAnswer.objects.select_related("question", "question_version").all()
    )

    with django_assert_max_num_queries(0):
        answered_questions(answers)


@pytest.mark.django_db
def test_answered_options_return_the_text_of_the_version(
    mock_site_context: object,
) -> None:
    quiz = versioned_quiz()
    answer = _answer_on_version_one(quiz, quiz.right)
    revise_to_version_two(quiz)
    loaded = QuestionAnswer.objects.select_related("question").get(pk=answer.pk)
    question = answered_questions([loaded])[quiz.question.id]

    options = answered_options(loaded, question)

    assert [option.text for option in options] == ["Original right"]


@pytest.mark.django_db
def test_answered_options_fall_back_to_the_live_row_an_option_the_version_lacks(
    mock_site_context: object,
) -> None:
    quiz = versioned_quiz()
    answer = _answer_on_version_one(quiz, quiz.right)
    added = QuestionOptionFactory(question=quiz.question, text="Added later", order=2)
    answer.selected_options.add(added)
    loaded = QuestionAnswer.objects.select_related("question").get(pk=answer.pk)
    question = answered_questions([loaded])[quiz.question.id]

    options = answered_options(loaded, question)

    assert [option.text for option in options] == ["Original right", "Added later"]


@pytest.mark.django_db
def test_answered_options_of_an_unpinned_answer_cost_no_query_when_prefetched(
    mock_site_context: object, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    question = FormQuestionFactory(type="multiple_choice")
    option = QuestionOptionFactory(question=question)
    QuestionAnswerFactory(question=question).selected_options.add(option)
    answer = (
        QuestionAnswer.objects.select_related("question")
        .prefetch_related("selected_options")
        .get()
    )
    answered = answered_questions([answer])[question.id]

    with django_assert_max_num_queries(0):
        options = answered_options(answer, answered)

    assert options == [option]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("strategy", "max_attempts", "waits", "expected"),
    [
        (FormStrategy.QUIZ, 2, [], True),
        (FormStrategy.QUIZ, 0, [], False),
        (FormStrategy.QUIZ, 0, [5], True),
        (FormStrategy.UNSCORED, 2, [], False),
    ],
)
def test_is_attempt_limited_follows_strategy_cap_and_waits(
    mock_site_context: Site,
    strategy: FormStrategy,
    max_attempts: int,
    waits: list[int],
    expected: bool,
) -> None:
    form = FormFactory(
        strategy=strategy, max_attempts=max_attempts, retry_wait_minutes=waits
    )

    assert form.is_attempt_limited() is expected


@pytest.mark.django_db
def test_a_course_restarted_completion_keeps_the_answers_and_ignores_the_time_limit(
    mock_site_context: Site,
) -> None:
    sitting = _timed_sitting()
    page = FormPageFactory(form=sitting.form, order=0)
    question = FormQuestionFactory(form_page=page, order=0)
    answer = QuestionAnswerFactory(form_progress=sitting, question=question)

    with time_machine.travel(START + timedelta(minutes=1), tick=False):
        sitting.complete(CompletionReason.COURSE_RESTARTED)

    sitting.refresh_from_db()
    assert sitting.completion_reason == CompletionReason.COURSE_RESTARTED
    assert sitting.completed_time == START + timedelta(minutes=1)
    assert sitting.asked
    assert sitting.answers.filter(pk=answer.pk).exists()


# Completing a sitting because the learner left it.

LEFT_AT = START + timedelta(minutes=10)


@pytest.mark.django_db
def test_a_disturbance_before_the_expiry_records_reason_kind_and_instant(
    mock_site_context: Site,
) -> None:
    sitting = _timed_sitting()

    with time_machine.travel(LEFT_AT + timedelta(minutes=1), tick=False):
        sitting.complete_disturbed(
            DisturbanceKind.LOGOUT, LEFT_AT, Disturbance.AUTO_MARK
        )

    sitting.refresh_from_db()
    assert (
        sitting.completion_reason,
        sitting.disturbance_kind,
        sitting.disturbed_at,
        sitting.completed_time,
    ) == (
        CompletionReason.DISTURBED_MARK,
        DisturbanceKind.LOGOUT,
        LEFT_AT,
        LEFT_AT,
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "left_at", [EXPIRY, EXPIRY + timedelta(minutes=5)], ids=["at", "after"]
)
def test_a_disturbance_no_earlier_than_the_expiry_records_the_time_running_out(
    mock_site_context: Site, left_at: datetime
) -> None:
    sitting = _timed_sitting()

    with time_machine.travel(EXPIRY + timedelta(hours=1), tick=False):
        ended = sitting.complete_disturbed(
            DisturbanceKind.LOGOUT, left_at, Disturbance.AUTO_FAIL
        )

    sitting.refresh_from_db()
    assert (
        ended,
        sitting.completion_reason,
        sitting.completed_time,
        sitting.disturbance_kind,
        sitting.disturbed_at,
    ) == (True, CompletionReason.TIME_EXPIRED, EXPIRY, None, None)


@pytest.mark.django_db
def test_a_disturbance_instant_in_the_future_is_stored_as_now(
    mock_site_context: Site,
) -> None:
    sitting = _timed_sitting()
    now = LEFT_AT

    with time_machine.travel(now, tick=False):
        completed = sitting.complete_disturbed(
            DisturbanceKind.AUTO_EXIT,
            now + timedelta(seconds=4),
            Disturbance.AUTO_MARK,
        )

    sitting.refresh_from_db()
    assert (completed, sitting.completed_time, sitting.disturbed_at) == (
        True,
        now,
        now,
    )


@pytest.mark.django_db
def test_a_second_disturbance_changes_nothing(mock_site_context: Site) -> None:
    sitting = _timed_sitting()
    with time_machine.travel(LEFT_AT + timedelta(minutes=2), tick=False):
        sitting.complete_disturbed(
            DisturbanceKind.LOGOUT, LEFT_AT, Disturbance.AUTO_MARK
        )

        second = sitting.complete_disturbed(
            DisturbanceKind.AWAY, LEFT_AT + timedelta(minutes=1), Disturbance.AUTO_FAIL
        )

    sitting.refresh_from_db()
    assert (second, sitting.disturbance_kind, sitting.disturbed_at) == (
        False,
        DisturbanceKind.LOGOUT,
        LEFT_AT,
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("reason", "kind", "at"),
    [
        (CompletionReason.DISTURBED_FAIL, DisturbanceKind.LOGOUT, None),
        (CompletionReason.DISTURBED_FAIL, None, LEFT_AT),
        (CompletionReason.LEARNER_SUBMITTED, DisturbanceKind.LOGOUT, LEFT_AT),
        (CompletionReason.DISTURBED_MARK, None, None),
    ],
    ids=["no-instant", "no-kind", "other-reason", "no-pair"],
)
def test_a_disturbance_completion_with_a_mismatched_pair_is_refused(
    mock_site_context: Site,
    reason: CompletionReason,
    kind: DisturbanceKind | None,
    at: datetime | None,
) -> None:
    sitting = _timed_sitting()

    with pytest.raises(ValueError, match=re.escape(DISTURBANCE_MISMATCH)):
        sitting.complete(reason, disturbance_kind=kind, disturbed_at=at)


@pytest.mark.django_db
def test_a_disturbed_fail_stores_zero_of_the_max_score_and_keeps_the_answers(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    progress = two_question_quiz.progress

    progress.complete_disturbed(
        DisturbanceKind.LOGOUT, timezone.now(), Disturbance.AUTO_FAIL
    )

    progress.refresh_from_db()
    assert (
        progress.scores,
        progress.answers.count(),
        quiz_verdict(two_question_quiz.form, progress),
    ) == ({"score": 0, "max_score": 2}, 1, False)


@pytest.mark.django_db
def test_a_disturbed_mark_scores_the_saved_answers_only(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    progress = two_question_quiz.progress

    progress.complete_disturbed(
        DisturbanceKind.LOGOUT, timezone.now(), Disturbance.AUTO_MARK
    )

    progress.refresh_from_db()
    assert progress.scores == {"score": 1, "max_score": 2}


def _moderate(
    quiz: TwoQuestionQuiz, question: FormQuestion, **fields: object
) -> MarkModeration:
    moderation: MarkModeration = MarkModerationFactory(
        form_progress=quiz.progress, question=question, **fields
    )
    return moderation


@pytest.mark.django_db
def test_saving_a_stored_mark_moderation_again_raises(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    moderation = _moderate(two_question_quiz, two_question_quiz.second)
    moderation.reason = "Changed"

    with pytest.raises(ValueError, match=re.escape(MARK_MODERATION_APPEND_ONLY)):
        moderation.save()


@pytest.mark.django_db
def test_queryset_update_of_mark_moderations_raises(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    _moderate(two_question_quiz, two_question_quiz.second)

    with pytest.raises(ValueError, match=re.escape(MARK_MODERATION_APPEND_ONLY)):
        MarkModeration.objects.update(reason="Changed")


@pytest.mark.django_db
def test_bulk_update_of_mark_moderations_raises(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    moderation = _moderate(two_question_quiz, two_question_quiz.second)
    moderation.reason = "Changed"

    with pytest.raises(ValueError, match=re.escape(MARK_MODERATION_APPEND_ONLY)):
        MarkModeration.objects.bulk_update([moderation], ["reason"])


@pytest.mark.django_db
def test_deleting_the_sitting_removes_its_mark_moderations(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    _moderate(two_question_quiz, two_question_quiz.second)

    two_question_quiz.progress.delete()

    assert MarkModeration.objects.count() == 0


@pytest.mark.django_db
def test_deleting_a_moderated_question_is_blocked(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    _moderate(two_question_quiz, two_question_quiz.second)

    with pytest.raises(ProtectedError), transaction.atomic():
        two_question_quiz.second.delete()


@pytest.mark.django_db
def test_mark_moderations_of_another_site_are_not_listed(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    _moderate(two_question_quiz, two_question_quiz.second)
    with site_context(SiteFactory(domain="other.example.com", name="Other")):
        assert MarkModeration.objects.count() == 0


@pytest.mark.django_db
def test_effective_scores_are_the_system_scores_until_a_mark_is_moderated(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    progress = two_question_quiz.progress
    progress.complete()

    assert progress.effective_scores() == {"score": 1, "max_score": 2}
    assert progress.is_moderated is False


@pytest.mark.django_db
def test_effective_scores_are_the_moderated_scores_once_set(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    progress = two_question_quiz.progress
    progress.complete()
    progress.moderated_scores = {"score": 2, "max_score": 2}

    assert progress.effective_scores() == {"score": 2, "max_score": 2}
    assert progress.is_moderated is True


@pytest.mark.django_db
def test_quiz_percentage_passed_and_verdict_follow_the_moderated_scores(
    two_question_quiz: TwoQuestionQuiz,
) -> None:
    progress = two_question_quiz.progress
    progress.complete()
    assert progress.passed() is False

    progress.moderated_scores = {"score": 2, "max_score": 2}

    assert progress.quiz_percentage() == 100
    assert progress.passed() is True
    assert quiz_verdict(two_question_quiz.form, progress) is True
    assert attempt_completes_form(progress) is True


@pytest.mark.django_db
def test_current_mark_moderations_holds_the_newest_row_per_question_in_one_query(
    two_question_quiz: TwoQuestionQuiz,
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    _moderate(two_question_quiz, two_question_quiz.first, awarded=False)
    newest_first = _moderate(two_question_quiz, two_question_quiz.first, awarded=True)
    only_second = _moderate(two_question_quiz, two_question_quiz.second)

    with django_assert_max_num_queries(1):
        current = two_question_quiz.progress.current_mark_moderations()

    assert current == {
        two_question_quiz.first.id: newest_first,
        two_question_quiz.second.id: only_second,
    }


NO_PERCENTAGE = "|".join(
    map(re.escape, [QUIZ_NOT_SCORED_YET, NOT_SCORED_AS_QUIZ, QUIZ_HAS_NO_QUESTIONS])
)


@pytest.mark.parametrize(
    "pair",
    [None, {}, {"score": 1}, {"max_score": 1}, {"score": 0, "max_score": 0}],
    ids=["none", "empty", "no-max", "no-score", "zero-max"],
)
def test_quiz_percentage_of_raises_on_a_pair_with_no_percentage(
    pair: dict[str, int] | None,
) -> None:
    with pytest.raises(ValueError, match=NO_PERCENTAGE):
        quiz_percentage_of(pair)


def test_quiz_percentage_of_rounds_the_share_of_the_maximum() -> None:
    assert quiz_percentage_of({"score": 2, "max_score": 3}) == 67


@pytest.mark.django_db
def test_incorrect_answers_flag_only_the_questions_a_mark_moderation_changed(
    mock_site_context: object,
) -> None:
    """A removed-mark question used to carry no sign that its mark was changed."""
    progress, (first, second, _third) = _three_question_quiz()
    right = first.options.get(correct=True)
    QuestionAnswerFactory(form_progress=progress, question=first).selected_options.add(
        right
    )
    MarkModerationFactory(
        form_progress=progress, question=first, awarded=False, system_mark=True
    )

    flags = {
        item["question"]: item["mark_moderated"]
        for item in progress.get_incorrect_quiz_answers()
    }

    assert flags[first] is True
    assert flags[second] is False


@pytest.mark.django_db
def test_only_a_quiz_form_is_a_quiz(mock_site_context):
    assert is_quiz(FormFactory(strategy=FormStrategy.QUIZ))
    assert not is_quiz(FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM))
    assert not is_quiz(FormPageFactory())

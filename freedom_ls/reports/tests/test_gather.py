"""Tests for freedom_ls.reports.gather.gather_cohort_report_data."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest
import time_machine
from pytest_django.fixtures import DjangoAssertNumQueries

from django.contrib.sites.models import Site
from django.db import connection
from django.db.models import Prefetch
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, CoursePart, Topic
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    MarkModerationFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    CompletionReason,
    DisturbanceKind,
    Form,
    FormStrategy,
    QuestionType,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import cohort_counts
from freedom_ls.learner_progress.attempts import AttemptRefusal, ExtraAttempts
from freedom_ls.learner_progress.factories import (
    CourseProgressFactory,
    ExtraAttemptEntryFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.learning_time import part_learning_seconds
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import (
    earlier_runs_for_learner,
    registrations_with_progress_for_learner,
)
from freedom_ls.learner_progress.tests.helpers import (
    course_progress_record,
    earlier_run_record,
)
from freedom_ls.learner_progress.utils import ensure_course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.reports.at_risk import (
    FailedLatestQuizAttemptRule,
    LearnerDetailLike,
    NoRecordedActivityRule,
)
from freedom_ls.reports.gather import (
    FOOTER_COHORT_MAX_CHARS,
    FOOTER_LINE_MAX_CHARS,
    FOOTER_ORGANISATION_MAX_CHARS,
    WORDMARK_CONDENSED_MAX_CHARS,
    WORDMARK_FULL_MAX_CHARS,
    CohortFigures,
    QuizTallies,
    ScoreSummary,
    _abbreviate_quiz_title,
    _build_attention_list,
    _build_learner_row,
    _build_quiz_columns,
    _build_summary_tables,
    _chunk_quiz_columns,
    _completed_items,
    _completion_counts,
    _completion_percentage,
    _evaluate_at_risk_flags,
    _latest_completion,
    _quiz_result_for,
    _truncate_to_budget,
    _unique_abbreviations,
    _wordmark_size_class,
    active_registrations,
    build_confusion_block,
    build_progress_data,
    cohort_figures,
    gather_cohort_progress,
    gather_cohort_report_data,
    gather_course_details_for_learners,
    gather_learner_course_details,
    score_attempt,
    tally_quiz_answers,
)
from freedom_ls.reports.indexes import (
    FormProgressIndex,
    QuestionIndex,
    SatQuestions,
    build_question_index,
    fold_form_progress_rows,
    fold_topic_progress_rows,
    index_distractors,
    merge_progress_indexes,
)
from freedom_ls.reports.report_data import (
    AtRiskFlag,
    CohortReportData,
    CorrectOption,
    LearnerCourseDetail,
    LearnerDetail,
    LearnerRow,
    LearnerSummary,
    QuizColumn,
    QuizResult,
)
from freedom_ls.reports.statuses import ProgressStatus, progress_status
from freedom_ls.reports.tests.gather_input_builders import (
    JAN_1,
    JAN_2,
    JAN_3,
    LEARNER_ID,
    OTHER_LEARNER_ID,
    PLACEMENT_ID,
    a_catalogue,
    a_learner,
    a_page,
    a_progress_index,
    a_question,
    a_quiz,
    a_roster,
    a_survey,
    a_topic,
    an_attempt,
    an_option,
    attempted,
)
from freedom_ls.reports.tests.helpers import form_progress, topic_progress
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire, retired

# Organisation.name allows 150 characters, and this is one of exactly that
# length, so both the wordmark and the footer budget have to cut it.
LONG_ORG_NAME = (
    "Northside College of Advanced Hydrology and Environmental Science " * 3
)[:150]

# Longer than the footer's second line holds, so the budget has to cut it.
LONG_COHORT_NAME = "Autumn Intake for Advanced Environmental Fieldwork and Survey"

# Established empirically: the number of queries gather_cohort_report_data
# issues for one course with one quiz, regardless of how many learners or
# questions it has. See test_query_count_is_constant_across_learner_and_question_scale.
GATHER_QUERY_BOUND = 16

# The instant every quiz result in these tests is judged at.
DECIDED_AT = datetime(2026, 2, 1, tzinfo=UTC)

# The most queries gather_learner_course_details issues for one course with one
# quiz, however many attempts or registrations the learner has.
DETAIL_QUERY_BOUND = 12


def _attach(
    collection: object, child: object, order: int = 0
) -> ContentCollectionItemFactory:
    return ContentCollectionItemFactory(
        collection_object=collection, child_object=child, order=order
    )


def _one_learner_cohort(
    course: Course, *, user: User | None = None, is_active: bool = True
) -> tuple[Cohort, CourseProgress]:
    """A one-member cohort registered for `course`, and that member's record.

    Everything the report reads hangs off the record rather than off the
    person, so a test that wants progress has to have one.
    """
    cohort: Cohort = CohortFactory()
    member = user if user is not None else UserFactory()
    CohortMembershipFactory(cohort=cohort, learner__user=member)
    registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
    # The record is resolved while the registration is active, because only an
    # active grant resolves; the requested state is applied afterwards.
    record = course_progress_record(course, member)
    CohortCourseRegistration.objects.filter(pk=registration.pk).update(
        is_active=is_active
    )
    return cohort, record


def _build_cohort_with_quiz(*, learner_count: int, question_count: int) -> str:
    """Build a cohort with one course, one quiz, and every learner answering every
    question correctly in a single completed attempt."""
    cohort = CohortFactory()
    course = CourseFactory()
    registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
    quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
    _attach(course, quiz)
    page = FormPageFactory(form=quiz, order=0)

    questions_and_correct_options = []
    for i in range(question_count):
        question = FormQuestionFactory(
            form_page=page, type=QuestionType.MULTIPLE_CHOICE, order=i
        )
        correct_option = QuestionOptionFactory(
            question=question, text="Right", correct=True, order=0
        )
        QuestionOptionFactory(question=question, text="Wrong", correct=False, order=1)
        questions_and_correct_options.append((question, correct_option))

    for _ in range(learner_count):
        learner = UserFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=learner)
        record = course_progress_record(registration.course, learner)
        attempt = form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": question_count, "max_score": question_count},
        )
        for question, correct_option in questions_and_correct_options:
            answer = QuestionAnswerFactory(form_progress=attempt, question=question)
            answer.selected_options.add(correct_option)

    return str(cohort.id)


@pytest.mark.django_db
def test_gather_returns_expected_shape_for_small_cohort(mock_site_context):
    course = CourseFactory(title="Astronomy")

    topic = TopicFactory(title="Stars")
    _attach(course, topic, order=0)

    quiz = FormFactory(
        title="Astronomy Quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=50
    )
    _attach(course, quiz, order=1)
    page = FormPageFactory(form=quiz, order=0)
    question = FormQuestionFactory(
        form_page=page,
        type=QuestionType.CHECKBOXES,
        question="Which are planets?",
        order=0,
    )
    correct_option = QuestionOptionFactory(
        question=question, text="Mars", correct=True, order=0
    )
    QuestionOptionFactory(question=question, text="Sun", correct=False, order=1)

    cohort, record = _one_learner_cohort(
        course, user=UserFactory(first_name="Ada", last_name="Lovelace")
    )
    now = timezone.now()
    topic_progress(record, topic, complete_time=now)
    attempt = form_progress(
        record, quiz, completed_time=now, scores={"score": 1, "max_score": 1}
    )
    answer = QuestionAnswerFactory(form_progress=attempt, question=question)
    answer.selected_options.add(correct_option)

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    assert data.cohort_name == cohort.name
    assert data.cohort_size == 1
    assert len(data.courses) == 1

    course_section = data.courses[0]
    assert course_section.title == "Astronomy"
    assert course_section.is_active is True
    assert len(course_section.quizzes) == 1
    assert course_section.quizzes[0].title == "Astronomy Quiz"
    assert len(course_section.learner_rows) == 1

    row = course_section.learner_rows[0]
    assert row.full_name == "Ada Lovelace"
    assert row.completion_percentage == 100

    quiz_cell = row.quiz_cells[quiz.id]
    assert quiz_cell is not None
    assert quiz_cell.passed is True
    assert quiz_cell.attempt_count == 1

    assert len(data.learners) == 1
    assert data.learners[0].has_any_progress is True


@pytest.mark.django_db
def test_the_screen_gather_leaves_out_only_the_logo(
    mock_site_context,
):
    course = CourseFactory()
    quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
    _attach(course, quiz, order=0)
    question = FormQuestionFactory(
        form_page=FormPageFactory(form=quiz, order=0),
        type=QuestionType.CHECKBOXES,
        order=0,
    )
    QuestionOptionFactory(question=question, text="Mars", correct=True, order=0)
    wrong_option = QuestionOptionFactory(
        question=question, text="Sun", correct=False, order=1
    )
    cohort, record = _one_learner_cohort(course)
    attempt = form_progress(
        record, quiz, completed_time=timezone.now(), scores={"score": 0, "max_score": 1}
    )
    QuestionAnswerFactory(
        form_progress=attempt, question=question
    ).selected_options.add(wrong_option)

    full = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)
    with patch("freedom_ls.reports.gather.load_organisation_logo_data_uri") as logo:
        screen = gather_cohort_report_data(
            str(cohort.id), mock_site_context.pk, pdf_detail=False
        )

    logo.assert_not_called()
    assert screen.organisation.logo_data_uri is None
    assert full.courses[0].confusions_by_quiz
    assert (
        screen.cohort_size,
        screen.median_completion,
        screen.not_started_count,
        screen.complete_count,
        [learner.flags for learner in screen.attention_list.learners],
        screen.courses[0].confusions_by_quiz,
        screen.courses[0].summary_tables,
    ) == (
        full.cohort_size,
        full.median_completion,
        full.not_started_count,
        full.complete_count,
        [learner.flags for learner in full.attention_list.learners],
        full.courses[0].confusions_by_quiz,
        full.courses[0].summary_tables,
    )


@pytest.mark.django_db
def test_summary_rows_are_keyed_on_the_learner_not_the_user(mock_site_context):
    """The id the report emits is the Learner's, which is what the anchors use."""
    course = CourseFactory()
    _attach(course, TopicFactory())
    cohort, record = _one_learner_cohort(course)

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    assert data.courses[0].learner_rows[0].learner_id == record.learner_id
    assert data.learners[0].learner_id == record.learner_id


@pytest.mark.django_db
def test_completion_percentage_ignores_stale_course_progress_field(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    _attach(course, topic)
    cohort, record = _one_learner_cohort(course)
    record.progress_percentage = 87
    record.save(update_fields=["progress_percentage"])

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    row = data.courses[0].learner_rows[0]
    assert row.completion_percentage == 0


def _cohort_with_two_question_quiz(*, pass_percentage: int | None = 50):
    """Cohort with one course holding a two-question quiz. Returns the pieces a test
    needs to have a learner sit it."""
    course = CourseFactory()
    quiz = FormFactory(
        title="Two Question Quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=pass_percentage,
    )
    _attach(course, quiz)
    page = FormPageFactory(form=quiz, order=0)

    questions = []
    for i in range(2):
        question = FormQuestionFactory(
            form_page=page,
            type=QuestionType.MULTIPLE_CHOICE,
            question=f"Question {i + 1}?",
            order=i,
        )
        correct_option = QuestionOptionFactory(
            question=question, text="Right", correct=True, order=0
        )
        QuestionOptionFactory(question=question, text="Wrong", correct=False, order=1)
        questions.append((question, correct_option))

    cohort, record = _one_learner_cohort(course)
    return cohort, record, quiz, questions


@pytest.mark.django_db
def test_confusion_denominator_counts_learners_who_left_a_question_blank(
    mock_site_context,
):
    """A learner who sat the quiz and skipped the question is a respondent who got it wrong."""
    cohort, record, quiz, questions = _cohort_with_two_question_quiz()
    (answered, correct_option), (blank, _) = questions
    attempt = form_progress(
        record, quiz, completed_time=timezone.now(), scores={"score": 1, "max_score": 2}
    )
    answer = QuestionAnswerFactory(form_progress=attempt, question=answered)
    answer.selected_options.add(correct_option)

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    confusion = data.courses[0].confusions_by_quiz[quiz.id].questions[0]
    assert confusion.question_text == blank.question
    assert confusion.respondent_count == 1
    assert confusion.wrong_count == 1


@pytest.mark.django_db
def test_failed_quiz_does_not_count_toward_report_completion_percentage(
    mock_site_context,
):
    """The report's completion figures follow the same pass-to-complete rule as the course."""
    cohort, record, quiz, _questions = _cohort_with_two_question_quiz(
        pass_percentage=80
    )
    form_progress(
        record, quiz, completed_time=timezone.now(), scores={"score": 0, "max_score": 2}
    )

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    assert data.courses[0].learner_rows[0].completion_percentage == 0


@pytest.mark.django_db
def test_passing_a_retry_restores_the_report_completion_percentage(mock_site_context):
    """The latest completed sitting decides, so a passing retry counts the quiz as done."""
    cohort, record, quiz, _questions = _cohort_with_two_question_quiz(
        pass_percentage=80
    )
    with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 2},
        )
    with time_machine.travel("2026-01-02T00:00:00Z", tick=False):
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 2, "max_score": 2},
        )

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    assert data.courses[0].learner_rows[0].completion_percentage == 100


@pytest.mark.django_db
def test_latest_attempt_score_used_across_three_attempts_at_different_times(
    mock_site_context,
):
    course = CourseFactory()
    quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
    _attach(course, quiz)
    cohort, record = _one_learner_cohort(course)

    with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 1},
        )
    with time_machine.travel("2026-01-02T00:00:00Z", tick=False):
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 1, "max_score": 1},
        )
    with time_machine.travel("2026-01-03T00:00:00Z", tick=False):
        latest = form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 1},
        )

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    quiz_result = data.courses[0].learner_rows[0].quiz_cells[quiz.id]
    assert quiz_result is not None
    assert quiz_result.attempt_count == 3
    assert quiz_result.completed_at == latest.completed_time
    assert quiz_result.passed is False


@pytest.mark.django_db
def test_null_quiz_pass_percentage_yields_no_passed_verdict(mock_site_context):
    course = CourseFactory()
    quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=None)
    _attach(course, quiz)
    cohort, record = _one_learner_cohort(course)
    form_progress(
        record, quiz, completed_time=timezone.now(), scores={"score": 1, "max_score": 1}
    )

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    quiz_result = data.courses[0].learner_rows[0].quiz_cells[quiz.id]
    assert quiz_result is not None
    assert quiz_result.passed is None


@pytest.mark.django_db
def test_learner_with_no_progress_rows_is_zero_percent_with_no_activity(
    mock_site_context,
):
    course = CourseFactory()
    _attach(course, TopicFactory())
    cohort, _record = _one_learner_cohort(course)

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    row = data.courses[0].learner_rows[0]
    detail = data.learners[0]
    assert row.completion_percentage == 0
    assert detail.has_any_progress is False
    assert detail.has_reportable_activity is False


@pytest.mark.django_db
def test_learner_who_opened_an_item_without_completing_it_has_nothing_to_report(
    mock_site_context,
):
    """The two flags disagree for this learner, and the detail section relies on it.

    Opening a topic writes a TopicProgress row, so `has_any_progress` is True and
    the no-recorded-activity at-risk rule stays silent -- but there is no
    completion, quiz result or wrong answer to print.
    """
    course = CourseFactory()
    topic = TopicFactory()
    _attach(course, topic)
    cohort, record = _one_learner_cohort(course)
    topic_progress(record, topic, complete_time=None)

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    detail = data.learners[0]
    assert detail.completion_percentage == 0
    assert detail.has_any_progress is True
    assert detail.has_reportable_activity is False


def _two_course_cohort_with_one_learner() -> tuple[
    Cohort, User, Course, Course, Topic, Form
]:
    """One learner in a cohort registered for two courses; the first holds a
    topic and the second holds a quiz."""
    cohort: Cohort = CohortFactory()
    user: User = UserFactory()
    CohortMembershipFactory(cohort=cohort, learner__user=user)
    first_course: Course = CourseFactory(title="First")
    second_course: Course = CourseFactory(title="Second")
    topic: Topic = TopicFactory()
    quiz: Form = FormFactory(strategy=FormStrategy.QUIZ)
    _attach(first_course, topic)
    _attach(second_course, quiz)
    CohortCourseRegistrationFactory(cohort=cohort, course=first_course)
    CohortCourseRegistrationFactory(cohort=cohort, course=second_course)
    return cohort, user, first_course, second_course, topic, quiz


def _row_for(data: CohortReportData, course: Course) -> LearnerRow:
    (section,) = [s for s in data.courses if s.course_id == course.id]
    return section.learner_rows[0]


@pytest.mark.django_db
def test_an_opened_topic_starts_only_its_own_course_in_the_cohort_report(
    mock_site_context: Site,
) -> None:
    cohort, user, first_course, second_course, topic, _quiz = (
        _two_course_cohort_with_one_learner()
    )
    topic_progress(
        course_progress_record(first_course, user), topic, complete_time=None
    )

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    assert _row_for(data, first_course).has_any_progress is True
    assert _row_for(data, second_course).has_any_progress is False


@pytest.mark.django_db
def test_an_opened_quiz_starts_only_its_own_course_in_the_cohort_report(
    mock_site_context: Site,
) -> None:
    cohort, user, first_course, second_course, _topic, quiz = (
        _two_course_cohort_with_one_learner()
    )
    form_progress(course_progress_record(second_course, user), quiz)

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    assert _row_for(data, first_course).has_any_progress is False
    assert _row_for(data, second_course).has_any_progress is True


@pytest.mark.django_db
def test_learner_with_activity_on_one_course_still_appears_in_other_course(
    mock_site_context,
):
    cohort = CohortFactory()
    user = UserFactory()
    CohortMembershipFactory(cohort=cohort, learner__user=user)

    active_course = CourseFactory()
    active_registration = CohortCourseRegistrationFactory(
        cohort=cohort, course=active_course
    )
    topic_done = TopicFactory()
    _attach(active_course, topic_done)
    topic_progress(
        course_progress_record(active_registration.course, user),
        topic_done,
        complete_time=timezone.now(),
    )

    quiet_course = CourseFactory(title="Untouched Course")
    quiet_registration = CohortCourseRegistrationFactory(
        cohort=cohort, course=quiet_course
    )
    _attach(quiet_course, TopicFactory())
    course_progress_record(quiet_registration.course, user)

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    sections_by_title = {section.title: section for section in data.courses}
    quiet_section = sections_by_title["Untouched Course"]
    assert len(quiet_section.learner_rows) == 1
    assert quiet_section.learner_rows[0].completion_percentage == 0


@pytest.mark.django_db
def test_inactive_registration_produces_course_section_marked_inactive(
    mock_site_context,
):
    course = CourseFactory()
    _attach(course, TopicFactory())
    cohort, _record = _one_learner_cohort(course, is_active=False)

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    assert len(data.courses) == 1
    assert data.courses[0].is_active is False


@pytest.mark.django_db
def test_correct_none_option_selected_counts_as_distractor(mock_site_context):
    course = CourseFactory()
    quiz = FormFactory(strategy=FormStrategy.QUIZ)
    _attach(course, quiz)
    page = FormPageFactory(form=quiz, order=0)
    question = FormQuestionFactory(
        form_page=page, type=QuestionType.MULTIPLE_CHOICE, order=0
    )
    QuestionOptionFactory(question=question, text="Right", correct=True, order=0)
    undecided_option = QuestionOptionFactory(
        question=question, text="Undecided", correct=None, order=1
    )
    cohort, record = _one_learner_cohort(course)

    attempt = form_progress(
        record, quiz, completed_time=timezone.now(), scores={"score": 0, "max_score": 1}
    )
    answer = QuestionAnswerFactory(form_progress=attempt, question=question)
    answer.selected_options.add(undecided_option)

    data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

    confusion_block = data.courses[0].confusions_by_quiz[quiz.id]
    distractor_texts = [
        text
        for confusion in confusion_block.questions
        for text, _count, _retired in confusion.distractors
    ]
    assert "Undecided" in distractor_texts


def _build_quiz_with_first_attempt_misses(
    *, respondent_count: int, wrong_count: int
) -> tuple[str, UUID]:
    """One quiz, one question; the first `wrong_count` first-attempt learners answer
    wrong, the rest answer correctly. Returns (cohort_id, quiz_id)."""
    cohort = CohortFactory()
    course = CourseFactory()
    registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
    quiz = FormFactory(strategy=FormStrategy.QUIZ)
    _attach(course, quiz)
    page = FormPageFactory(form=quiz, order=0)
    question = FormQuestionFactory(
        form_page=page, type=QuestionType.MULTIPLE_CHOICE, order=0
    )
    correct_option = QuestionOptionFactory(
        question=question, text="Right", correct=True, order=0
    )
    wrong_option = QuestionOptionFactory(
        question=question, text="Wrong", correct=False, order=1
    )

    for i in range(respondent_count):
        learner = UserFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=learner)
        attempt = form_progress(
            course_progress_record(registration.course, learner),
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 1},
        )
        answer = QuestionAnswerFactory(form_progress=attempt, question=question)
        answer.selected_options.add(wrong_option if i < wrong_count else correct_option)

    return str(cohort.id), quiz.id


@pytest.mark.django_db
def test_confusion_shows_plain_counts_below_respondent_threshold(mock_site_context):
    cohort_id, quiz_id = _build_quiz_with_first_attempt_misses(
        respondent_count=9, wrong_count=3
    )

    data = gather_cohort_report_data(cohort_id, mock_site_context.pk)

    confusion = data.courses[0].confusions_by_quiz[quiz_id].questions[0]
    assert confusion.respondent_count == 9
    assert confusion.wrong_count == 3
    assert confusion.show_percentage is False
    assert confusion.wrong_percentage is None


@pytest.mark.django_db
def test_confusion_shows_percentage_at_respondent_threshold(mock_site_context):
    cohort_id, quiz_id = _build_quiz_with_first_attempt_misses(
        respondent_count=10, wrong_count=3
    )

    data = gather_cohort_report_data(cohort_id, mock_site_context.pk)

    confusion = data.courses[0].confusions_by_quiz[quiz_id].questions[0]
    assert confusion.respondent_count == 10
    assert confusion.wrong_count == 3
    assert confusion.show_percentage is True
    assert confusion.wrong_percentage == 30


@pytest.mark.django_db
def test_gathering_one_site_excludes_data_from_another_site(mock_site_context):
    other_site = SiteFactory()

    course_a = CourseFactory(title="Site A Course")
    topic_a = TopicFactory(title="Site A Topic")
    _attach(course_a, topic_a)
    cohort_a, record_a = _one_learner_cohort(
        course_a, user=UserFactory(first_name="Site", last_name="Alpha")
    )
    topic_progress(record_a, topic_a, complete_time=timezone.now())

    # organisation too: CohortFactory's SubFactory does not inherit an
    # explicit site=, so without this the cohort would sit on site B while its
    # organisation sat on site A.
    cohort_b = CohortFactory(
        name="Isolation Cohort B",
        site=other_site,
        organisation=OrganisationFactory(site=other_site),
    )
    learner_b = UserFactory(first_name="Site", last_name="Beta", site=other_site)
    CohortMembershipFactory(cohort=cohort_b, learner__user=learner_b, site=other_site)
    course_b = CourseFactory(title="Site B Course", site=other_site)
    registration_b = CohortCourseRegistrationFactory(
        cohort=cohort_b, course=course_b, site=other_site
    )
    topic_b = TopicFactory(title="Site B Topic", site=other_site)
    placement_b = ContentCollectionItemFactory(
        collection_object=course_b, child_object=topic_b, order=0, site=other_site
    )
    # Built row by row rather than through the topic_progress helper: the
    # ambient site is still site A here, so the helper's placement lookup would
    # not see site B's collection item.
    TopicProgressFactory(
        course_progress=ensure_course_progress_record(
            # _base_manager: the ambient site is still site A, so the
            # site-aware manager would not find site B's learner.
            Learner._base_manager.get(
                user=learner_b, organisation=cohort_b.organisation
            ),
            course_b,
            registration_b,
        ),
        topic=topic_b,
        collection_item=placement_b,
        complete_time=timezone.now(),
        site=other_site,
    )

    data = gather_cohort_report_data(str(cohort_a.id), mock_site_context.pk)

    assert [learner.full_name for learner in data.learners] == ["Site Alpha"]
    assert [section.title for section in data.courses] == ["Site A Course"]


def _build_cohort_with_quiz_titles(titles: list[str]) -> str:
    """One cohort, one learner, one course carrying a quiz per title, in order."""
    course = CourseFactory()
    for order, title in enumerate(titles):
        quiz = FormFactory(title=title, strategy=FormStrategy.QUIZ)
        _attach(course, quiz, order=order)
    cohort, _record = _one_learner_cohort(course)
    return str(cohort.id)


@pytest.mark.django_db
class TestSummaryTableSplitting:
    @override_settings(REPORTS_MAX_QUIZ_COLUMNS=10)
    def test_a_ten_column_budget_splits_an_eleven_quiz_course(self, mock_site_context):
        """Ten is the shipped budget, measured on rendered A4 landscape pages: at
        eleven quiz columns the "Last item completed" column is squeezed below the
        width one item title needs and its text runs into "When".
        """
        cohort_id = _build_cohort_with_quiz_titles(
            [f"Course Quiz {index:02d}" for index in range(1, 12)]
        )

        data = gather_cohort_report_data(cohort_id, mock_site_context.pk)

        tables = data.courses[0].summary_tables
        assert [len(table.quizzes) for table in tables] == [10, 1]

    @override_settings(REPORTS_MAX_QUIZ_COLUMNS=11)
    def test_every_quiz_appears_in_exactly_one_summary_table(self, mock_site_context):
        cohort_id = _build_cohort_with_quiz_titles(
            [f"Course Quiz {index:02d}" for index in range(1, 17)]
        )

        data = gather_cohort_report_data(cohort_id, mock_site_context.pk)

        section = data.courses[0]
        placed = [
            quiz.form_id for table in section.summary_tables for quiz in table.quizzes
        ]
        assert placed == [quiz.form_id for quiz in section.quizzes]
        assert len(placed) == len(set(placed))

    def test_course_with_no_quizzes_still_yields_one_table(self, mock_site_context):
        course = CourseFactory()
        _attach(course, TopicFactory())
        cohort, _record = _one_learner_cohort(course)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        tables = data.courses[0].summary_tables
        assert len(tables) == 1
        assert tables[0].quizzes == []
        assert len(tables[0].rows) == 1


@pytest.mark.django_db
class TestQuizAbbreviations:
    def test_abbreviations_reach_the_columns_in_course_order(self, mock_site_context):
        """That the abbreviations are wired to the columns at all, and per course.

        How a single title is shortened is settled in test_gather_helpers.py;
        what only the whole gather can show is that the result lands on
        CourseSection.quizzes, in the order the course lists its quizzes.
        """
        cohort_id = _build_cohort_with_quiz_titles(
            ["Voltage Quiz 01", "Hydrology Quiz 12", "Ratios Quiz 10"]
        )

        data = gather_cohort_report_data(cohort_id, mock_site_context.pk)

        abbreviations = [quiz.abbreviation for quiz in data.courses[0].quizzes]
        assert abbreviations == ["VQ01", "HQ12", "RQ10"]


@pytest.mark.django_db
class TestLearnerOrdering:
    def _build_cohort_with_surnames(self, surnames: list[str]) -> str:
        cohort = CohortFactory()
        course = CourseFactory()
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
        _attach(course, TopicFactory())
        for surname in surnames:
            user = UserFactory(first_name="Sam", last_name=surname)
            CohortMembershipFactory(cohort=cohort, learner__user=user)
            course_progress_record(registration.course, user)
        return str(cohort.id)

    def test_summary_rows_are_alphabetical_by_surname(self, mock_site_context):
        cohort_id = self._build_cohort_with_surnames(
            ["Okonkwo", "Abara", "Nakamura", "Bergstrom"]
        )

        data = gather_cohort_report_data(cohort_id, mock_site_context.pk)

        names = [row.full_name for row in data.courses[0].learner_rows]
        assert names == [
            "Sam Abara",
            "Sam Bergstrom",
            "Sam Nakamura",
            "Sam Okonkwo",
        ]

    def test_summary_row_order_matches_learner_detail_order(self, mock_site_context):
        cohort_id = self._build_cohort_with_surnames(
            ["Okonkwo", "Abara", "Nakamura", "Bergstrom"]
        )

        data = gather_cohort_report_data(cohort_id, mock_site_context.pk)

        assert [row.learner_id for row in data.courses[0].learner_rows] == [
            detail.learner_id for detail in data.learners
        ]

    def test_summary_table_rows_follow_the_same_order(self, mock_site_context):
        cohort_id = self._build_cohort_with_surnames(["Okonkwo", "Abara"])

        data = gather_cohort_report_data(cohort_id, mock_site_context.pk)

        table = data.courses[0].summary_tables[0]
        assert [row.learner_id for row in table.rows] == [
            detail.learner_id for detail in data.learners
        ]


@pytest.mark.django_db
class TestRequestedByName:
    def test_requested_by_name_reaches_the_report_data(self, mock_site_context):
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())

        data = gather_cohort_report_data(
            str(cohort.id), mock_site_context.pk, requested_by_name="Ada Lovelace"
        )

        assert data.requested_by_name == "Ada Lovelace"

    def test_requested_by_name_defaults_to_empty(self, mock_site_context):
        cohort = CohortFactory()

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.requested_by_name == ""


@pytest.mark.django_db
def test_query_count_is_constant_across_learner_and_question_scale(
    mock_site_context, django_assert_max_num_queries
):
    small_cohort_id = _build_cohort_with_quiz(learner_count=2, question_count=2)
    with django_assert_max_num_queries(GATHER_QUERY_BOUND):
        gather_cohort_report_data(small_cohort_id, mock_site_context.pk)

    large_cohort_id = _build_cohort_with_quiz(learner_count=6, question_count=6)
    with django_assert_max_num_queries(GATHER_QUERY_BOUND):
        gather_cohort_report_data(large_cohort_id, mock_site_context.pk)


def _cohort_out_of_attempts(*, extra_given: bool) -> tuple[str, Callable[[int], None]]:
    """A cohort and a function that adds learners to it. Each added learner has
    failed a one-attempt quiz once and, when `extra_given`, been given one
    extra attempt at it."""
    course, _topic, quiz = _quiz_course()
    Form.objects.filter(pk=quiz.pk).update(max_attempts=1)
    cohort = CohortFactory()
    CohortCourseRegistrationFactory(cohort=cohort, course=course)
    placement = collection_item_for(course, quiz)

    def add_learners(count: int) -> None:
        for _ in range(count):
            user = UserFactory()
            CohortMembershipFactory(cohort=cohort, learner__user=user)
            record = course_progress_record(course, user)
            form_progress(
                record,
                quiz,
                completed_time=timezone.now(),
                scores={"score": 0, "max_score": 2},
            )
            if extra_given:
                ExtraAttemptEntryFactory(
                    course_progress=record, collection_item=placement, count=1
                )

    return str(cohort.id), add_learners


@pytest.mark.django_db
class TestExtraAttemptsInTheReport:
    def test_a_learner_out_of_attempts_is_flagged(self, mock_site_context):
        cohort_id, add_learners = _cohort_out_of_attempts(extra_given=False)
        add_learners(1)

        data = gather_cohort_report_data(cohort_id, mock_site_context.pk)

        (learner,) = data.learners
        assert "no_attempts_left" in [flag.rule_id for flag in learner.flags]

    def test_a_learner_given_an_extra_attempt_is_not_flagged_and_shows_the_raised_count(
        self, mock_site_context
    ):
        cohort_id, add_learners = _cohort_out_of_attempts(extra_given=True)
        add_learners(1)

        data = gather_cohort_report_data(cohort_id, mock_site_context.pk)

        (learner,) = data.learners
        (result,) = learner.quiz_results
        assert "no_attempts_left" not in [flag.rule_id for flag in learner.flags]
        assert result.attempt_status is not None
        assert (result.attempt_status.max_attempts, result.attempt_status.left) == (
            2,
            1,
        )

    def test_the_query_count_is_the_same_for_two_learners_and_six(
        self, mock_site_context, django_assert_max_num_queries
    ):
        cohort_id, add_learners = _cohort_out_of_attempts(extra_given=True)
        add_learners(2)
        with CaptureQueriesContext(connection) as small_run:
            gather_cohort_report_data(cohort_id, mock_site_context.pk)
        add_learners(4)

        with django_assert_max_num_queries(len(small_run.captured_queries)):
            gather_cohort_report_data(cohort_id, mock_site_context.pk)


@pytest.mark.django_db
class TestQuizAttempts:
    def test_attempts_are_chronological_and_agree_with_the_latest_figures(
        self, mock_site_context
    ):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
        _attach(course, quiz)
        cohort, record = _one_learner_cohort(course)

        for day, score in enumerate((0, 1, 2), start=1):
            with time_machine.travel(f"2026-01-0{day}T00:00:00Z", tick=False):
                form_progress(
                    record,
                    quiz,
                    completed_time=timezone.now(),
                    scores={"score": score, "max_score": 2},
                )

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        result = data.learners[0].quiz_results[0]
        assert [attempt.attempt_number for attempt in result.attempts] == [1, 2, 3]
        assert [attempt.percentage for attempt in result.attempts] == [0, 50, 100]
        # The two views of the same rows cannot disagree.
        assert len(result.attempts) == result.attempt_count
        assert result.attempts[-1].percentage == result.latest_percentage
        assert result.attempts[-1].passed == result.passed
        assert result.attempts[-1].completed_at == result.completed_at

    def test_an_incomplete_sitting_is_not_an_attempt(self, mock_site_context):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
        _attach(course, quiz)
        cohort, record = _one_learner_cohort(course)
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 1, "max_score": 1},
        )
        form_progress(record, quiz, completed_time=None, scores={})

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        result = data.learners[0].quiz_results[0]
        assert len(result.attempts) == 1
        assert result.attempt_count == 1


@pytest.mark.django_db
class TestFlagSeverity:
    def test_rules_carry_their_declared_severity(self, mock_site_context):
        course = CourseFactory()
        _attach(course, TopicFactory())
        cohort, _record = _one_learner_cohort(course)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        flags = {flag.rule_id: flag.severity for flag in data.learners[0].flags}
        assert flags["no_activity"] == "error"


@pytest.mark.django_db
class TestOrganisationBrand:
    def test_the_cohorts_organisation_is_carried_onto_the_report(
        self, mock_site_context
    ):
        cohort = CohortFactory(
            organisation=OrganisationFactory(name="Northside College")
        )

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.organisation.name == "Northside College"

    def test_a_short_name_is_carried_whole_into_every_slot(self, mock_site_context):
        cohort = CohortFactory(
            organisation=OrganisationFactory(name="Northside College")
        )

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.organisation.wordmark_name == "Northside College"
        assert data.organisation.footer_name == "Northside College"
        assert data.organisation.wordmark_size_class == "full"

    def test_a_long_name_is_kept_in_full_and_cut_for_each_slot(self, mock_site_context):
        cohort = CohortFactory(organisation=OrganisationFactory(name=LONG_ORG_NAME))

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.organisation.name == LONG_ORG_NAME
        assert len(data.organisation.wordmark_name) <= WORDMARK_CONDENSED_MAX_CHARS
        assert len(data.organisation.footer_name) <= FOOTER_ORGANISATION_MAX_CHARS
        assert len(data.organisation.wordmark_name) > len(data.organisation.footer_name)

    def test_a_long_name_is_set_at_the_condensed_size(self, mock_site_context):
        cohort = CohortFactory(organisation=OrganisationFactory(name=LONG_ORG_NAME))

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.organisation.wordmark_size_class == "condensed"

    def test_an_organisation_without_a_logo_has_no_data_uri(self, mock_site_context):
        cohort = CohortFactory(organisation=OrganisationFactory())

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.organisation.logo_data_uri is None


@pytest.mark.django_db
class TestFooterCohortName:
    def test_a_short_cohort_name_is_carried_whole_into_the_footer(
        self, mock_site_context
    ):
        cohort = CohortFactory(name="Cohort A")

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.footer_cohort_name == "Cohort A"

    def test_a_long_cohort_name_is_kept_in_full_and_cut_for_the_footer(
        self, mock_site_context
    ):
        cohort = CohortFactory(name=LONG_COHORT_NAME)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.cohort_name == LONG_COHORT_NAME
        assert len(data.footer_cohort_name) <= FOOTER_COHORT_MAX_CHARS
        assert data.footer_cohort_name.endswith("…")


@pytest.mark.django_db
class TestPoweredByAttribution:
    def test_an_ordinary_organisation_carries_the_platform_mark(
        self, mock_site_context
    ):
        cohort = CohortFactory(organisation=OrganisationFactory())

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.show_powered_by is True

    def test_the_sites_own_house_organisation_does_not(self, mock_site_context):
        cohort = CohortFactory(organisation=get_default_organisation(mock_site_context))

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.show_powered_by is False


@pytest.mark.django_db
class TestSiteName:
    def test_header_title_is_preferred_over_the_site_name(self, mock_site_context):
        cohort = CohortFactory()

        with override_settings(HEADER_TITLE="Bright Academy"):
            data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.site_name == "Bright Academy"

    def test_falls_back_to_the_site_row_when_no_header_title_is_set(
        self, mock_site_context
    ):
        cohort = CohortFactory()

        with override_settings(HEADER_TITLE=None):
            data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.site_name == mock_site_context.name


@pytest.fixture
def cohort_with_a_quiz_and_a_survey(mock_site_context):
    """One course holding a quiz and a survey, both completed by the same learner.

    A survey's questions never reach the quiz analysis, so its answers are the
    case that distinguishes "every answer in the cohort" from "every quiz answer".
    """
    course = CourseFactory()

    quiz = FormFactory(
        title="Astronomy Quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=50
    )
    _attach(course, quiz, order=0)
    quiz_page = FormPageFactory(form=quiz, order=0)
    quiz_question = FormQuestionFactory(
        form_page=quiz_page,
        type=QuestionType.MULTIPLE_CHOICE,
        question="Which planet is red?",
        order=0,
    )
    QuestionOptionFactory(question=quiz_question, text="Mars", correct=True, order=0)
    distractor = QuestionOptionFactory(
        question=quiz_question, text="Venus", correct=False, order=1
    )

    survey = FormFactory(
        title="Confidence Survey", strategy=FormStrategy.CATEGORY_VALUE_SUM
    )
    _attach(course, survey, order=1)
    survey_page = FormPageFactory(form=survey, order=0)
    survey_question = FormQuestionFactory(
        form_page=survey_page,
        type=QuestionType.MULTIPLE_CHOICE,
        question="How confident do you feel?",
        order=0,
    )
    survey_option = QuestionOptionFactory(
        question=survey_question, text="Very confident", correct=None, order=0
    )

    cohort, record = _one_learner_cohort(course)
    now = timezone.now()
    quiz_attempt = form_progress(
        record, quiz, completed_time=now, scores={"score": 0, "max_score": 1}
    )
    QuestionAnswerFactory(
        form_progress=quiz_attempt, question=quiz_question
    ).selected_options.add(distractor)

    survey_attempt = form_progress(
        record, survey, completed_time=now, scores={"Confidence": 3}
    )
    QuestionAnswerFactory(
        form_progress=survey_attempt, question=survey_question
    ).selected_options.add(survey_option)

    return cohort


@pytest.mark.django_db
class TestSurveysAlongsideQuizzes:
    def test_a_completed_survey_does_not_stop_the_report_being_gathered(
        self, cohort_with_a_quiz_and_a_survey, mock_site_context
    ):
        data = gather_cohort_report_data(
            str(cohort_with_a_quiz_and_a_survey.id), mock_site_context.pk
        )

        assert [quiz.title for quiz in data.courses[0].quizzes] == ["Astronomy Quiz"]

    def test_a_survey_question_is_absent_from_the_confusion_tally(
        self, cohort_with_a_quiz_and_a_survey, mock_site_context
    ):
        data = gather_cohort_report_data(
            str(cohort_with_a_quiz_and_a_survey.id), mock_site_context.pk
        )

        confusions = data.courses[0].confusions_by_quiz
        assert [
            question.question_text
            for block in confusions.values()
            for question in block.questions
        ] == ["Which planet is red?"]

    def test_a_completed_survey_counts_toward_course_completion(
        self, cohort_with_a_quiz_and_a_survey, mock_site_context
    ):
        """The survey has no pass mark, so completing it is enough — unlike the quiz
        this learner failed, which is why the count is 1 of 2 rather than 2."""
        data = gather_cohort_report_data(
            str(cohort_with_a_quiz_and_a_survey.id), mock_site_context.pk
        )

        row = data.courses[0].learner_rows[0]
        assert row.completed_item_count == 1
        assert row.total_item_count == 2


@pytest.mark.django_db
class TestQuizWithNoQuestions:
    def test_a_completed_sitting_reports_no_percentage_or_verdict(
        self, mock_site_context
    ):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
        _attach(course, quiz)
        FormPageFactory(form=quiz, order=0)
        cohort, record = _one_learner_cohort(course)
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 0},
        )

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        result = data.learners[0].quiz_results[0]
        assert result.latest_percentage is None
        assert result.passed is None


def _two_records_for_one_course(course):
    """A cohort member who is also registered for `course` individually.

    Two grants are two enrolments, so this person holds two course progress
    records for one course. Returns (cohort, cohort record, individual record).
    """
    cohort = CohortFactory()
    membership = CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
    cohort_registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
    individual_registration = LearnerCourseRegistrationFactory(
        learner=membership.learner, course=course
    )
    return (
        cohort,
        course_progress_record(cohort_registration.course, membership.learner.user),
        ensure_course_progress_record(
            membership.learner, course, individual_registration
        ),
    )


@pytest.mark.django_db
class TestScopedToOneCourseProgressRecord:
    """The failure mode is not an arbitrary record but every record merging.

    A learner holding two records for one course does the same course twice,
    and the cohort's report has to answer for the cohort's record alone --
    every figure on it, not merely the completion count.
    """

    def test_the_latest_attempt_is_the_latest_within_this_record(
        self, mock_site_context
    ):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=80)
        _attach(course, quiz)
        cohort, cohort_record, individual_record = _two_records_for_one_course(course)

        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            form_progress(
                cohort_record,
                quiz,
                completed_time=timezone.now(),
                scores={"score": 0, "max_score": 2},
            )
        # Newer and passing, so it would take the cell outright if the two
        # records were read as one.
        with time_machine.travel("2026-01-02T00:00:00Z", tick=False):
            form_progress(
                individual_record,
                quiz,
                completed_time=timezone.now(),
                scores={"score": 2, "max_score": 2},
            )

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        result = data.courses[0].learner_rows[0].quiz_cells[quiz.id]
        assert result is not None
        assert result.attempt_count == 1
        assert result.passed is False

    def test_the_first_attempt_is_the_first_within_this_record(self, mock_site_context):
        """The confusion tally counts first attempts, and "first" is per record."""
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        page = FormPageFactory(form=quiz, order=0)
        question = FormQuestionFactory(
            form_page=page, type=QuestionType.MULTIPLE_CHOICE, order=0
        )
        QuestionOptionFactory(question=question, text="Right", correct=True, order=0)
        chosen_alone = QuestionOptionFactory(
            question=question, text="Chosen alone", correct=False, order=1
        )
        chosen_with_the_cohort = QuestionOptionFactory(
            question=question, text="Chosen with the cohort", correct=False, order=2
        )
        cohort, cohort_record, individual_record = _two_records_for_one_course(course)

        # Earlier, so a first-attempt rule keyed on the person alone takes it.
        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            alone = form_progress(
                individual_record,
                quiz,
                completed_time=timezone.now(),
                scores={"score": 0, "max_score": 1},
            )
            QuestionAnswerFactory(
                form_progress=alone, question=question
            ).selected_options.add(chosen_alone)
        with time_machine.travel("2026-01-02T00:00:00Z", tick=False):
            with_the_cohort = form_progress(
                cohort_record,
                quiz,
                completed_time=timezone.now(),
                scores={"score": 0, "max_score": 1},
            )
            QuestionAnswerFactory(
                form_progress=with_the_cohort, question=question
            ).selected_options.add(chosen_with_the_cohort)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        confusion = data.courses[0].confusions_by_quiz[quiz.id].questions[0]
        assert confusion.respondent_count == 1
        assert confusion.distractors == [("Chosen with the cohort", 1, False)]

    def test_completions_are_not_unioned_across_two_records(self, mock_site_context):
        course = CourseFactory()
        done_alone = TopicFactory(title="Done alone")
        done_with_the_cohort = TopicFactory(title="Done with the cohort")
        _attach(course, done_alone, order=0)
        _attach(course, done_with_the_cohort, order=1)
        cohort, cohort_record, individual_record = _two_records_for_one_course(course)
        now = timezone.now()
        topic_progress(individual_record, done_alone, complete_time=now)
        topic_progress(cohort_record, done_with_the_cohort, complete_time=now)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        row = data.courses[0].learner_rows[0]
        assert (row.completed_item_count, row.total_item_count) == (1, 2)
        assert [item.title for item in data.learners[0].completed_items] == [
            "Done with the cohort"
        ]

    def test_a_fresh_record_with_no_activity_is_not_activity(self, mock_site_context):
        """Every registered learner holds a record from day one.

        A `has_any_progress` keyed on the record existing would report the
        whole cohort as active and silence the no-recorded-activity flag for
        every one of them.
        """
        cohort = CohortFactory()
        user = UserFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=user)
        course = CourseFactory()
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
        _attach(course, TopicFactory())
        course_progress_record(registration.course, user)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        detail = data.learners[0]
        assert detail.has_any_progress is False
        assert [flag.rule_id for flag in detail.flags] == ["no_activity"]


class _RestartedMemberWorld:
    """A cohort of three on one course holding a topic and a one-question quiz.

    The first member completed the topic and sat the quiz wrongly on the cohort
    run; `restart` then starts a new run for them.
    """

    def __init__(self) -> None:
        self.course = CourseFactory()
        self.topic = TopicFactory(title="Basics")
        self.quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
        _attach(self.course, self.topic, order=0)
        _attach(self.course, self.quiz, order=1)
        page = FormPageFactory(form=self.quiz, order=0)
        self.question = FormQuestionFactory(
            form_page=page, type=QuestionType.MULTIPLE_CHOICE, order=0
        )
        QuestionOptionFactory(
            question=self.question, text="Right", correct=True, order=0
        )
        self.old_option = QuestionOptionFactory(
            question=self.question, text="Old mistake", correct=False, order=1
        )
        self.new_option = QuestionOptionFactory(
            question=self.question, text="New mistake", correct=False, order=2
        )
        self.cohort = CohortFactory()
        self.registration = CohortCourseRegistrationFactory(
            cohort=self.cohort, course=self.course
        )
        self.restarted = self.add_member()
        self.add_member()
        self.add_member()

    def add_member(self) -> User:
        user: User = UserFactory()
        CohortMembershipFactory(cohort=self.cohort, learner__user=user)
        course_progress_record(self.course, user)
        return user

    def sit(self, record: CourseProgress, option: object, day: str) -> None:
        with time_machine.travel(day, tick=False):
            sitting = form_progress(
                record,
                self.quiz,
                completed_time=timezone.now(),
                scores={"score": 0, "max_score": 1},
            )
            QuestionAnswerFactory(
                form_progress=sitting, question=self.question
            ).selected_options.add(option)

    def restart(self, user: User | None = None) -> CourseProgress:
        learner = Learner.objects.get(user=user or self.restarted)
        restart = restart_course(
            learner, self.course, actor=UserFactory(), reason="Fresh start"
        )
        record: CourseProgress = ensure_course_progress_record(
            learner, self.course, restart
        )
        return record

    def closed_record(self) -> CourseProgress:
        record: CourseProgress = CourseProgress.objects.get(
            learner__user=self.restarted, cohort_registration=self.registration
        )
        return record


@pytest.fixture
def restarted_member_world(mock_site_context: Site) -> _RestartedMemberWorld:
    world = _RestartedMemberWorld()
    closed = world.closed_record()
    topic_progress(closed, world.topic, complete_time=timezone.now())
    world.sit(closed, world.old_option, "2026-01-01T00:00:00Z")
    return world


@pytest.mark.django_db
class TestCohortReportFollowsTheCurrentRun:
    def _restarted_row(
        self, world: _RestartedMemberWorld, mock_site_context: Site
    ) -> LearnerRow:
        data = gather_cohort_report_data(str(world.cohort.id), mock_site_context.pk)
        (row,) = [
            row
            for row in data.courses[0].learner_rows
            if row.learner_id == Learner.objects.get(user=world.restarted).pk
        ]
        return row

    def test_a_restarted_member_reads_at_the_new_runs_figures(
        self, mock_site_context: Site, restarted_member_world: _RestartedMemberWorld
    ) -> None:
        restarted_member_world.restart()

        row = self._restarted_row(restarted_member_world, mock_site_context)

        assert (row.completed_item_count, row.total_item_count) == (0, 2)
        assert row.quiz_cells[restarted_member_world.quiz.id] is None

    def test_a_restarted_member_is_labelled_and_the_others_are_not(
        self, mock_site_context: Site, restarted_member_world: _RestartedMemberWorld
    ) -> None:
        restarted_member_world.restart()

        data = gather_cohort_report_data(
            str(restarted_member_world.cohort.id), mock_site_context.pk
        )

        assert [row.restarted for row in data.courses[0].learner_rows].count(True) == 1
        assert [detail.restarted for detail in data.learners].count(True) == 1
        assert self._restarted_row(restarted_member_world, mock_site_context).restarted

    def test_a_quiz_sat_in_both_runs_is_never_folded_into_one_figure(
        self, mock_site_context: Site, restarted_member_world: _RestartedMemberWorld
    ) -> None:
        record = restarted_member_world.restart()
        restarted_member_world.sit(
            record, restarted_member_world.new_option, "2026-02-01T00:00:00Z"
        )

        row = self._restarted_row(restarted_member_world, mock_site_context)

        result = row.quiz_cells[restarted_member_world.quiz.id]
        assert result is not None
        assert result.attempt_count == 1

    def test_the_confusion_tally_leaves_out_the_closed_runs_sittings(
        self, mock_site_context: Site, restarted_member_world: _RestartedMemberWorld
    ) -> None:
        record = restarted_member_world.restart()
        restarted_member_world.sit(
            record, restarted_member_world.new_option, "2026-02-01T00:00:00Z"
        )

        data = gather_cohort_report_data(
            str(restarted_member_world.cohort.id), mock_site_context.pk
        )

        confusion = (
            data.courses[0]
            .confusions_by_quiz[restarted_member_world.quiz.id]
            .questions[0]
        )
        assert confusion.distractors == [("New mistake", 1, False)]

    def test_a_member_restarted_twice_reads_at_the_latest_run(
        self, mock_site_context: Site, restarted_member_world: _RestartedMemberWorld
    ) -> None:
        restarted_member_world.restart()
        record = restarted_member_world.restart()
        topic_progress(
            record, restarted_member_world.topic, complete_time=timezone.now()
        )

        row = self._restarted_row(restarted_member_world, mock_site_context)

        assert (row.completed_item_count, row.total_item_count) == (1, 2)
        assert row.restarted is True

    def test_the_progress_gather_counts_the_current_run(
        self, mock_site_context: Site, restarted_member_world: _RestartedMemberWorld
    ) -> None:
        restarted_member_world.restart()

        data = gather_cohort_progress(
            str(restarted_member_world.cohort.id), mock_site_context.pk
        )

        assert data.not_started_count == 3

    def test_the_query_count_does_not_grow_with_the_restarts(
        self,
        mock_site_context: Site,
        restarted_member_world: _RestartedMemberWorld,
        django_assert_max_num_queries: DjangoAssertNumQueries,
    ) -> None:
        restarted_member_world.restart()
        restarted_member_world.restart(restarted_member_world.add_member())

        with django_assert_max_num_queries(GATHER_QUERY_BOUND):
            gather_cohort_report_data(
                str(restarted_member_world.cohort.id), mock_site_context.pk
            )


# Tests of the query-free helpers in freedom_ls.reports.gather.
#
# No `django_db` marker on anything below this point, deliberately. pytest-django
# blocks database access in unmarked tests, so every test here doubles as proof
# that the helper it covers issues no queries -- the guarantee the whole-function
# query bound above cannot give per function.
#
# Inputs come from `gather_input_builders`, which hands back real but unsaved
# model instances. See its docstring for why unsaved is enough.
def _a_column(title: str = "A Quiz") -> QuizColumn:
    return QuizColumn(
        form_id=a_quiz(title).id, title=title, abbreviation="AQ", pass_percentage=50
    )


def _a_learner_row(
    *,
    learner_id: UUID = LEARNER_ID,
    completion: int = 0,
    columns: list[QuizColumn] | None = None,
) -> LearnerRow:
    """A row carrying an (empty) cell for each of `columns`, as gather builds it."""
    return LearnerRow(
        learner_id=learner_id,
        full_name="A Learner",
        completion_percentage=completion,
        has_any_progress=completion > 0,
        completed_item_count=0,
        total_item_count=0,
        last_completed_title=None,
        last_completed_at=None,
        quiz_cells={column.form_id: None for column in columns or []},
    )


def _a_detail(
    *,
    completion: int = 0,
    flags: list[AtRiskFlag] | None = None,
    has_any_progress: bool = False,
) -> LearnerDetail:
    return LearnerDetail(
        learner_id=LEARNER_ID,
        full_name="A Learner",
        sort_key=("Learner", "A"),
        completion_percentage=completion,
        completed_item_count=0,
        total_item_count=1,
        last_completed_title=None,
        last_completed_at=None,
        has_any_progress=has_any_progress,
        completed_items=[],
        quiz_results=[],
        report_generated_at=JAN_1,
        flags=flags if flags is not None else [],
    )


def _a_question_index(*questions_and_options) -> QuestionIndex:
    """Build a QuestionIndex from (question, options) pairs, as the loader would."""
    questions = [question for question, _ in questions_and_options]
    options = {question.id: opts for question, opts in questions_and_options}
    return build_question_index(questions, options)


class TestAbbreviateQuizTitle:
    def test_a_trailing_number_is_kept_whole(self) -> None:
        assert _abbreviate_quiz_title("Hydrology Quiz 12") == "HQ12"

    def test_a_title_without_a_number_uses_word_initials(self) -> None:
        assert _abbreviate_quiz_title("Orbit Quiz") == "OQ"

    def test_a_single_word_title_is_truncated_to_four_letters(self) -> None:
        assert _abbreviate_quiz_title("Orbits") == "ORBI"

    def test_a_single_word_title_with_a_number_keeps_its_initial(self) -> None:
        assert _abbreviate_quiz_title("Orbits 3") == "O3"

    def test_a_title_of_only_a_number_returns_that_number(self) -> None:
        assert _abbreviate_quiz_title("7") == "7"

    def test_an_empty_title_returns_an_empty_string(self) -> None:
        assert _abbreviate_quiz_title("") == ""

    def test_only_the_first_four_words_contribute_initials(self) -> None:
        assert _abbreviate_quiz_title("Alpha Beta Gamma Delta Epsilon") == "ABGD"

    def test_repeated_whitespace_between_words_is_ignored(self) -> None:
        assert _abbreviate_quiz_title("Orbit   Quiz") == "OQ"


class TestUniqueAbbreviations:
    def test_distinct_titles_keep_their_own_abbreviations(self) -> None:
        assert _unique_abbreviations(["Orbit Quiz", "Stellar Test"]) == ["OQ", "ST"]

    def test_a_colliding_abbreviation_is_suffixed(self) -> None:
        assert _unique_abbreviations(["Orbit Quiz", "Optics Quiz"]) == ["OQ", "OQ-2"]

    def test_a_third_collision_takes_the_next_suffix(self) -> None:
        titles = ["Orbit Quiz", "Optics Quiz", "Optical Quiz"]

        assert _unique_abbreviations(titles) == ["OQ", "OQ-2", "OQ-3"]

    def test_an_empty_title_list_yields_no_abbreviations(self) -> None:
        assert _unique_abbreviations([]) == []


class TestWordmarkSizeClass:
    def test_a_short_name_is_full_size(self) -> None:
        assert _wordmark_size_class("Northside College") == "full"

    def test_a_name_exactly_at_the_full_threshold_is_full_size(self) -> None:
        name = "N" * WORDMARK_FULL_MAX_CHARS

        assert _wordmark_size_class(name) == "full"

    def test_a_name_one_character_past_the_full_threshold_is_condensed(self) -> None:
        name = "N" * (WORDMARK_FULL_MAX_CHARS + 1)

        assert _wordmark_size_class(name) == "condensed"

    def test_a_name_past_the_condensed_threshold_is_still_condensed(self) -> None:
        name = "N" * (WORDMARK_CONDENSED_MAX_CHARS + 50)

        assert _wordmark_size_class(name) == "condensed"

    def test_an_empty_name_is_full_size(self) -> None:
        assert _wordmark_size_class("") == "full"


class TestTruncateToBudget:
    def test_text_under_the_budget_is_returned_unchanged(self) -> None:
        assert _truncate_to_budget("Orbit College", max_chars=20) == "Orbit College"

    def test_text_exactly_at_the_budget_is_unchanged_with_no_ellipsis(self) -> None:
        text = "N" * 10

        assert _truncate_to_budget(text, max_chars=10) == text

    def test_text_one_character_over_the_budget_is_truncated_with_an_ellipsis(
        self,
    ) -> None:
        text = "N" * 11

        result = _truncate_to_budget(text, max_chars=10)

        assert result == "N" * 9 + "…"
        assert len(result) <= 10

    def test_the_truncated_result_never_exceeds_the_budget(self) -> None:
        text = "N" * 200

        result = _truncate_to_budget(text, max_chars=10)

        assert len(result) <= 10

    def test_three_periods_are_not_appended(self) -> None:
        text = "N" * 200

        result = _truncate_to_budget(text, max_chars=10)

        assert "..." not in result

    def test_a_cut_landing_on_a_space_does_not_leave_a_dangling_space(self) -> None:
        result = _truncate_to_budget("Alpha Beta", max_chars=7)

        assert result == "Alpha…"

    def test_an_empty_string_returns_an_empty_string(self) -> None:
        assert _truncate_to_budget("", max_chars=10) == ""

    def test_a_budget_of_one_does_not_exceed_one_character(self) -> None:
        result = _truncate_to_budget("Northside College", max_chars=1)

        assert len(result) <= 1

    def test_the_wordmark_and_footer_budgets_produce_different_lengths(self) -> None:
        name = "N" * 150

        wordmark_result = _truncate_to_budget(name, WORDMARK_CONDENSED_MAX_CHARS)
        footer_result = _truncate_to_budget(name, FOOTER_ORGANISATION_MAX_CHARS)

        assert len(wordmark_result) <= WORDMARK_CONDENSED_MAX_CHARS
        assert len(footer_result) <= FOOTER_ORGANISATION_MAX_CHARS
        assert len(wordmark_result) != len(footer_result)


class TestFooterIdentityBudgets:
    """The two footer lines against the width the margin box actually has.

    Stated symbolically rather than as literals so that retuning a budget
    against a real render cannot quietly push a line past what it fits in.
    """

    def test_the_organisation_line_fits_the_margin_box(self) -> None:
        assert FOOTER_ORGANISATION_MAX_CHARS <= FOOTER_LINE_MAX_CHARS

    def test_the_cohort_line_fits_the_margin_box(self) -> None:
        assert FOOTER_COHORT_MAX_CHARS <= FOOTER_LINE_MAX_CHARS


class TestChunkQuizColumns:
    def test_no_quizzes_still_yields_one_empty_group(self) -> None:
        assert _chunk_quiz_columns([], 10) == [[]]

    def test_fewer_quizzes_than_the_budget_yields_one_group(self) -> None:
        columns = [_a_column(f"Quiz {index}") for index in range(3)]

        assert _chunk_quiz_columns(columns, 10) == [columns]

    def test_exactly_the_budget_yields_one_group(self) -> None:
        columns = [_a_column(f"Quiz {index}") for index in range(10)]

        assert _chunk_quiz_columns(columns, 10) == [columns]

    def test_one_over_the_budget_splits_into_two_groups(self) -> None:
        columns = [_a_column(f"Quiz {index}") for index in range(11)]

        assert [len(chunk) for chunk in _chunk_quiz_columns(columns, 10)] == [10, 1]

    def test_sixteen_quizzes_at_a_budget_of_eleven_split_eleven_and_five(self) -> None:
        columns = [_a_column(f"Quiz {index}") for index in range(16)]

        assert [len(chunk) for chunk in _chunk_quiz_columns(columns, 11)] == [11, 5]

    def test_every_quiz_appears_once_and_in_column_order(self) -> None:
        columns = [_a_column(f"Quiz {index}") for index in range(16)]

        chunks = _chunk_quiz_columns(columns, 11)

        assert [column for chunk in chunks for column in chunk] == columns


class TestCompletionPercentage:
    def test_a_part_completed_course_rounds_to_whole_percent(self) -> None:
        assert _completion_percentage(1, 3) == 33

    def test_a_course_with_no_items_is_zero_rather_than_a_division_error(self) -> None:
        assert _completion_percentage(0, 0) == 0

    def test_every_item_done_is_exactly_one_hundred(self) -> None:
        assert _completion_percentage(3, 3) == 100

    def test_one_item_short_never_rounds_up_to_complete(self) -> None:
        assert _completion_percentage(199, 200) == 99

    def test_one_item_done_never_rounds_down_to_not_started(self) -> None:
        assert _completion_percentage(1, 201) == 1


class TestCompletionCounts:
    def test_the_total_counts_every_item_whether_completed_or_not(self) -> None:
        items = [a_topic(), a_quiz()]

        assert _completion_counts(items, LEARNER_ID, a_progress_index()) == (0, 2)

    def test_a_completed_topic_counts_toward_the_completed_total(self) -> None:
        topic = a_topic()
        progress = a_progress_index(
            completed_topic_ids_by_learner={LEARNER_ID: {topic.id}}
        )

        assert _completion_counts([topic], LEARNER_ID, progress) == (1, 1)

    def test_a_completed_form_counts_toward_the_completed_total(self) -> None:
        quiz = a_quiz()
        progress = a_progress_index(
            completed_form_ids_by_learner={LEARNER_ID: {quiz.id}}
        )

        assert _completion_counts([quiz], LEARNER_ID, progress) == (1, 1)

    def test_another_learners_completions_are_not_counted(self) -> None:
        topic = a_topic()
        progress = a_progress_index(
            completed_topic_ids_by_learner={OTHER_LEARNER_ID: {topic.id}}
        )

        assert _completion_counts([topic], LEARNER_ID, progress) == (0, 1)

    def test_an_empty_item_list_is_zero_of_zero(self) -> None:
        assert _completion_counts([], LEARNER_ID, a_progress_index()) == (0, 0)


class TestLatestCompletion:
    def test_the_most_recent_completion_wins(self) -> None:
        early, late = a_topic("Early"), a_topic("Late")
        progress = a_progress_index(
            topic_complete_time={
                (LEARNER_ID, early.id): JAN_1,
                (LEARNER_ID, late.id): JAN_2,
            }
        )

        assert _latest_completion([early, late], LEARNER_ID, progress) == (
            "Late",
            JAN_2,
            False,
        )

    def test_a_topic_and_a_form_compete_on_timestamp_alone(self) -> None:
        topic = a_topic("Stars")
        quiz = a_quiz("Astronomy Quiz")
        attempt = an_attempt(quiz, completed_time=JAN_1)
        progress = a_progress_index(
            topic_complete_time={(LEARNER_ID, topic.id): JAN_2},
            latest_by_learner_form={(LEARNER_ID, quiz.id): attempt},
            completed_attempts_by_learner_form={(LEARNER_ID, quiz.id): [attempt]},
        )

        assert _latest_completion([topic, quiz], LEARNER_ID, progress) == (
            "Stars",
            JAN_2,
            False,
        )

    def test_a_form_with_no_completed_attempt_is_ignored(self) -> None:
        quiz = a_quiz("Astronomy Quiz")
        started = an_attempt(quiz, completed_time=None)
        progress = a_progress_index(
            latest_by_learner_form={(LEARNER_ID, quiz.id): started}
        )

        assert _latest_completion([quiz], LEARNER_ID, progress) == (None, None, False)

    def test_a_failed_quiz_sitting_is_still_the_last_activity(self) -> None:
        """Sitting a quiz is activity whatever the verdict, so a failed sitting
        today is never read as a week of silence."""
        topic = a_topic("Stars")
        quiz = a_quiz("Astronomy Quiz", pass_percentage=50)
        failed = an_attempt(
            quiz, completed_time=JAN_2, scores={"score": 1, "max_score": 4}
        )
        progress = attempted(quiz, [failed])
        progress.topics.complete_time[(LEARNER_ID, topic.id)] = JAN_1

        assert _latest_completion([topic, quiz], LEARNER_ID, progress) == (
            "Astronomy Quiz",
            JAN_2,
            False,
        )

    def test_a_learner_with_no_completions_has_no_title_and_no_time(self) -> None:
        assert _latest_completion([a_topic()], LEARNER_ID, a_progress_index()) == (
            None,
            None,
            False,
        )


class TestLatestCompletionRetiredFlag:
    def test_the_flag_is_set_when_the_latest_item_is_retired(self) -> None:
        gone = a_topic("Gone")
        progress = a_progress_index(topic_complete_time={(LEARNER_ID, gone.id): JAN_1})

        assert _latest_completion(
            [gone], LEARNER_ID, progress, frozenset({gone.id})
        ) == ("Gone", JAN_1, True)


class TestCompletedItems:
    def test_an_uncompleted_topic_is_absent(self) -> None:
        assert _completed_items([a_topic()], LEARNER_ID, a_progress_index()) == []

    def test_a_completed_topic_is_not_marked_as_a_quiz(self) -> None:
        topic = a_topic("Stars")
        progress = a_progress_index(topic_complete_time={(LEARNER_ID, topic.id): JAN_1})

        completed = _completed_items([topic], LEARNER_ID, progress)

        assert [(item.title, item.is_quiz) for item in completed] == [("Stars", False)]

    def test_a_quiz_form_is_marked_as_a_quiz(self) -> None:
        quiz = a_quiz("Astronomy Quiz")
        progress = attempted(quiz, [an_attempt(quiz, completed_time=JAN_1)])

        completed = _completed_items([quiz], LEARNER_ID, progress)

        assert [(item.title, item.is_quiz) for item in completed] == [
            ("Astronomy Quiz", True)
        ]

    def test_a_quiz_whose_latest_sitting_failed_is_absent(self) -> None:
        quiz = a_quiz("Astronomy Quiz", pass_percentage=50)
        failed = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 1, "max_score": 4}
        )
        progress = attempted(quiz, [failed])

        assert _completed_items([quiz], LEARNER_ID, progress) == []

    def test_a_survey_form_is_not_marked_as_a_quiz(self) -> None:
        survey = a_survey("Confidence Survey")
        progress = attempted(survey, [an_attempt(survey, completed_time=JAN_1)])

        completed = _completed_items([survey], LEARNER_ID, progress)

        assert [(item.title, item.is_quiz) for item in completed] == [
            ("Confidence Survey", False)
        ]

    def test_items_are_returned_in_the_order_the_course_lists_them(self) -> None:
        first, second = a_topic("First"), a_topic("Second")
        progress = a_progress_index(
            topic_complete_time={
                (LEARNER_ID, first.id): JAN_2,
                (LEARNER_ID, second.id): JAN_1,
            }
        )

        completed = _completed_items([first, second], LEARNER_ID, progress)

        assert [item.title for item in completed] == ["First", "Second"]


class TestScoreAttempt:
    def test_an_incomplete_sitting_scores_nothing(self) -> None:
        quiz = a_quiz()

        result = score_attempt(an_attempt(quiz, completed_time=None), quiz)

        assert result.effective == ScoreSummary(None, None, None, None)
        assert result.system == ScoreSummary(None, None, None, None)

    def test_a_passing_sitting_reports_its_score_and_verdict(self) -> None:
        quiz = a_quiz(pass_percentage=50)
        attempt = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 3, "max_score": 4}
        )

        result = score_attempt(attempt, quiz)

        assert result.effective == ScoreSummary(3, 4, 75, True)
        assert result.system == result.effective
        assert result.moderated is False

    def test_a_moderated_sitting_reports_both_the_effective_and_the_system_result(
        self,
    ) -> None:
        quiz = a_quiz(pass_percentage=50)
        attempt = an_attempt(
            quiz,
            completed_time=JAN_1,
            scores={"score": 1, "max_score": 4},
            moderated_scores={"score": 3, "max_score": 4},
        )

        result = score_attempt(attempt, quiz)

        assert result.effective == ScoreSummary(3, 4, 75, True)
        assert result.system == ScoreSummary(1, 4, 25, False)
        assert result.moderated is True

    def test_a_failing_sitting_reports_a_false_verdict(self) -> None:
        quiz = a_quiz(pass_percentage=80)
        attempt = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 1, "max_score": 4}
        )

        assert score_attempt(attempt, quiz).effective == ScoreSummary(1, 4, 25, False)

    def test_a_quiz_with_no_pass_mark_has_no_verdict(self) -> None:
        quiz = a_quiz(pass_percentage=None)
        attempt = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 2, "max_score": 4}
        )

        assert score_attempt(attempt, quiz).effective == ScoreSummary(2, 4, 50, None)

    def test_a_quiz_with_no_questions_reports_no_percentage(self) -> None:
        quiz = a_quiz(pass_percentage=50)
        attempt = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 0, "max_score": 0}
        )

        assert score_attempt(attempt, quiz).effective == ScoreSummary(0, 0, None, None)


class TestQuizResultFor:
    def test_a_quiz_never_attempted_returns_none(self) -> None:
        quiz = a_quiz()

        assert (
            _quiz_result_for(LEARNER_ID, quiz, a_progress_index().forms, now=DECIDED_AT)
            is None
        )

    def test_attempts_are_numbered_from_one_in_list_order(self) -> None:
        quiz = a_quiz(pass_percentage=50)
        attempts = [
            an_attempt(quiz, completed_time=JAN_1, scores={"score": 0, "max_score": 2}),
            an_attempt(quiz, completed_time=JAN_2, scores={"score": 1, "max_score": 2}),
            an_attempt(quiz, completed_time=JAN_3, scores={"score": 2, "max_score": 2}),
        ]
        progress = attempted(quiz, attempts)

        result = _quiz_result_for(LEARNER_ID, quiz, progress.forms, now=DECIDED_AT)

        assert result is not None
        assert [attempt.attempt_number for attempt in result.attempts] == [1, 2, 3]
        assert [attempt.percentage for attempt in result.attempts] == [0, 50, 100]

    def test_the_latest_figures_agree_with_the_final_attempt(self) -> None:
        quiz = a_quiz(pass_percentage=50)
        attempts = [
            an_attempt(quiz, completed_time=JAN_1, scores={"score": 0, "max_score": 2}),
            an_attempt(quiz, completed_time=JAN_2, scores={"score": 2, "max_score": 2}),
        ]
        progress = attempted(quiz, attempts)

        result = _quiz_result_for(LEARNER_ID, quiz, progress.forms, now=DECIDED_AT)

        assert result is not None
        assert result.latest_percentage == result.attempts[-1].percentage
        assert result.passed == result.attempts[-1].passed
        assert result.completed_at == result.attempts[-1].completed_at

    def test_a_moderated_sitting_carries_its_system_figures(self) -> None:
        quiz = a_quiz(pass_percentage=60)
        sitting = an_attempt(
            quiz,
            completed_time=JAN_1,
            scores={"score": 6, "max_score": 10},
            moderated_scores={"score": 7, "max_score": 10},
        )

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, [sitting]).forms, now=DECIDED_AT
        )

        assert result is not None
        assert (result.latest_score, result.passed, result.moderated) == (7, True, True)
        assert (
            result.system_score,
            result.system_max_score,
            result.system_percentage,
            result.system_passed,
        ) == (6, 10, 60, True)
        assert result.attempts[0].moderated is True
        assert result.attempts[0].system_score == 6

    def test_an_unmoderated_sitting_is_not_flagged(self) -> None:
        quiz = a_quiz(pass_percentage=60)
        sitting = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 6, "max_score": 10}
        )

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, [sitting]).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.moderated is False
        assert result.attempts[0].moderated is False

    def test_the_attempt_count_matches_the_attempt_list(self) -> None:
        quiz = a_quiz()
        attempts = [
            an_attempt(quiz, completed_time=JAN_1, scores={"score": 1, "max_score": 1}),
            an_attempt(quiz, completed_time=JAN_2, scores={"score": 1, "max_score": 1}),
        ]

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, attempts).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.attempt_count == len(result.attempts) == 2


class TestQuizResultAttemptStatus:
    @staticmethod
    def _capped_quiz(max_attempts: int = 3) -> Form:
        quiz = a_quiz()
        quiz.max_attempts = max_attempts
        return quiz

    def test_an_attempt_limited_quiz_carries_the_used_and_left_counts(self) -> None:
        quiz = self._capped_quiz(3)
        record = CourseProgress(learner_id=LEARNER_ID)
        attempts = [
            an_attempt(quiz, completed_time=JAN_1, course_progress=record),
            an_attempt(quiz, completed_time=JAN_2, course_progress=record),
        ]

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, attempts).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.attempt_status is not None
        assert (result.attempt_status.used, result.attempt_status.left) == (2, 1)

    def test_a_quiz_that_is_not_attempt_limited_has_no_attempt_status(self) -> None:
        quiz = a_quiz()
        attempts = [an_attempt(quiz, completed_time=JAN_1, scores={"score": 0})]

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, attempts).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.attempt_status is None

    def test_a_form_placed_twice_counts_only_the_latest_sittings_placement(
        self,
    ) -> None:
        quiz = self._capped_quiz(5)
        record = CourseProgress(learner_id=LEARNER_ID)
        other_placement = uuid4()
        attempts = [
            an_attempt(
                quiz,
                completed_time=JAN_1,
                course_progress=record,
                collection_item_id=other_placement,
            ),
            an_attempt(quiz, completed_time=JAN_2, course_progress=record),
            an_attempt(quiz, completed_time=JAN_3, course_progress=record),
        ]

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, attempts).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.attempt_status is not None
        assert result.attempt_status.used == 2

    def test_a_form_placed_twice_is_out_of_attempts_when_either_placement_is(
        self,
    ) -> None:
        quiz = self._capped_quiz(2)
        record = CourseProgress(learner_id=LEARNER_ID)
        spent_placement = uuid4()
        failed = {"score": 0, "max_score": 2}
        attempts = [
            an_attempt(
                quiz,
                completed_time=day,
                scores=failed,
                course_progress=record,
                collection_item_id=spent_placement,
            )
            for day in (JAN_1, JAN_2)
        ] + [
            an_attempt(
                quiz, completed_time=JAN_3, scores=failed, course_progress=record
            )
        ]

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, attempts).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.attempt_status is not None
        assert (result.attempt_status.used, result.attempt_status.refusal) == (
            2,
            AttemptRefusal.NO_ATTEMPTS_LEFT,
        )

    def test_a_result_not_judged_has_no_attempt_status(self) -> None:
        quiz = self._capped_quiz(3)
        attempts = [an_attempt(quiz, completed_time=JAN_1)]

        result = _quiz_result_for(
            LEARNER_ID,
            quiz,
            attempted(quiz, attempts).forms,
            now=DECIDED_AT,
            judge_attempts=False,
        )

        assert result is not None
        assert result.attempt_status is None

    def test_keyed_by_learner_sittings_in_an_older_record_are_not_counted(
        self,
    ) -> None:
        quiz = self._capped_quiz(5)
        older = CourseProgress(learner_id=LEARNER_ID)
        newer = CourseProgress(learner_id=LEARNER_ID)
        forms = fold_form_progress_rows(
            [
                an_attempt(quiz, completed_time=JAN_3, course_progress=newer),
                an_attempt(quiz, completed_time=JAN_2, course_progress=older),
                an_attempt(quiz, completed_time=JAN_1, course_progress=older),
            ]
        )

        result = _quiz_result_for(LEARNER_ID, quiz, forms, now=DECIDED_AT)

        assert result is not None
        assert result.attempt_status is not None
        assert result.attempt_status.used == 1

    def test_keyed_by_course_progress_two_registrations_give_two_statuses(
        self,
    ) -> None:
        quiz = self._capped_quiz(5)
        first = CourseProgress(learner_id=LEARNER_ID)
        second = CourseProgress(learner_id=LEARNER_ID)
        forms = fold_form_progress_rows(
            [
                an_attempt(quiz, completed_time=JAN_3, course_progress=second),
                an_attempt(quiz, completed_time=JAN_2, course_progress=first),
                an_attempt(quiz, completed_time=JAN_1, course_progress=first),
            ],
            keyed_by="course_progress",
        )

        results = [
            _quiz_result_for(record.pk, quiz, forms, now=DECIDED_AT)
            for record in (first, second)
        ]

        assert [
            result.attempt_status.used if result and result.attempt_status else None
            for result in results
        ] == [2, 1]

    def test_a_latest_sitting_at_a_removed_placement_has_no_attempt_status(
        self,
    ) -> None:
        quiz = self._capped_quiz(3)
        attempts = [
            an_attempt(quiz, completed_time=JAN_1, collection_item_id=None),
        ]

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, attempts).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.attempt_status is None

    @staticmethod
    def _with_extra(
        forms: FormProgressIndex,
        record: CourseProgress,
        extra_by_placement: dict[UUID, ExtraAttempts],
    ) -> FormProgressIndex:
        return dataclasses.replace(
            forms, extra_attempts_by_course_progress={record.pk: extra_by_placement}
        )

    def test_a_placement_at_its_cap_with_an_extra_attempt_is_not_out_of_attempts(
        self,
    ) -> None:
        quiz = self._capped_quiz(2)
        record = CourseProgress(learner_id=LEARNER_ID)
        failed = {"score": 0, "max_score": 2}
        attempts = [
            an_attempt(quiz, completed_time=day, scores=failed, course_progress=record)
            for day in (JAN_1, JAN_2)
        ]
        forms = self._with_extra(
            attempted(quiz, attempts).forms, record, {PLACEMENT_ID: ExtraAttempts(1)}
        )

        result = _quiz_result_for(LEARNER_ID, quiz, forms, now=DECIDED_AT)

        assert result is not None
        assert result.attempt_status is not None
        assert (
            result.attempt_status.max_attempts,
            result.attempt_status.left,
            result.attempt_status.refusal,
        ) == (3, 1, None)

    def test_the_result_names_the_placement_its_status_was_judged_at(self) -> None:
        quiz = self._capped_quiz(3)
        attempts = [an_attempt(quiz, completed_time=JAN_1)]

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, attempts).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.collection_item_id == PLACEMENT_ID

    def test_a_form_placed_twice_is_judged_with_each_placements_own_extra_attempts(
        self,
    ) -> None:
        quiz = self._capped_quiz(2)
        record = CourseProgress(learner_id=LEARNER_ID)
        spent_placement = uuid4()
        failed = {"score": 0, "max_score": 2}
        attempts = [
            an_attempt(
                quiz,
                completed_time=day,
                scores=failed,
                course_progress=record,
                collection_item_id=spent_placement,
            )
            for day in (JAN_1, JAN_2)
        ] + [
            an_attempt(
                quiz, completed_time=JAN_3, scores=failed, course_progress=record
            )
        ]
        forms = attempted(quiz, attempts).forms

        unraised = _quiz_result_for(LEARNER_ID, quiz, forms, now=DECIDED_AT)
        raised = _quiz_result_for(
            LEARNER_ID,
            quiz,
            self._with_extra(forms, record, {PLACEMENT_ID: ExtraAttempts(2)}),
            now=DECIDED_AT,
        )
        both_raised = _quiz_result_for(
            LEARNER_ID,
            quiz,
            self._with_extra(
                forms,
                record,
                {PLACEMENT_ID: ExtraAttempts(2), spent_placement: ExtraAttempts(1)},
            ),
            now=DECIDED_AT,
        )

        assert unraised is not None
        assert raised is not None
        assert both_raised is not None
        assert unraised.collection_item_id == spent_placement
        assert raised.collection_item_id == spent_placement
        assert raised.attempt_status is not None
        assert raised.attempt_status.refusal is AttemptRefusal.NO_ATTEMPTS_LEFT
        assert both_raised.collection_item_id == PLACEMENT_ID
        assert both_raised.attempt_status is not None
        assert both_raised.attempt_status.refusal is None

    @pytest.mark.django_db
    def test_building_the_result_from_an_index_already_built_runs_no_query(
        self, django_assert_num_queries: DjangoAssertNumQueries
    ) -> None:
        quiz = self._capped_quiz(3)
        attempts = [an_attempt(quiz, completed_time=JAN_1)]
        forms = attempted(quiz, attempts).forms

        with django_assert_num_queries(0):
            _quiz_result_for(LEARNER_ID, quiz, forms, now=DECIDED_AT)


class TestQuizAttemptCompletionReason:
    @pytest.mark.django_db
    def test_a_time_expired_sitting_carries_its_reason_label(
        self, django_assert_max_num_queries
    ) -> None:
        quiz = a_quiz()
        expired = an_attempt(
            quiz,
            completed_time=JAN_1,
            scores={"score": 1, "max_score": 1},
            completion_reason=CompletionReason.TIME_EXPIRED,
        )
        progress = attempted(quiz, [expired])

        with django_assert_max_num_queries(0):
            result = _quiz_result_for(LEARNER_ID, quiz, progress.forms, now=DECIDED_AT)

        assert result is not None
        assert result.attempts[0].completion_reason == str(
            CompletionReason.TIME_EXPIRED.label
        )

    def test_a_learner_submitted_sitting_carries_its_reason_label(self) -> None:
        quiz = a_quiz()
        submitted = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 1, "max_score": 1}
        )

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, [submitted]).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.attempts[0].completion_reason == str(
            CompletionReason.LEARNER_SUBMITTED.label
        )


class TestQuizResultCountedSitting:
    def test_a_quiz_whose_only_sitting_a_restart_ended_has_no_counted_sitting(
        self,
    ) -> None:
        quiz = a_quiz()
        ended = an_attempt(
            quiz,
            completed_time=JAN_1,
            scores={"score": 0, "max_score": 2},
            completion_reason=CompletionReason.COURSE_RESTARTED,
        )

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, [ended]).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.counted_completed_at is None
        assert result.counted_passed is None
        assert FailedLatestQuizAttemptRule().evaluate(_Detail([result])) is None

    def test_a_failed_sitting_then_a_restart_ended_one_stays_flagged(self) -> None:
        quiz = a_quiz()
        failed = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 0, "max_score": 2}
        )
        ended = an_attempt(
            quiz,
            completed_time=JAN_2,
            scores={"score": 2, "max_score": 2},
            completion_reason=CompletionReason.COURSE_RESTARTED,
        )

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, [failed, ended]).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.counted_completed_at == JAN_1
        assert result.counted_passed is False
        assert FailedLatestQuizAttemptRule().evaluate(_Detail([result])) is not None

    def test_a_passed_sitting_then_a_restart_ended_one_gives_no_flag(self) -> None:
        quiz = a_quiz()
        passed = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 2, "max_score": 2}
        )
        ended = an_attempt(
            quiz,
            completed_time=JAN_2,
            scores={"score": 0, "max_score": 2},
            completion_reason=CompletionReason.COURSE_RESTARTED,
        )

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, [passed, ended]).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.counted_passed is True
        assert FailedLatestQuizAttemptRule().evaluate(_Detail([result])) is None


@dataclasses.dataclass
class _Detail:
    """Just the learner-row field the failed-quiz rule reads."""

    quiz_results: list[QuizResult]


class TestQuizAttemptDisturbance:
    @pytest.mark.django_db
    def test_a_disturbed_sitting_carries_its_kind_label_and_instant(
        self, django_assert_max_num_queries
    ) -> None:
        quiz = a_quiz()
        disturbed = an_attempt(
            quiz,
            completed_time=JAN_1,
            scores={"score": 1, "max_score": 1},
            completion_reason=CompletionReason.DISTURBED_FAIL,
            disturbance_kind=DisturbanceKind.LOGOUT,
            disturbed_at=JAN_1,
        )
        progress = attempted(quiz, [disturbed])

        with django_assert_max_num_queries(0):
            result = _quiz_result_for(LEARNER_ID, quiz, progress.forms, now=DECIDED_AT)

        assert result is not None
        assert result.attempts[0].disturbance_kind == str(DisturbanceKind.LOGOUT.label)
        assert result.attempts[0].disturbed_at == JAN_1

    def test_an_undisturbed_sitting_keeps_the_defaults(self) -> None:
        quiz = a_quiz()
        submitted = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 1, "max_score": 1}
        )

        result = _quiz_result_for(
            LEARNER_ID, quiz, attempted(quiz, [submitted]).forms, now=DECIDED_AT
        )

        assert result is not None
        assert result.attempts[0].disturbance_kind == ""
        assert result.attempts[0].disturbed_at is None


class TestFoldTopicProgressRows:
    def test_a_row_with_no_complete_time_still_marks_the_learner_active(self) -> None:
        topic = a_topic()

        index = fold_topic_progress_rows([(LEARNER_ID, topic.id, None)])

        assert index.learner_ids_seen == {LEARNER_ID}
        assert index.completed_topic_ids_by_learner.get(LEARNER_ID, set()) == set()

    def test_a_completed_topic_is_indexed_against_its_learner(self) -> None:
        topic = a_topic()

        index = fold_topic_progress_rows([(LEARNER_ID, topic.id, JAN_1)])

        assert index.completed_topic_ids_by_learner[LEARNER_ID] == {topic.id}
        assert index.complete_time[(LEARNER_ID, topic.id)] == JAN_1


class TestFoldFormProgressRows:
    """The fold's contract is that rows arrive newest-completed first.

    That ordering is the loader's responsibility and is asserted in
    test_gather_indexes.py; here the rows are simply handed over in it.
    """

    def test_the_first_row_for_a_pair_becomes_the_latest_progress(self) -> None:
        quiz = a_quiz()
        newest = an_attempt(
            quiz, completed_time=JAN_2, scores={"score": 1, "max_score": 1}
        )
        oldest = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 1, "max_score": 1}
        )

        index = fold_form_progress_rows([newest, oldest])

        assert index.latest_by_learner_form[(LEARNER_ID, quiz.id)] is newest

    def test_attempts_are_returned_oldest_first(self) -> None:
        quiz = a_quiz()
        newest = an_attempt(
            quiz, completed_time=JAN_2, scores={"score": 1, "max_score": 1}
        )
        oldest = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 1, "max_score": 1}
        )

        index = fold_form_progress_rows([newest, oldest])

        assert index.completed_attempts_by_learner_form[(LEARNER_ID, quiz.id)] == [
            oldest,
            newest,
        ]

    def test_the_completed_attempt_ids_stay_newest_first(self) -> None:
        """They drive the sat-pair walk, and so the order of a learner's wrong answers."""
        quiz = a_quiz()
        newest = an_attempt(
            quiz, completed_time=JAN_2, scores={"score": 1, "max_score": 1}
        )
        oldest = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 1, "max_score": 1}
        )

        index = fold_form_progress_rows([newest, oldest])

        assert index.completed_attempt_ids == [newest.id, oldest.id]

    def test_an_incomplete_sitting_is_not_an_attempt(self) -> None:
        quiz = a_quiz()
        done = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 1, "max_score": 1}
        )
        started = an_attempt(quiz, completed_time=None)

        index = fold_form_progress_rows([done, started])

        assert index.completed_attempts_by_learner_form[(LEARNER_ID, quiz.id)] == [done]

    def test_a_failed_latest_attempt_does_not_complete_the_form(self) -> None:
        quiz = a_quiz(pass_percentage=80)
        failed_retry = an_attempt(
            quiz, completed_time=JAN_2, scores={"score": 0, "max_score": 2}
        )
        passed_first = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 2, "max_score": 2}
        )

        index = fold_form_progress_rows([failed_retry, passed_first])

        assert index.completed_form_ids_by_learner.get(LEARNER_ID, set()) == set()

    def test_a_passed_latest_attempt_completes_the_form(self) -> None:
        quiz = a_quiz(pass_percentage=80)
        passed_retry = an_attempt(
            quiz, completed_time=JAN_2, scores={"score": 2, "max_score": 2}
        )
        failed_first = an_attempt(
            quiz, completed_time=JAN_1, scores={"score": 0, "max_score": 2}
        )

        index = fold_form_progress_rows([passed_retry, failed_first])

        assert index.completed_form_ids_by_learner[LEARNER_ID] == {quiz.id}

    def test_a_survey_is_completed_by_any_sitting(self) -> None:
        survey = a_survey()
        sitting = an_attempt(survey, completed_time=JAN_1, scores={"Confidence": 3})

        index = fold_form_progress_rows([sitting])

        assert index.completed_form_ids_by_learner[LEARNER_ID] == {survey.id}

    def test_every_sitting_resolves_to_its_learner_and_form(self) -> None:
        survey = a_survey()
        sitting = an_attempt(survey, completed_time=JAN_1, scores={"Confidence": 3})

        index = fold_form_progress_rows([sitting])

        assert index.learner_form_by_attempt_id[sitting.id] == (LEARNER_ID, survey.id)


class TestMergeProgressIndexes:
    def test_a_learner_seen_only_in_form_progress_still_counts_as_active(self) -> None:
        quiz = a_quiz()
        forms = fold_form_progress_rows([an_attempt(quiz, completed_time=None)])

        merged = merge_progress_indexes(fold_topic_progress_rows([]), forms)

        assert merged.learner_ids_with_any_progress == {LEARNER_ID}

    def test_a_learner_seen_only_in_topic_progress_still_counts_as_active(self) -> None:
        topics = fold_topic_progress_rows([(OTHER_LEARNER_ID, a_topic().id, None)])

        merged = merge_progress_indexes(topics, fold_form_progress_rows([]))

        assert merged.learner_ids_with_any_progress == {OTHER_LEARNER_ID}


class TestBuildQuestionIndex:
    def test_questions_are_numbered_from_one_within_each_form(self) -> None:
        quiz = a_quiz()
        page = a_page(quiz)
        first = a_question(quiz, text="First", order=0, page=page)
        second = a_question(quiz, text="Second", order=1, page=page)

        index = _a_question_index((first, []), (second, []))

        assert index.number_by_id[first.id] == 1
        assert index.number_by_id[second.id] == 2

    def test_numbering_restarts_for_a_second_form(self) -> None:
        first_quiz, second_quiz = a_quiz("One"), a_quiz("Two")
        first = a_question(first_quiz, text="First")
        second = a_question(second_quiz, text="Second")

        index = _a_question_index((first, []), (second, []))

        assert index.number_by_id[first.id] == 1
        assert index.number_by_id[second.id] == 1

    def test_only_options_marked_correct_reach_the_correct_texts(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz)
        options = [
            an_option(question, "Mars", correct=True),
            an_option(question, "Sun", correct=False),
            an_option(question, "Unset", correct=None),
        ]

        index = _a_question_index((question, options))

        assert index.correct_options[question.id] == [CorrectOption("Mars")]

    def test_a_retired_correct_option_is_carried_marked_retired(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz)
        gone = an_option(question, "Earth", correct=True)
        gone.retired_at = timezone.now()
        options = [an_option(question, "Mars", correct=True), gone]

        index = _a_question_index((question, options))

        assert index.correct_options[question.id] == [
            CorrectOption("Mars", retired=False),
            CorrectOption("Earth", retired=True),
        ]

    def test_questions_are_grouped_by_their_form(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz)

        index = _a_question_index((question, []))

        assert index.by_form[quiz.id] == [question]


class TestIndexDistractors:
    def test_a_row_for_an_unknown_question_is_dropped(self) -> None:
        quiz = a_quiz()
        known = a_question(quiz)
        index = _a_question_index((known, []))
        rows = [
            {
                "question_id": a_question(quiz).id,
                "id": known.id,
                "text": "Stray",
                "retired_at": None,
                "times_selected": 3,
            }
        ]

        assert index_distractors(rows, index) == {}

    def test_a_free_text_questions_row_is_dropped(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz, question_type=QuestionType.SHORT_TEXT)
        index = _a_question_index((question, []))
        rows = [
            {
                "question_id": question.id,
                "id": question.id,
                "text": "Anything",
                "retired_at": None,
                "times_selected": 2,
            }
        ]

        assert index_distractors(rows, index) == {}

    def test_rows_keep_the_most_selected_first_order_they_arrive_in(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz)
        index = _a_question_index((question, []))
        rows = [
            {
                "question_id": question.id,
                "id": question.id,
                "text": "Popular",
                "retired_at": None,
                "times_selected": 5,
            },
            {
                "question_id": question.id,
                "id": question.id,
                "text": "Rare",
                "retired_at": None,
                "times_selected": 1,
            },
        ]

        assert index_distractors(rows, index)[question.id] == [
            ("Popular", 5, False),
            ("Rare", 1, False),
        ]


class TestTallyQuizAnswers:
    def test_only_first_attempts_count_as_respondents(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz)
        first = an_attempt(quiz, completed_time=JAN_1)
        retake = an_attempt(quiz, completed_time=JAN_2)
        sat = SatQuestions(
            pairs=[(retake.id, question), (first.id, question)],
            selected_options_by_pair={},
            correctness={
                (retake.id, question.id): False,
                (first.id, question.id): False,
            },
        )

        tallies = tally_quiz_answers(sat, first_attempt_ids={first.id})

        assert dict(tallies.respondent_counts) == {question.id: 1}
        assert dict(tallies.wrong_counts_first) == {question.id: 1}

    def test_a_correct_first_attempt_is_a_respondent_but_not_a_miss(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz)
        attempt = an_attempt(quiz, completed_time=JAN_1)
        sat = SatQuestions(
            pairs=[(attempt.id, question)],
            selected_options_by_pair={},
            correctness={(attempt.id, question.id): True},
        )

        tallies = tally_quiz_answers(sat, first_attempt_ids={attempt.id})

        assert dict(tallies.respondent_counts) == {question.id: 1}
        assert dict(tallies.wrong_counts_first) == {}


class TestBuildConfusionBlock:
    def _tallies(self, *, wrong: dict, respondents: dict) -> QuizTallies:
        return QuizTallies(
            respondent_counts=respondents,
            wrong_counts_first=wrong,
        )

    def test_a_question_nobody_got_wrong_is_absent(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz)
        index = _a_question_index((question, []))

        block = build_confusion_block(
            quiz.id, index, self._tallies(wrong={}, respondents={question.id: 5}), {}
        )

        assert block.questions == []
        assert block.total == 0

    def test_questions_are_ordered_by_error_rate(self) -> None:
        quiz = a_quiz()
        page = a_page(quiz)
        mild = a_question(quiz, text="Mild", order=0, page=page)
        severe = a_question(quiz, text="Severe", order=1, page=page)
        index = _a_question_index((mild, []), (severe, []))
        tallies = self._tallies(
            wrong={mild.id: 1, severe.id: 9},
            respondents={mild.id: 10, severe.id: 10},
        )

        block = build_confusion_block(quiz.id, index, tallies, {})

        assert [question.question_text for question in block.questions] == [
            "Severe",
            "Mild",
        ]

    def test_the_percentage_is_hidden_below_the_respondent_threshold(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz)
        index = _a_question_index((question, []))
        tallies = self._tallies(wrong={question.id: 3}, respondents={question.id: 9})

        confusion = build_confusion_block(quiz.id, index, tallies, {}).questions[0]

        assert confusion.show_percentage is False
        assert confusion.wrong_percentage is None
        assert confusion.wrong_count == 3

    def test_the_percentage_is_shown_at_the_respondent_threshold(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz)
        index = _a_question_index((question, []))
        tallies = self._tallies(wrong={question.id: 5}, respondents={question.id: 10})

        confusion = build_confusion_block(quiz.id, index, tallies, {}).questions[0]

        assert confusion.show_percentage is True
        assert confusion.wrong_percentage == 50

    def test_a_free_text_question_is_never_a_confusion(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz, question_type=QuestionType.SHORT_TEXT)
        index = _a_question_index((question, []))
        tallies = self._tallies(wrong={question.id: 4}, respondents={question.id: 10})

        assert build_confusion_block(quiz.id, index, tallies, {}).questions == []

    def test_at_most_ten_questions_are_shown_but_the_total_counts_them_all(
        self,
    ) -> None:
        quiz = a_quiz()
        page = a_page(quiz)
        questions = [
            a_question(quiz, text=f"Q{index}", order=index, page=page)
            for index in range(12)
        ]
        index = _a_question_index(*((question, []) for question in questions))
        tallies = self._tallies(
            wrong={question.id: 1 for question in questions},
            respondents={question.id: 10 for question in questions},
        )

        block = build_confusion_block(quiz.id, index, tallies, {})

        assert block.shown == 10
        assert block.total == 12

    def test_a_question_carries_its_distractors(self) -> None:
        quiz = a_quiz()
        question = a_question(quiz)
        index = _a_question_index((question, []))
        tallies = self._tallies(wrong={question.id: 4}, respondents={question.id: 10})

        block = build_confusion_block(
            quiz.id, index, tallies, {question.id: [("Sun", 4, False)]}
        )

        assert block.questions[0].distractors == [("Sun", 4, False)]


class TestBuildQuizColumns:
    def test_only_quiz_strategy_forms_become_columns(self) -> None:
        items = [a_topic(), a_survey("Confidence Survey"), a_quiz("Orbit Quiz")]

        columns = _build_quiz_columns(items)

        assert [column.title for column in columns] == ["Orbit Quiz"]

    def test_columns_carry_the_forms_pass_percentage(self) -> None:
        columns = _build_quiz_columns([a_quiz("Orbit Quiz", pass_percentage=65)])

        assert columns[0].pass_percentage == 65

    def test_columns_follow_course_item_order_and_are_abbreviated(self) -> None:
        items = [a_quiz("Orbit Quiz"), a_quiz("Optics Quiz")]

        columns = _build_quiz_columns(items)

        assert [column.abbreviation for column in columns] == ["OQ", "OQ-2"]


class TestBuildLearnerRow:
    def test_the_row_reports_the_learners_completion_over_the_courses_items(
        self,
    ) -> None:
        learner = a_learner(first_name="Ada", last_name="Lovelace")
        topic, quiz = a_topic("Stars"), a_quiz("Orbit Quiz")
        progress = a_progress_index(
            completed_topic_ids_by_learner={LEARNER_ID: {topic.id}},
            topic_complete_time={(LEARNER_ID, topic.id): JAN_1},
        )

        row = _build_learner_row(
            LEARNER_ID,
            [topic, quiz],
            [],
            a_roster((LEARNER_ID, learner)),
            a_catalogue(course_items={a_quiz().id: [topic, quiz]}),
            progress,
            frozenset(),
            frozenset(),
            DECIDED_AT,
        )

        assert row.full_name == "Ada Lovelace"
        assert (row.completed_item_count, row.total_item_count) == (1, 2)
        assert row.completion_percentage == 50
        assert row.last_completed_title == "Stars"

    def test_a_quiz_the_learner_never_sat_gets_an_empty_cell(self) -> None:
        learner = a_learner()
        quiz = a_quiz("Orbit Quiz")
        column = QuizColumn(
            form_id=quiz.id, title="Orbit Quiz", abbreviation="OQ", pass_percentage=50
        )

        row = _build_learner_row(
            LEARNER_ID,
            [quiz],
            [column],
            a_roster((LEARNER_ID, learner)),
            a_catalogue(course_items={a_quiz().id: [quiz]}),
            a_progress_index(),
            frozenset(),
            frozenset(),
            DECIDED_AT,
        )

        assert row.quiz_cells == {quiz.id: None}


class TestBuildSummaryTables:
    def test_a_course_with_no_quizzes_yields_one_table_that_still_has_rows(
        self,
    ) -> None:
        rows = [_a_learner_row()]

        tables = _build_summary_tables([], rows, 10)

        assert len(tables) == 1
        assert tables[0].quizzes == []
        assert len(tables[0].rows) == 1

    def test_only_the_first_table_of_a_split_is_not_continued(self) -> None:
        columns = [_a_column(f"Quiz {index}") for index in range(16)]
        rows = [_a_learner_row(columns=columns)]

        tables = _build_summary_tables(columns, rows, 11)

        assert [table.continued for table in tables] == [False, True]

    def test_each_row_carries_one_cell_per_quiz_in_its_table(self) -> None:
        columns = [_a_column(f"Quiz {index}") for index in range(3)]
        rows = [_a_learner_row(columns=columns)]

        tables = _build_summary_tables(columns, rows, 2)

        assert [len(table.rows[0].cells) for table in tables] == [2, 1]


class TestEvaluateAtRiskFlags:
    def test_a_learner_with_no_activity_is_flagged(self) -> None:
        flags = _evaluate_at_risk_flags(_a_detail())

        assert [flag.rule_id for flag in flags] == ["no_activity"]

    def test_a_flag_carries_its_rules_label_and_severity(self) -> None:
        flag = _evaluate_at_risk_flags(_a_detail())[0]

        assert flag.label == NoRecordedActivityRule.label
        assert flag.severity == "error"
        assert flag.reason

    def test_a_flag_carries_whether_its_rules_reason_adds_information(self) -> None:
        flag = _evaluate_at_risk_flags(_a_detail())[0]

        assert flag.rule_id == "no_activity"
        assert flag.reason_adds_information is False

    def test_a_rule_that_does_not_say_keeps_its_reason(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A project's own rule, written before rules said whether their
        reason adds information, still evaluates."""

        class OlderRule:
            id = "older"
            label = "Older rule"
            severity = "warning"

            def evaluate(self, learner: LearnerDetailLike) -> str | None:
                return "A reason."

        monkeypatch.setattr("freedom_ls.reports.gather.AT_RISK_RULES", [OlderRule()])

        (flag,) = _evaluate_at_risk_flags(_a_detail())

        assert flag.reason_adds_information is True


class TestBuildAttentionList:
    def _flagged(self, completion: int) -> LearnerDetail:
        flag = AtRiskFlag(
            rule_id="no_activity", label="No activity", reason="none", severity="error"
        )
        return _a_detail(completion=completion, flags=[flag])

    def test_only_flagged_learners_are_listed(self) -> None:
        listed = _build_attention_list([self._flagged(10), _a_detail(completion=50)])

        assert listed.total == 1
        assert listed.learners[0].completion_percentage == 10

    def test_learners_are_ordered_least_complete_first(self) -> None:
        listed = _build_attention_list(
            [self._flagged(80), self._flagged(10), self._flagged(45)]
        )

        assert [learner.completion_percentage for learner in listed.learners] == [
            10,
            45,
            80,
        ]

    def test_at_most_twelve_are_shown_but_the_total_counts_them_all(self) -> None:
        listed = _build_attention_list([self._flagged(index) for index in range(15)])

        assert listed.shown == 12
        assert listed.total == 15


class TestCohortFigures:
    @staticmethod
    def _of(*completions: int) -> CohortFigures[LearnerDetail]:
        return cohort_figures([_a_detail(completion=value) for value in completions])

    def test_a_cohort_with_no_learners_reports_zeroes(self) -> None:
        figures: CohortFigures[LearnerDetail] = cohort_figures([])

        assert (
            figures.cohort_size,
            figures.median_completion,
            figures.not_started_count,
            figures.complete_count,
            figures.attention_list.total,
        ) == (0, 0, 0, 0, 0)

    def test_the_median_of_an_even_number_of_learners_is_rounded(self) -> None:
        assert self._of(10, 20, 30, 45).median_completion == 25

    def test_not_started_counts_only_zero_percent_learners(self) -> None:
        assert self._of(0, 0, 1, 100).not_started_count == 2

    def test_a_learner_with_only_a_failed_quiz_is_in_progress_not_not_started(
        self,
    ) -> None:
        figures = cohort_figures(
            [
                _a_detail(completion=0, has_any_progress=True),
                _a_detail(completion=0, has_any_progress=False),
            ]
        )

        assert figures.not_started_count == 1

    def test_complete_counts_only_fully_finished_learners(self) -> None:
        assert self._of(0, 99, 100, 100).complete_count == 2

    def test_the_size_and_attention_list_come_from_the_same_rows(self) -> None:
        flag = AtRiskFlag(
            rule_id="no_activity", label="No activity", reason="none", severity="error"
        )
        figures = cohort_figures(
            [_a_detail(completion=10, flags=[flag]), _a_detail(completion=50)]
        )

        assert figures.cohort_size == 2
        assert figures.attention_list.total == 1


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Voltage Quiz 01", "VQ01"),
        ("Hydrology Quiz 12", "HQ12"),
        ("Ratios Quiz 10", "RQ10"),
    ],
)
def test_quiz_numbers_survive_abbreviation_intact(title: str, expected: str) -> None:
    """A dropped digit would both lose the number and invite column collisions."""
    assert _abbreviate_quiz_title(title) == expected


NOW = "2026-03-01T12:00:00+00:00"


@pytest.fixture
def seeded_cohort(mock_site_context) -> Cohort:
    """Ada finished both topics yesterday, Bo one ten days ago, Cy none."""
    course = CourseFactory()
    first, second = TopicFactory(), TopicFactory()
    _attach(course, first, order=0)
    _attach(course, second, order=1)
    cohort: Cohort = CohortFactory()
    CohortCourseRegistrationFactory(cohort=cohort, course=course)
    ada = UserFactory(first_name="Ada", last_name="Able")
    bo = UserFactory(first_name="Bo", last_name="Baker")
    cy = UserFactory(first_name="Cy", last_name="Cook")
    for user in (ada, bo, cy):
        CohortMembershipFactory(cohort=cohort, learner__user=user)
    ada_record = course_progress_record(course, ada)
    bo_record = course_progress_record(course, bo)
    course_progress_record(course, cy)
    now = datetime.fromisoformat(NOW)
    yesterday = now - timedelta(days=1)
    topic_progress(ada_record, first, complete_time=yesterday)
    topic_progress(ada_record, second, complete_time=yesterday)
    topic_progress(bo_record, first, complete_time=now - timedelta(days=10))
    return cohort


@pytest.mark.django_db
class TestGatherCohortProgress:
    def test_the_cohort_figures_are_literal_for_a_seeded_cohort(
        self, seeded_cohort, mock_site_context
    ):
        with time_machine.travel(NOW, tick=False):
            data = gather_cohort_progress(str(seeded_cohort.pk), mock_site_context.pk)

        assert (
            data.cohort_size,
            data.mean_completion,
            data.median_completion,
            data.not_started_count,
            data.complete_count,
        ) == (3, 50, 50, 1, 1)

    def test_each_learner_summary_matches_the_full_gathers_learner_detail(
        self, seeded_cohort, mock_site_context
    ):
        with time_machine.travel(NOW, tick=False):
            progress = gather_cohort_progress(
                str(seeded_cohort.pk), mock_site_context.pk
            )
            report = gather_cohort_report_data(
                str(seeded_cohort.pk), mock_site_context.pk
            )

        assert progress.learners == [
            LearnerSummary(
                learner_id=detail.learner_id,
                full_name=detail.full_name,
                sort_key=detail.sort_key,
                completion_percentage=detail.completion_percentage,
                has_any_progress=detail.has_any_progress,
                last_completed_title=detail.last_completed_title,
                last_completed_at=detail.last_completed_at,
                flags=detail.flags,
            )
            for detail in report.learners
        ]

    def test_one_learners_completion_and_flags_are_literal(
        self, seeded_cohort, mock_site_context
    ):
        with time_machine.travel(NOW, tick=False):
            data = gather_cohort_progress(str(seeded_cohort.pk), mock_site_context.pk)

        bo = data.learners[1]
        assert (bo.full_name, bo.completion_percentage) == ("Bo Baker", 50)
        assert [flag.rule_id for flag in bo.flags] == ["inactive"]

    def test_the_attention_list_holds_the_flagged_learners_least_complete_first(
        self, seeded_cohort, mock_site_context
    ):
        with time_machine.travel(NOW, tick=False):
            data = gather_cohort_progress(str(seeded_cohort.pk), mock_site_context.pk)

        assert [learner.full_name for learner in data.attention_list.learners] == [
            "Cy Cook",
            "Bo Baker",
        ]

    def test_the_progress_gather_runs_fewer_queries_than_the_full_gather(
        self, mock_site_context, django_assert_max_num_queries
    ):
        cohort_id = _build_cohort_with_quiz(learner_count=3, question_count=3)

        with django_assert_max_num_queries(GATHER_QUERY_BOUND - 4):
            gather_cohort_progress(cohort_id, mock_site_context.pk)

    def test_a_removed_learner_is_not_gathered(self, seeded_cohort, mock_site_context):
        Learner.objects.filter(user__last_name="Cook").update(is_active=False)

        data = gather_cohort_progress(str(seeded_cohort.pk), mock_site_context.pk)

        assert [learner.full_name for learner in data.learners] == [
            "Ada Able",
            "Bo Baker",
        ]

    def test_the_full_gathers_cohort_size_is_the_active_count_the_header_shows(
        self, seeded_cohort, mock_site_context
    ):
        report = gather_cohort_report_data(str(seeded_cohort.pk), mock_site_context.pk)

        assert report.cohort_size == 3
        assert report.cohort_size == cohort_counts(seeded_cohort).learners


class TestBuildProgressData:
    def test_an_empty_cohort_has_no_mean(self) -> None:
        data = build_progress_data(LEARNER_ID, "Empty", JAN_1, [])

        assert (data.mean_completion, data.cohort_size, data.median_completion) == (
            None,
            0,
            0,
        )

    def test_the_status_counts_follow_the_progress_status_boundaries(self) -> None:
        summaries = [
            LearnerSummary(
                learner_id=LEARNER_ID,
                full_name="A Learner",
                sort_key=("Learner", "A"),
                completion_percentage=value,
                has_any_progress=value > 0,
                last_completed_title=None,
                last_completed_at=None,
                flags=[],
            )
            for value in (0, 1, 99, 100)
        ]

        data = build_progress_data(LEARNER_ID, "Boundaries", JAN_1, summaries)

        assert (data.not_started_count, data.complete_count) == (1, 1)


def _quiz_course(title: str = "Maths") -> tuple[Course, Topic, Form]:
    """A course holding one topic and one quiz with a 50% pass mark."""
    course: Course = CourseFactory(title=title)
    topic: Topic = TopicFactory()
    quiz: Form = FormFactory(
        title="Unit quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=50
    )
    ContentCollectionItemFactory(collection_object=course, child_object=topic, order=0)
    ContentCollectionItemFactory(collection_object=course, child_object=quiz, order=1)
    return course, topic, quiz


def _cohort_member(course: Course) -> tuple[CohortCourseRegistration, CourseProgress]:
    """A one-member cohort registered for `course`, and that member's record."""
    cohort = CohortFactory()
    registration: CohortCourseRegistration = CohortCourseRegistrationFactory(
        cohort=cohort, course=course
    )
    user = UserFactory()
    CohortMembershipFactory(cohort=cohort, learner__user=user)
    return registration, course_progress_record(course, user)


def _own_registration(
    record: CourseProgress,
) -> tuple[LearnerCourseRegistration, CourseProgress]:
    registration: LearnerCourseRegistration = LearnerCourseRegistrationFactory(
        learner=record.learner, course=record.course
    )
    own_record = ensure_course_progress_record(
        registration.learner, registration.course, registration
    )
    return registration, own_record


@pytest.mark.django_db
class TestGatherLearnerCourseDetails:
    def test_a_course_held_through_a_cohort_and_individually_gives_two_independent_entries(
        self, mock_site_context
    ) -> None:
        course, topic, _quiz = _quiz_course()
        cohort_registration, cohort_record = _cohort_member(course)
        own_registration, _own_record = _own_registration(cohort_record)
        topic_progress(cohort_record, topic, complete_time=timezone.now())

        details = gather_learner_course_details(
            cohort_record.learner,
            [cohort_registration, own_registration],
            mock_site_context.pk,
        )

        assert [
            (d.cohort_name is not None, d.completion_percentage, d.completed_item_count)
            for d in details
        ] == [(True, 50, 1), (False, 0, 0)]
        assert [d.progress_status for d in details] == [
            ProgressStatus.IN_PROGRESS,
            ProgressStatus.NOT_STARTED,
        ]

    def test_an_inactive_registration_follows_the_current_run_and_precedes_earlier_runs(
        self, mock_site_context
    ) -> None:
        course, _topic, _quiz = _quiz_course()
        cohort_registration, cohort_record = _cohort_member(course)
        inactive = LearnerCourseRegistration.objects.get(
            pk=LearnerCourseRegistrationFactory(
                learner=cohort_record.learner, course=course, is_active=False
            ).pk
        )

        details = gather_learner_course_details(
            cohort_record.learner,
            [cohort_registration],
            mock_site_context.pk,
            (),
            [inactive],
        )

        assert [d.registration_id for d in details] == [
            cohort_registration.pk,
            inactive.pk,
        ]
        assert [d.is_active for d in details] == [True, False]
        assert [d.run.is_current for d in details] == [True, False]

    def test_an_inactive_registration_alone_is_not_a_course_with_several_runs(
        self, mock_site_context
    ) -> None:
        inactive = LearnerCourseRegistration.objects.get(
            pk=LearnerCourseRegistrationFactory(is_active=False).pk
        )

        (detail,) = gather_learner_course_details(
            inactive.learner, [], mock_site_context.pk, (), [inactive]
        )

        assert detail.run.course_has_several_runs is False
        assert detail.run.closed_at is None
        assert detail.course_progress_id is None

    def test_an_inactive_registration_reads_the_record_it_last_held(
        self, mock_site_context
    ) -> None:
        record = CourseProgressFactory()
        registration = LearnerCourseRegistration.objects.get(
            pk=record.learner_registration_id
        )
        registration.is_active = False
        registration.save(update_fields=["is_active"])

        (detail,) = gather_learner_course_details(
            record.learner,
            [],
            mock_site_context.pk,
            (),
            [registration],
        )

        assert detail.course_progress_id == record.pk

    def test_flags_and_completion_equal_the_cohort_gathers_for_that_learner(
        self, mock_site_context
    ) -> None:
        course, topic, quiz = _quiz_course()
        registration, record = _cohort_member(course)
        topic_progress(record, topic, complete_time=timezone.now())
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 2},
        )

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        (cohort_summary,) = gather_cohort_progress(
            str(registration.cohort_id), mock_site_context.pk
        ).attention_list.learners
        assert detail.completion_percentage == 50
        assert [flag.rule_id for flag in detail.flags] == ["failed_latest_quiz"]
        assert cohort_summary.completion_percentage == detail.completion_percentage
        assert cohort_summary.flags == detail.flags

    def test_a_spent_quiz_flags_no_attempts_left_beside_the_failed_quiz_flag(
        self, mock_site_context
    ) -> None:
        course, topic, quiz = _quiz_course()
        Form.objects.filter(pk=quiz.pk).update(max_attempts=1)
        registration, record = _cohort_member(course)
        topic_progress(record, topic, complete_time=timezone.now())
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 2},
        )

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert [flag.rule_id for flag in detail.flags] == [
            "failed_latest_quiz",
            "no_attempts_left",
        ]

    def test_a_registration_with_no_record_is_not_started_with_only_the_no_activity_flag(
        self, mock_site_context
    ) -> None:
        course, _topic, _quiz = _quiz_course()
        learner = LearnerFactory()
        registration: LearnerCourseRegistration = LearnerCourseRegistrationFactory(
            learner=learner, course=course
        )
        CourseProgress.objects.filter(learner=learner).delete()

        (detail,) = gather_learner_course_details(
            learner, [registration], mock_site_context.pk
        )

        assert (
            detail.completion_percentage,
            detail.total_item_count,
            detail.progress_status,
            [flag.rule_id for flag in detail.flags],
        ) == (0, 2, ProgressStatus.NOT_STARTED, ["no_activity"])

    def test_every_attempt_is_listed_with_the_pass_mark(
        self, mock_site_context
    ) -> None:
        course, _topic, quiz = _quiz_course()
        registration, record = _cohort_member(course)
        first = timezone.now() - timedelta(days=1)
        form_progress(
            record, quiz, completed_time=first, scores={"score": 0, "max_score": 2}
        )
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 2, "max_score": 2},
        )

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        (result,) = detail.quiz_results
        assert result.pass_percentage == 50
        assert [
            (a.attempt_number, a.percentage, a.passed) for a in result.attempts
        ] == [
            (1, 0, False),
            (2, 100, True),
        ]

    def test_the_best_percentage_is_the_highest_of_the_attempts_not_the_latest(
        self, mock_site_context: Site
    ) -> None:
        course, _topic, quiz = _quiz_course()
        registration, record = _cohort_member(course)
        form_progress(
            record,
            quiz,
            completed_time=timezone.now() - timedelta(days=1),
            scores={"score": 2, "max_score": 2},
        )
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 1, "max_score": 2},
        )

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        (result,) = detail.quiz_results
        assert (result.best_percentage, result.latest_percentage) == (100, 50)

    def test_a_detail_counts_the_quizzes_passed_of_those_with_a_pass_mark(
        self, mock_site_context: Site
    ) -> None:
        course, _topic, quiz = _quiz_course()
        registration, record = _cohort_member(course)
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 2, "max_score": 2},
        )

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert (detail.passed_quiz_count, detail.passable_quiz_count) == (1, 1)

    def test_a_quiz_whose_latest_attempt_failed_is_not_counted_as_passed(
        self, mock_site_context: Site
    ) -> None:
        course, _topic, quiz = _quiz_course()
        registration, record = _cohort_member(course)
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 2},
        )

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert (detail.passed_quiz_count, detail.passable_quiz_count) == (0, 1)

    def test_a_detail_whose_only_activity_is_a_failed_quiz_has_reportable_activity(
        self, mock_site_context: Site
    ) -> None:
        course, _topic, quiz = _quiz_course()
        registration, record = _cohort_member(course)
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 2},
        )

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert detail.has_reportable_activity is True

    def test_a_detail_with_nothing_completed_has_no_reportable_activity(
        self, mock_site_context: Site
    ) -> None:
        course, _topic, _quiz = _quiz_course()
        registration, record = _cohort_member(course)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert detail.has_reportable_activity is False

    def test_a_detail_names_its_course_progress_record(
        self, mock_site_context: Site
    ) -> None:
        course, _topic, _quiz = _quiz_course()
        registration, record = _cohort_member(course)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert detail.course_progress_id == record.pk

    def test_a_detail_with_no_course_progress_record_names_none(
        self, mock_site_context: Site
    ) -> None:
        course, _topic, _quiz = _quiz_course()
        learner = LearnerFactory()
        registration: LearnerCourseRegistration = LearnerCourseRegistrationFactory(
            learner=learner, course=course
        )
        CourseProgress.objects.filter(learner=learner).delete()

        (detail,) = gather_learner_course_details(
            learner, [registration], mock_site_context.pk
        )

        assert detail.course_progress_id is None

    def test_each_attempt_carries_its_sittings_pk(
        self, mock_site_context: Site
    ) -> None:
        course, _topic, quiz = _quiz_course()
        registration, record = _cohort_member(course)
        sitting = form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 2, "max_score": 2},
        )

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        (result,) = detail.quiz_results
        assert [a.form_progress_id for a in result.attempts] == [sitting.pk]

    def test_the_query_count_does_not_grow_with_attempts_or_registrations(
        self, mock_site_context, django_assert_max_num_queries
    ) -> None:
        course, _topic, quiz = _quiz_course()
        cohort_registration, record = _cohort_member(course)
        learner = record.learner

        def attempts(count: int) -> None:
            for _ in range(count):
                form_progress(
                    record,
                    quiz,
                    completed_time=timezone.now(),
                    scores={"score": 1, "max_score": 2},
                )

        attempts(1)
        with django_assert_max_num_queries(DETAIL_QUERY_BOUND):
            gather_learner_course_details(
                learner, [cohort_registration], mock_site_context.pk
            )
        attempts(2)
        own_registration, _own_record = _own_registration(record)
        with django_assert_max_num_queries(DETAIL_QUERY_BOUND):
            gather_learner_course_details(
                learner, [cohort_registration, own_registration], mock_site_context.pk
            )


@pytest.mark.django_db
class TestCoursesTabAttemptNumbers:
    def test_the_courses_tab_rows_are_numbered_one_two_three(
        self, mock_site_context: Site
    ) -> None:
        course, _topic, quiz = _quiz_course()
        registration, record = _cohort_member(course)
        now = timezone.now()
        for days in (3, 2, 1):
            form_progress(record, quiz, completed_time=now - timedelta(days=days))
        form_progress(record, quiz, completed_time=None)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        (result,) = detail.quiz_results
        assert [a.attempt_number for a in result.attempts] == [1, 2, 3]


def _course_with_a_topic_and_quiz_each_to_retire() -> tuple[
    Course, Topic, Topic, Form, Form
]:
    """A course of a live topic, a "gone" topic, a live quiz and a "gone" quiz.

    Nothing is retired yet: progress can only be recorded against content that is
    still placed, so a test retires the two "gone" items once it has recorded any.
    """
    course: Course = CourseFactory()
    live_topic: Topic = TopicFactory(title="Live Topic")
    gone_topic: Topic = TopicFactory(title="Gone Topic")
    live_quiz: Form = FormFactory(title="Live Quiz", strategy=FormStrategy.QUIZ)
    gone_quiz: Form = FormFactory(title="Gone Quiz", strategy=FormStrategy.QUIZ)
    for order, child in enumerate([live_topic, gone_topic, live_quiz, gone_quiz]):
        _attach(course, child, order=order)
    return course, live_topic, gone_topic, live_quiz, gone_quiz


@pytest.mark.django_db
class TestRetiredContentInTheReport:
    def test_a_retired_quiz_stays_as_a_column_flagged_retired(
        self, mock_site_context: Site
    ) -> None:
        course, _topic, _gone_topic, _live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        retired(gone_quiz)
        cohort, _record = _one_learner_cohort(course)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert [(q.title, q.retired) for q in data.courses[0].quizzes] == [
            ("Live Quiz", False),
            ("Gone Quiz", True),
        ]

    def test_a_retired_course_section_is_flagged_retired(
        self, mock_site_context: Site
    ) -> None:
        course, *_ = _course_with_a_topic_and_quiz_each_to_retire()
        cohort, _record = _one_learner_cohort(course)
        retired(course)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert [section.retired for section in data.courses] == [True]

    def test_a_retired_course_section_carries_the_time_it_was_retired(
        self, mock_site_context: Site
    ) -> None:
        course, *_ = _course_with_a_topic_and_quiz_each_to_retire()
        cohort, _record = _one_learner_cohort(course)
        retire(course, at=datetime(2026, 12, 8, 10, 0, tzinfo=UTC))

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert [section.retired_at for section in data.courses] == [
            datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
        ]

    def test_a_live_course_section_carries_no_retirement_time(
        self, mock_site_context: Site
    ) -> None:
        course, *_ = _course_with_a_topic_and_quiz_each_to_retire()
        cohort, _record = _one_learner_cohort(course)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert [section.retired_at for section in data.courses] == [None]

    def test_a_retired_course_counts_a_learner_over_the_items_retired_with_it(
        self, mock_site_context: Site
    ) -> None:
        course, live_topic, gone_topic, live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        cohort, record = _one_learner_cohort(course)
        topic_progress(record, live_topic, complete_time=timezone.now())
        topic_progress(record, gone_topic, complete_time=timezone.now())
        saved_at = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
        for content in (gone_topic, live_quiz, gone_quiz, course):
            retire(content, at=saved_at)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        row = data.courses[0].learner_rows[0]
        assert (row.completed_item_count, row.total_item_count) == (2, 4)

    def test_a_retired_course_section_counts_the_items_retired_with_it(
        self, mock_site_context: Site
    ) -> None:
        course, _live_topic, gone_topic, live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        cohort, _record = _one_learner_cohort(course)
        saved_at = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
        for content in (gone_topic, live_quiz, gone_quiz, course):
            retire(content, at=saved_at)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.courses[0].item_count == 4

    def test_a_learner_with_work_on_a_retired_course_reads_in_progress(
        self, mock_site_context: Site
    ) -> None:
        course, live_topic, gone_topic, live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        cohort, record = _one_learner_cohort(course)
        topic_progress(record, live_topic, complete_time=timezone.now())
        topic_progress(record, gone_topic, complete_time=timezone.now())
        saved_at = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
        for content in (gone_topic, live_quiz, gone_quiz, course):
            retire(content, at=saved_at)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        row = data.courses[0].learner_rows[0]
        assert row.completion_percentage == 50
        assert (
            progress_status(row.completion_percentage, row.has_any_progress)
            is ProgressStatus.IN_PROGRESS
        )

    def test_an_item_retired_before_its_course_stays_out_of_the_retired_course_counts(
        self, mock_site_context: Site
    ) -> None:
        course, live_topic, gone_topic, live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        cohort, record = _one_learner_cohort(course)
        topic_progress(record, live_topic, complete_time=timezone.now())
        topic_progress(record, gone_topic, complete_time=timezone.now())
        retire(gone_topic, at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC))
        later = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
        for content in (live_quiz, gone_quiz, course):
            retire(content, at=later)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        section = data.courses[0]
        assert section.item_count == 3
        row = section.learner_rows[0]
        assert (row.completed_item_count, row.total_item_count) == (1, 3)

    def test_an_item_under_a_part_retired_before_its_course_stays_out_of_the_counts(
        self, mock_site_context: Site
    ) -> None:
        course: Course = CourseFactory()
        first: Topic = TopicFactory()
        in_part: Topic = TopicFactory()
        third: Topic = TopicFactory()
        fourth: Topic = TopicFactory()
        part: CoursePart = CoursePartFactory()
        _attach(course, first, order=0)
        _attach(course, part, order=1)
        _attach(part, in_part, order=0)
        _attach(course, third, order=2)
        _attach(course, fourth, order=3)
        cohort, record = _one_learner_cohort(course)
        topic_progress(record, first, complete_time=timezone.now())
        topic_progress(record, in_part, complete_time=timezone.now())
        topic_progress(record, third, complete_time=timezone.now())
        retire(part, at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC))
        retire(course, at=datetime(2026, 12, 8, 10, 0, tzinfo=UTC))

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        section = data.courses[0]
        assert section.item_count == 3
        row = section.learner_rows[0]
        assert (row.completed_item_count, row.total_item_count) == (2, 3)

    def test_a_learner_with_no_progress_on_a_retired_course_reads_not_started_of_all_items(
        self, mock_site_context: Site
    ) -> None:
        course, _live_topic, gone_topic, live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        cohort, _record = _one_learner_cohort(course)
        saved_at = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
        for content in (gone_topic, live_quiz, gone_quiz, course):
            retire(content, at=saved_at)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        row = data.courses[0].learner_rows[0]
        assert (row.completed_item_count, row.total_item_count) == (0, 4)
        assert (
            progress_status(row.completion_percentage, row.has_any_progress)
            is ProgressStatus.NOT_STARTED
        )

    def test_a_live_course_with_a_retired_topic_leaves_it_out_of_both_numbers(
        self, mock_site_context: Site
    ) -> None:
        course, live_topic, gone_topic, _live_quiz, _gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        cohort, record = _one_learner_cohort(course)
        topic_progress(record, live_topic, complete_time=timezone.now())
        topic_progress(record, gone_topic, complete_time=timezone.now())
        retired(gone_topic)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        section = data.courses[0]
        assert section.item_count == 3
        row = section.learner_rows[0]
        assert (row.completed_item_count, row.total_item_count) == (1, 3)

    def test_a_retired_course_detail_counts_a_learner_over_the_items_retired_with_it(
        self, mock_site_context: Site
    ) -> None:
        course, live_topic, gone_topic, live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        registration, record = _cohort_member(course)
        topic_progress(record, live_topic, complete_time=timezone.now())
        topic_progress(record, gone_topic, complete_time=timezone.now())
        saved_at = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
        for content in (gone_topic, live_quiz, gone_quiz, course):
            retire(content, at=saved_at)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert (detail.completed_item_count, detail.total_item_count) == (2, 4)

    def test_a_retired_course_detail_with_no_progress_record_reads_nothing_of_all_items(
        self, mock_site_context: Site
    ) -> None:
        course, _live_topic, gone_topic, live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        learner = LearnerFactory()
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort, learner=learner)
        registration: CohortCourseRegistration = CohortCourseRegistrationFactory(
            cohort=cohort, course=course
        )
        saved_at = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
        for content in (gone_topic, live_quiz, gone_quiz, course):
            retire(content, at=saved_at)

        (detail,) = gather_learner_course_details(
            learner, [registration], mock_site_context.pk
        )

        assert (detail.completed_item_count, detail.total_item_count) == (0, 4)

    def test_a_retired_course_detail_raises_no_flags_for_progress_that_flags_while_live(
        self, mock_site_context: Site
    ) -> None:
        course, live_topic, gone_topic, live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        registration, record = _cohort_member(course)
        long_ago = timezone.now() - timedelta(days=30)
        topic_progress(record, live_topic, complete_time=long_ago)
        (live_detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )
        for content in (gone_topic, live_quiz, gone_quiz, course):
            retire(content)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert [flag.rule_id for flag in live_detail.flags] == ["inactive"]
        assert detail.flags == []

    def test_a_live_course_with_a_retired_topic_gives_the_same_detail_counts_and_flags(
        self, mock_site_context: Site
    ) -> None:
        course, live_topic, gone_topic, _live_quiz, _gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        registration, record = _cohort_member(course)
        long_ago = timezone.now() - timedelta(days=30)
        topic_progress(record, live_topic, complete_time=long_ago)
        topic_progress(record, gone_topic, complete_time=long_ago)
        retired(gone_topic)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert (detail.completed_item_count, detail.total_item_count) == (1, 3)
        assert [flag.rule_id for flag in detail.flags] == ["inactive"]

    def test_a_retired_quiz_column_still_shows_the_recorded_result(
        self, mock_site_context: Site
    ) -> None:
        course, _live_topic, _gone_topic, _live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        cohort, record = _one_learner_cohort(course)
        form_progress(
            record,
            gone_quiz,
            completed_time=timezone.now(),
            scores={"score": 1, "max_score": 2},
        )
        retired(gone_quiz)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        result = data.courses[0].learner_rows[0].quiz_cells[gone_quiz.id]
        assert result is not None
        assert (result.latest_score, result.latest_max_score) == (1, 2)

    def test_a_spent_quiz_since_retired_raises_no_no_attempts_left_flag(
        self, mock_site_context: Site
    ) -> None:
        course, _live_topic, _gone_topic, _live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        Form.objects.filter(pk=gone_quiz.pk).update(
            max_attempts=1, quiz_pass_percentage=50
        )
        gone_quiz.refresh_from_db()
        cohort, record = _one_learner_cohort(course)
        form_progress(
            record,
            gone_quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 2},
        )
        retired(gone_quiz)
        registration = CohortCourseRegistration.objects.get(cohort=cohort)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)
        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert "no_attempts_left" not in [f.rule_id for f in data.learners[0].flags]
        assert "no_attempts_left" not in [f.rule_id for f in detail.flags]

    def test_a_retired_topic_and_quiz_are_out_of_the_completion_denominator(
        self, mock_site_context: Site
    ) -> None:
        course, live_topic, gone_topic, _live_quiz, gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        cohort, record = _one_learner_cohort(course)
        topic_progress(record, live_topic, complete_time=timezone.now())
        topic_progress(record, gone_topic, complete_time=timezone.now())
        form_progress(
            record,
            gone_quiz,
            completed_time=timezone.now(),
            scores={"score": 1, "max_score": 1},
        )
        retired(gone_topic)
        retired(gone_quiz)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        row = data.courses[0].learner_rows[0]
        assert (row.completed_item_count, row.total_item_count) == (1, 2)
        assert row.completion_percentage == 50
        detail = data.learners[0]
        assert (detail.completed_item_count, detail.total_item_count) == (1, 2)

    def test_a_retired_topic_a_learner_completed_is_still_listed_and_marked_retired(
        self, mock_site_context: Site
    ) -> None:
        """Items completed kept only live items, hiding progress recorded on a topic
        later retired, and the last-completed name carried no retired mark."""
        course, live_topic, gone_topic, _live_quiz, _gone_quiz = (
            _course_with_a_topic_and_quiz_each_to_retire()
        )
        cohort, record = _one_learner_cohort(course)
        now = timezone.now()
        topic_progress(record, live_topic, complete_time=now - timedelta(days=2))
        topic_progress(record, gone_topic, complete_time=now - timedelta(days=1))
        retired(gone_topic)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        detail = data.learners[0]
        assert [(i.title, i.retired) for i in detail.completed_items] == [
            ("Live Topic", False),
            ("Gone Topic", True),
        ]
        row = data.courses[0].learner_rows[0]
        assert (row.last_completed_title, row.last_completed_retired) == (
            "Gone Topic",
            True,
        )
        assert (row.completed_item_count, row.total_item_count) == (1, 3)
        summary_row = data.courses[0].summary_tables[0].rows[0]
        assert summary_row.last_completed_retired is True

    def test_content_under_a_retired_part_is_flagged_retired_and_out_of_the_completion_denominator(
        self, mock_site_context: Site
    ) -> None:
        course: Course = CourseFactory()
        live_topic: Topic = TopicFactory(title="Live Topic")
        part = retired(CoursePartFactory())
        topic_in_part: Topic = TopicFactory(title="Part Topic")
        quiz_in_part: Form = FormFactory(title="Part Quiz", strategy=FormStrategy.QUIZ)
        _attach(course, live_topic, order=0)
        _attach(course, part, order=1)
        _attach(part, topic_in_part, order=0)
        _attach(part, quiz_in_part, order=1)
        cohort, record = _one_learner_cohort(course)
        topic_progress(record, live_topic, complete_time=timezone.now())

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        row = data.courses[0].learner_rows[0]
        assert (row.completed_item_count, row.total_item_count) == (1, 1)
        assert row.completion_percentage == 100
        assert [(q.title, q.retired) for q in data.courses[0].quizzes] == [
            ("Part Quiz", True)
        ]

    def test_an_item_under_a_retired_part_in_one_course_still_counts_where_it_is_live(
        self, mock_site_context: Site
    ) -> None:
        shared_topic: Topic = TopicFactory(title="Shared Topic")
        shared_quiz: Form = FormFactory(title="Shared Quiz", strategy=FormStrategy.QUIZ)
        gone_in: Course = CourseFactory(title="A")
        part = retired(CoursePartFactory())
        _attach(gone_in, part, order=0)
        _attach(part, shared_topic, order=0)
        _attach(part, shared_quiz, order=1)
        live_in: Course = CourseFactory(title="B")
        _attach(live_in, shared_topic, order=0)
        _attach(live_in, shared_quiz, order=1)
        cohort, record = _one_learner_cohort(live_in)
        CohortCourseRegistrationFactory(cohort=cohort, course=gone_in)
        topic_progress(record, shared_topic, complete_time=timezone.now())

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        sections = {section.title: section for section in data.courses}
        live_row = sections["B"].learner_rows[0]
        assert sections["B"].item_count == 2
        assert (live_row.completed_item_count, live_row.total_item_count) == (1, 2)
        assert [q.retired for q in sections["B"].quizzes] == [False]
        assert sections["A"].item_count == 0
        assert [q.retired for q in sections["A"].quizzes] == [True]

    def test_a_retired_question_is_flagged_in_the_cohort_confusions(
        self, mock_site_context: Site
    ) -> None:
        cohort, record, quiz, questions = _cohort_with_two_question_quiz()
        (gone, _), _ = questions
        retired(gone)
        attempt = form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 2},
        )
        QuestionAnswerFactory(
            form_progress=attempt, question=gone
        ).selected_options.add(gone.options.get(text="Wrong"))

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        confusions = data.courses[0].confusions_by_quiz[quiz.id].questions
        assert {c.question_text: c.question_retired for c in confusions} == {
            "Question 1?": True,
            "Question 2?": False,
        }

    def test_a_chosen_retired_option_is_flagged_in_the_cohort_confusions(
        self, mock_site_context: Site
    ) -> None:
        """The confusions table used to list a retired option like a live one."""
        cohort, record, quiz, questions = _cohort_with_two_question_quiz()
        (question, _), _ = questions
        old = QuestionOptionFactory(
            question=question, text="Old distractor", correct=False, order=2
        )
        retired(old)
        attempt = form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 2},
        )
        answer = QuestionAnswerFactory(form_progress=attempt, question=question)
        answer.selected_options.add(old, question.options.get(text="Wrong"))

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        (confusion,) = [
            c
            for c in data.courses[0].confusions_by_quiz[quiz.id].questions
            if c.question_text == "Question 1?"
        ]
        assert sorted(confusion.distractors) == [
            ("Old distractor", 1, True),
            ("Wrong", 1, False),
        ]

    def test_a_live_option_sharing_a_retired_options_text_is_not_flagged(
        self, mock_site_context: Site
    ) -> None:
        cohort, record, quiz, questions = _cohort_with_two_question_quiz()
        (question, _), _ = questions
        live = question.options.get(text="Wrong")
        old = QuestionOptionFactory(
            question=question, text="Wrong", correct=False, order=2
        )
        retired(old)
        attempt = form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 2},
        )
        answer = QuestionAnswerFactory(form_progress=attempt, question=question)
        answer.selected_options.add(old, live)

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        (confusion,) = [
            c
            for c in data.courses[0].confusions_by_quiz[quiz.id].questions
            if c.question_text == "Question 1?"
        ]
        assert sorted(confusion.distractors) == [
            ("Wrong", 1, False),
            ("Wrong", 1, True),
        ]


class TestCompletionFiguresSkipRetiredItems:
    def test_a_retired_item_is_in_neither_completed_nor_total(self) -> None:
        live, gone = a_topic(), a_topic()
        progress = a_progress_index(
            completed_topic_ids_by_learner={LEARNER_ID: {live.id, gone.id}}
        )

        counts = _completion_counts(
            [live, gone], LEARNER_ID, progress, frozenset({gone.id})
        )

        assert counts == (1, 1)

    def test_a_completed_retired_item_is_listed_as_completed_and_marked_retired(
        self,
    ) -> None:
        gone = a_topic("Gone")
        progress = a_progress_index(topic_complete_time={(LEARNER_ID, gone.id): JAN_1})

        completed = _completed_items([gone], LEARNER_ID, progress, frozenset({gone.id}))

        assert [(item.title, item.retired) for item in completed] == [("Gone", True)]


def _learners_as_the_table_loads_them(learners: list[Learner]) -> list[Learner]:
    """The learners with the relations the learners table prefetches."""
    return list(
        Learner.objects.filter(pk__in=[learner.pk for learner in learners])
        .prefetch_related(
            Prefetch(
                "learnercourseregistration_set",
                queryset=LearnerCourseRegistration.objects.filter(
                    is_active=True
                ).select_related("course"),
            ),
            "cohortmembership_set__cohort",
            Prefetch(
                "cohortmembership_set__cohort__course_registrations",
                queryset=CohortCourseRegistration.objects.filter(
                    is_active=True
                ).select_related("course"),
            ),
            "course_progress_records",
        )
        .order_by("pk")
    )


@pytest.mark.django_db
class TestGatherCourseDetailsForLearners:
    def test_each_learner_has_one_detail_per_registration(
        self, mock_site_context: Site
    ) -> None:
        course, _topic, _quiz = _quiz_course()
        cohort_registration, cohort_record = _cohort_member(course)
        own_registration, _own_record = _own_registration(cohort_record)
        other_course: Course = CourseFactory(title="Physics")
        ContentCollectionItemFactory(
            collection_object=other_course, child_object=TopicFactory(), order=0
        )
        other_registration, other_record = _cohort_member(other_course)

        details = gather_course_details_for_learners(
            _learners_as_the_table_loads_them(
                [cohort_record.learner, other_record.learner]
            ),
            mock_site_context.pk,
        )

        assert {
            learner_id: [d.course_title for d in entries]
            for learner_id, entries in details.items()
        } == {
            cohort_record.learner.pk: ["Maths", "Maths"],
            other_record.learner.pk: ["Physics"],
        }
        assert own_registration.learner_id == cohort_record.learner.pk
        assert cohort_registration.course_id == course.pk
        assert other_registration.course_id == other_course.pk

    def test_a_course_held_through_a_cohort_and_individually_reads_each_registrations_own_record(
        self, mock_site_context: Site
    ) -> None:
        course, topic, _quiz = _quiz_course()
        _cohort_registration, cohort_record = _cohort_member(course)
        _own_registration(cohort_record)
        topic_progress(cohort_record, topic, complete_time=timezone.now())

        details = gather_course_details_for_learners(
            _learners_as_the_table_loads_them([cohort_record.learner]),
            mock_site_context.pk,
        )

        entries = details[cohort_record.learner.pk]
        assert sorted(
            (d.cohort_name is not None, d.completion_percentage) for d in entries
        ) == [(False, 0), (True, 50)]


@pytest.mark.django_db
class TestEarlierRunsInLearnerCourseDetails:
    def _details(self, cohort: bool) -> list[LearnerCourseDetail]:
        earlier = earlier_run_record(cohort=cohort)
        learner = earlier.learner
        current = [
            entry.registration
            for entry in registrations_with_progress_for_learner(learner)
        ]
        past = [entry.registration for entry in earlier_runs_for_learner(learner)]
        return gather_learner_course_details(learner, current, learner.site_id, past)

    @pytest.mark.parametrize("cohort", [False, True])
    def test_the_current_run_comes_first_and_the_earlier_run_after_it(
        self, mock_site_context: Site, cohort: bool
    ) -> None:
        current, earlier = self._details(cohort)

        assert (current.run.is_current, current.run.number) == (True, 2)
        assert (earlier.run.is_current, earlier.run.number) == (False, 1)

    @pytest.mark.parametrize("cohort", [False, True])
    def test_an_earlier_run_closes_when_the_restart_registration_was_made(
        self, mock_site_context: Site, cohort: bool
    ) -> None:
        current, earlier = self._details(cohort)

        assert current.run.closed_at is None
        assert earlier.run.closed_at is not None
        assert earlier.run.closed_at >= earlier.run.started_at
        assert abs(earlier.run.closed_at - current.run.started_at) < timedelta(
            seconds=5
        )

    def test_a_cohort_run_keeps_its_closed_date_after_the_restart_registration_is_deactivated(
        self, mock_site_context: Site
    ) -> None:
        """A cohort run showed no closed date once the restart registration
        that closed it was deactivated, though the run still counted as closed."""
        earlier = earlier_run_record(cohort=True)
        learner = earlier.learner
        restart = LearnerCourseRegistration.objects.get(
            learner=learner, previous_cohort_registration__isnull=False
        )
        LearnerCourseRegistration.objects.filter(pk=restart.pk).update(is_active=False)
        current = [
            entry.registration
            for entry in registrations_with_progress_for_learner(learner)
        ]
        past = [entry.registration for entry in earlier_runs_for_learner(learner)]

        details = gather_learner_course_details(learner, current, learner.site_id, past)

        (earlier_detail,) = [d for d in details if not d.run.is_current]
        assert earlier_detail.run.closed_at == restart.registered_at

    @pytest.mark.parametrize("cohort", [False, True])
    def test_an_earlier_runs_quiz_result_has_no_attempt_status(
        self, mock_site_context: Site, cohort: bool
    ) -> None:
        course, _topic, quiz = _quiz_course()
        Form.objects.filter(pk=quiz.pk).update(max_attempts=1)
        quiz.refresh_from_db()
        earlier = earlier_run_record(cohort=cohort, course=course)
        form_progress(
            earlier,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 2},
        )
        learner = earlier.learner
        current = [
            entry.registration
            for entry in registrations_with_progress_for_learner(learner)
        ]
        past = [entry.registration for entry in earlier_runs_for_learner(learner)]

        details = gather_learner_course_details(learner, current, learner.site_id, past)

        (earlier_detail,) = [d for d in details if not d.run.is_current]
        (result,) = earlier_detail.quiz_results
        assert result.attempt_status is None
        assert "no_attempts_left" not in [f.rule_id for f in earlier_detail.flags]

    def test_the_run_labels_say_how_each_run_started(
        self, mock_site_context: Site
    ) -> None:
        current, earlier = self._details(False)

        assert (current.run.start_reason, current.run.restart_reason) == (
            "restarted",
            "Fresh start",
        )
        assert (earlier.run.start_reason, earlier.run.restart_reason) == (
            "registered",
            "",
        )
        assert current.run.course_has_several_runs is True

    def test_a_course_with_one_run_is_not_marked_as_having_several(
        self, mock_site_context: Site
    ) -> None:
        registration: LearnerCourseRegistration = LearnerCourseRegistrationFactory()

        (detail,) = gather_learner_course_details(
            registration.learner, [registration], registration.site_id
        )

        assert detail.run.course_has_several_runs is False
        assert detail.run.number == 1

    def test_a_course_held_individually_and_through_a_cohort_has_one_run_each(
        self, mock_site_context: Site
    ) -> None:
        individual: LearnerCourseRegistration = LearnerCourseRegistrationFactory()
        learner = individual.learner
        cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(cohort=cohort, learner=learner)
        through_cohort: CohortCourseRegistration = CohortCourseRegistrationFactory(
            cohort=cohort, course=individual.course
        )

        details = gather_learner_course_details(
            learner, [individual, through_cohort], learner.site_id
        )

        assert [d.run.course_has_several_runs for d in details] == [False, False]


@pytest.mark.django_db
class TestActiveRegistrationsAreCurrentRuns:
    @pytest.mark.parametrize("cohort", [False, True])
    def test_a_restarted_course_yields_only_the_restart_registration(
        self, mock_site_context: Site, cohort: bool
    ) -> None:
        earlier = earlier_run_record(cohort=cohort)
        learner = Learner.objects.prefetch_related(
            "learnercourseregistration_set",
            "cohortmembership_set__cohort__course_registrations",
        ).get(pk=earlier.learner_id)

        (current,) = active_registrations(learner)

        assert isinstance(current, LearnerCourseRegistration)
        assert current.superseded_at is None


def _timed_course(title: str = "Timed") -> tuple[Course, Topic, Topic]:
    """A course holding two topics, the first with a 10 minute minimum."""
    course: Course = CourseFactory(title=title)
    timed: Topic = TopicFactory(
        title=f"{title} timed topic", minimum_learning_minutes=10
    )
    plain: Topic = TopicFactory(title=f"{title} plain topic")
    _attach(course, timed, order=0)
    _attach(course, plain, order=1)
    return course, timed, plain


def _add_quiz(course: Course, minutes: int | None, order: int) -> Form:
    quiz: Form = FormFactory(
        strategy=FormStrategy.QUIZ, minimum_course_learning_minutes=minutes
    )
    _attach(course, quiz, order=order)
    return quiz


@pytest.mark.django_db
class TestLearnerCourseDetailLearningTime:
    def test_a_recording_course_lists_every_topic_row_in_course_order_with_the_total(
        self, mock_site_context: Site
    ) -> None:
        course, timed, plain = _timed_course()
        registration, record = _cohort_member(course)
        topic_progress(record, plain, learning_seconds=120)
        topic_progress(
            record, timed, learning_seconds=300, complete_time=timezone.now()
        )

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert detail.learning_seconds == 420
        assert [
            (row.title, row.learning_seconds, row.minimum_seconds)
            for row in detail.topic_learning_times
        ] == [("Timed timed topic", 300, 600), ("Timed plain topic", 120, None)]
        assert [
            row.completed_at is not None for row in detail.topic_learning_times
        ] == [True, False]

    def test_learning_time_alone_is_reportable_activity(
        self, mock_site_context: Site
    ) -> None:
        course, timed, _plain = _timed_course()
        registration, record = _cohort_member(course)
        topic_progress(record, timed, learning_seconds=90)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert (detail.completed_items, detail.quiz_results) == ([], [])
        assert detail.has_reportable_activity is True

    def test_a_topic_placed_twice_gives_two_rows(self, mock_site_context: Site) -> None:
        course, timed, _plain = _timed_course()
        second_placement = _attach(course, timed, order=2)
        registration, record = _cohort_member(course)
        TopicProgressFactory(
            course_progress=record,
            topic=timed,
            collection_item=second_placement,
            learning_seconds=30,
        )
        topic_progress(record, timed, learning_seconds=60)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert [row.learning_seconds for row in detail.topic_learning_times] == [60, 30]

    def test_a_null_counter_stays_none_on_its_row_and_counts_as_zero_in_the_total(
        self, mock_site_context: Site
    ) -> None:
        course, timed, plain = _timed_course()
        registration, record = _cohort_member(course)
        topic_progress(record, timed, learning_seconds=None)
        topic_progress(record, plain, learning_seconds=45)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert detail.learning_seconds == 45
        assert [row.learning_seconds for row in detail.topic_learning_times] == [
            None,
            45,
        ]

    def test_a_row_without_a_live_placement_goes_last(
        self, mock_site_context: Site
    ) -> None:
        course, timed, plain = _timed_course()
        registration, record = _cohort_member(course)
        topic_progress(record, timed, learning_seconds=10)
        TopicProgressFactory(
            course_progress=record,
            topic=plain,
            collection_item=None,
            learning_seconds=20,
        )
        TopicProgressFactory(
            course_progress=record,
            topic=TopicFactory(title="Alpha"),
            collection_item=None,
            learning_seconds=5,
        )

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert [row.title for row in detail.topic_learning_times] == [
            "Timed timed topic",
            "Alpha",
            "Timed plain topic",
        ]
        assert detail.learning_seconds == 35

    def test_a_recording_course_with_no_rows_gives_zero_and_an_empty_list(
        self, mock_site_context: Site
    ) -> None:
        course, _timed, _plain = _timed_course()
        registration, record = _cohort_member(course)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert (detail.learning_seconds, detail.topic_learning_times) == (0, [])

    def test_a_course_that_is_not_recording_gives_none_and_an_empty_list(
        self, mock_site_context: Site
    ) -> None:
        course, topic, _quiz = _quiz_course()
        registration, record = _cohort_member(course)
        topic_progress(record, topic, learning_seconds=90)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert (
            detail.learning_seconds,
            detail.quiz_minimum_seconds,
            detail.topic_learning_times,
        ) == (None, None, [])

    @pytest.mark.parametrize(
        ("spent", "expected"),
        [(0, 600), (600, 1800), (1800, 1800), (4000, 1800)],
        ids=["lowest-unmet", "next-unmet", "all-met-at-the-highest", "beyond-all"],
    )
    def test_the_quiz_minimum_is_the_lowest_unmet_else_the_highest(
        self, mock_site_context: Site, spent: int, expected: int
    ) -> None:
        course, timed, _plain = _timed_course()
        _add_quiz(course, 10, order=2)
        _add_quiz(course, 30, order=3)
        registration, record = _cohort_member(course)
        topic_progress(record, timed, learning_seconds=spent)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert detail.quiz_minimum_seconds == expected

    def test_a_recording_course_with_no_quiz_minimum_has_none(
        self, mock_site_context: Site
    ) -> None:
        course, _timed, _plain = _timed_course()
        _add_quiz(course, None, order=2)
        registration, record = _cohort_member(course)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert detail.quiz_minimum_seconds is None

    def test_each_registration_reads_only_its_own_record(
        self, mock_site_context: Site
    ) -> None:
        course, timed, _plain = _timed_course()
        cohort_registration, cohort_record = _cohort_member(course)
        own_registration, own_record = _own_registration(cohort_record)
        topic_progress(cohort_record, timed, learning_seconds=100)
        topic_progress(own_record, timed, learning_seconds=7)

        details = gather_learner_course_details(
            cohort_record.learner,
            [cohort_registration, own_registration],
            mock_site_context.pk,
        )

        assert [d.learning_seconds for d in details] == [100, 7]
        assert [len(d.topic_learning_times) for d in details] == [1, 1]

    def test_the_query_count_does_not_grow_with_the_number_of_recording_courses(
        self, mock_site_context: Site, django_assert_max_num_queries
    ) -> None:
        first, first_timed, _plain = _timed_course()
        first_registration, record = _cohort_member(first)
        learner = record.learner
        topic_progress(record, first_timed, learning_seconds=60)
        with django_assert_max_num_queries(DETAIL_QUERY_BOUND):
            gather_learner_course_details(
                learner, [first_registration], mock_site_context.pk
            )
        registrations = [first_registration]
        for number in range(3):
            course, timed, _plain = _timed_course(f"Extra {number}")
            registration = LearnerCourseRegistrationFactory(
                learner=learner, course=course
            )
            own_record = ensure_course_progress_record(learner, course, registration)
            topic_progress(own_record, timed, learning_seconds=60)
            registrations.append(registration)

        with django_assert_max_num_queries(DETAIL_QUERY_BOUND):
            gather_learner_course_details(learner, registrations, mock_site_context.pk)


def _course_with_part_minimum(
    minutes: int | None = 2, estimated: bool = False
) -> tuple[Course, CoursePart, Topic, Topic]:
    """A course whose one part holds two topics, ahead of a topic outside it."""
    course: Course = CourseFactory(title="Parted")
    part: CoursePart = CoursePartFactory(
        title="Part with a total",
        minimum_learning_minutes=minutes,
        minimum_learning_estimated=estimated,
    )
    first: Topic = TopicFactory(title="Parted first", minimum_learning_minutes=10)
    second: Topic = TopicFactory(title="Parted second")
    outside: Topic = TopicFactory(title="Parted outside")
    _attach(course, part, order=0)
    _attach(part, first, order=0)
    _attach(part, second, order=1)
    _attach(course, outside, order=1)
    return course, part, first, second


@pytest.mark.django_db
class TestLearnerCourseDetailPartLearningTime:
    def test_a_part_with_a_minimum_carries_the_time_across_its_topics(
        self, mock_site_context: Site
    ) -> None:
        course, _part, first, second = _course_with_part_minimum(minutes=2)
        registration, record = _cohort_member(course)
        topic_progress(record, first, learning_seconds=45)
        topic_progress(record, second, learning_seconds=30)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        (part_time,) = detail.part_learning_times
        assert (
            part_time.title,
            part_time.learning_seconds,
            part_time.minimum_seconds,
        ) == ("Part with a total", 75, 120)
        assert part_time.collection_item_ids == {
            collection_item_for(course, first).pk,
            collection_item_for(course, second).pk,
        }

    def test_a_retired_topics_time_still_counts_toward_its_part_as_the_gate_does(
        self, mock_site_context: Site
    ) -> None:
        course, part, first, second = _course_with_part_minimum(minutes=2)
        registration, record = _cohort_member(course)
        topic_progress(record, first, learning_seconds=45)
        topic_progress(record, second, learning_seconds=30)
        retired(second)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        (part_time,) = detail.part_learning_times
        assert part_time.learning_seconds == 75
        assert part_time.learning_seconds == part_learning_seconds(record, part)

    def test_an_estimated_part_minimum_is_the_sum_of_its_topic_estimates(
        self, mock_site_context: Site
    ) -> None:
        course, _part, first, second = _course_with_part_minimum(
            minutes=None, estimated=True
        )
        first.estimated_learning_seconds = 60
        first.save()
        second.estimated_learning_seconds = 90
        second.save()
        registration, record = _cohort_member(course)
        topic_progress(record, first, learning_seconds=10)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert [p.minimum_seconds for p in detail.part_learning_times] == [150]

    def test_a_part_with_no_minimum_carries_no_row(
        self, mock_site_context: Site
    ) -> None:
        course, _part, first, _second = _course_with_part_minimum(minutes=None)
        registration, record = _cohort_member(course)
        topic_progress(record, first, learning_seconds=10)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert detail.part_learning_times == []

    def test_a_course_without_parts_carries_none(self, mock_site_context: Site) -> None:
        course, timed, _plain = _timed_course()
        registration, record = _cohort_member(course)
        topic_progress(record, timed, learning_seconds=10)

        (detail,) = gather_learner_course_details(
            record.learner, [registration], mock_site_context.pk
        )

        assert detail.part_learning_times == []

    def test_the_query_count_holds_with_an_estimated_part_minimum(
        self, mock_site_context: Site, django_assert_max_num_queries
    ) -> None:
        course, _part, first, _second = _course_with_part_minimum(
            minutes=None, estimated=True
        )
        registration, record = _cohort_member(course)
        topic_progress(record, first, learning_seconds=10)

        with django_assert_max_num_queries(DETAIL_QUERY_BOUND):
            gather_learner_course_details(
                record.learner, [registration], mock_site_context.pk
            )


@pytest.mark.django_db
class TestGatherCourseDetailsForLearnersLearningTime:
    def test_the_learners_table_leaves_the_learning_time_fields_at_their_defaults(
        self, mock_site_context: Site
    ) -> None:
        course, timed, _plain = _timed_course()
        _registration, record = _cohort_member(course)
        topic_progress(record, timed, learning_seconds=60)

        (detail,) = gather_course_details_for_learners(
            _learners_as_the_table_loads_them([record.learner]), mock_site_context.pk
        )[record.learner.pk]

        assert (
            detail.learning_seconds,
            detail.quiz_minimum_seconds,
            detail.topic_learning_times,
        ) == (None, None, [])

    def test_a_second_recording_course_adds_no_queries(
        self, mock_site_context: Site, django_assert_max_num_queries
    ) -> None:
        first, first_timed, _plain = _timed_course()
        _registration, record = _cohort_member(first)
        topic_progress(record, first_timed, learning_seconds=60)
        learners = _learners_as_the_table_loads_them([record.learner])
        with django_assert_max_num_queries(DETAIL_QUERY_BOUND):
            gather_course_details_for_learners(learners, mock_site_context.pk)

        second, second_timed, _second_plain = _timed_course("Second")
        second_registration = LearnerCourseRegistrationFactory(
            learner=record.learner, course=second
        )
        second_record = ensure_course_progress_record(
            record.learner, second, second_registration
        )
        topic_progress(second_record, second_timed, learning_seconds=60)
        learners = _learners_as_the_table_loads_them([record.learner])

        with django_assert_max_num_queries(DETAIL_QUERY_BOUND):
            gather_course_details_for_learners(learners, mock_site_context.pk)


@pytest.mark.django_db
class TestMarkModerationRecords:
    def _moderated_cohort(self):
        """One learner, two sittings of a two-question quiz; the second sitting's
        first question has two mark moderations, the latter being current."""
        course = CourseFactory()
        quiz = FormFactory(title="Orbit Quiz", strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        page = FormPageFactory(form=quiz, order=0)
        first = FormQuestionFactory(form_page=page, order=0)
        second = FormQuestionFactory(form_page=page, order=1)
        user = UserFactory(first_name="Ada", last_name="Lovelace")
        cohort, record = _one_learner_cohort(course, user=user)
        earlier = form_progress(
            record,
            quiz,
            completed_time=timezone.now() - timedelta(days=2),
            scores={"score": 1, "max_score": 2},
        )
        later = form_progress(
            record,
            quiz,
            completed_time=timezone.now() - timedelta(days=1),
            scores={"score": 1, "max_score": 2},
        )
        return cohort, earlier, later, first, second

    def test_each_current_mark_moderation_is_one_record(self, mock_site_context):
        cohort, earlier, later, first, second = self._moderated_cohort()
        MarkModerationFactory(
            form_progress=later,
            question=second,
            awarded=True,
            system_mark=False,
            moderator_label="Mo Moderator",
            reason="Answer was correct.",
        )
        MarkModerationFactory(
            form_progress=earlier,
            question=first,
            awarded=False,
            system_mark=True,
            moderator_label="Ola Reviewer",
            reason="Typo in the key.",
        )

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert [
            (
                r.learner_name,
                r.quiz_title,
                r.attempt_number,
                r.question_number,
                r.system_mark,
                r.moderated_mark,
                r.moderator_label,
                r.reason,
            )
            for r in data.mark_moderation_records
        ] == [
            (
                "Ada Lovelace",
                "Orbit Quiz",
                1,
                1,
                True,
                False,
                "Ola Reviewer",
                "Typo in the key.",
            ),
            (
                "Ada Lovelace",
                "Orbit Quiz",
                2,
                2,
                False,
                True,
                "Mo Moderator",
                "Answer was correct.",
            ),
        ]

    def test_a_reversed_mark_moderation_is_its_current_row(self, mock_site_context):
        cohort, _earlier, later, first, _second = self._moderated_cohort()
        MarkModerationFactory(
            form_progress=later,
            question=first,
            awarded=True,
            system_mark=False,
            reason="First call.",
        )
        MarkModerationFactory(
            form_progress=later,
            question=first,
            awarded=False,
            system_mark=False,
            reason="Reversed.",
        )

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert [(r.moderated_mark, r.reason) for r in data.mark_moderation_records] == [
            (False, "Reversed.")
        ]

    def test_a_cohort_with_no_mark_moderation_has_no_records(self, mock_site_context):
        cohort, *_ = self._moderated_cohort()

        data = gather_cohort_report_data(str(cohort.id), mock_site_context.pk)

        assert data.mark_moderation_records == ()

    def test_the_screen_gather_leaves_the_records_out(self, mock_site_context):
        cohort, earlier, _later, first, _second = self._moderated_cohort()
        MarkModerationFactory(form_progress=earlier, question=first)

        data = gather_cohort_report_data(
            str(cohort.id), mock_site_context.pk, pdf_detail=False
        )

        assert data.mark_moderation_records == ()

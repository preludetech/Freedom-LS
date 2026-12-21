"""Assembly of the cohort progress report from batched, site-explicit queries.

`freedom_ls.reports.indexes` runs every query and returns frozen index bundles;
this module turns those bundles into the frozen `CohortReportData` tree defined
in `freedom_ls.reports.report_data`, and issues no queries of its own. The
render layer walks that tree and never queries either.

The report contract is re-exported here, so `from freedom_ls.reports.gather
import CohortReportData` keeps working; `report_data` is where it is defined.
"""

from __future__ import annotations

import dataclasses
import statistics
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from uuid import UUID

from django.utils import timezone

from freedom_ls.content_engine.models import Course, CoursePart, Topic
from freedom_ls.content_engine.models.courses import live_collection_items
from freedom_ls.form_engine.models import (
    FREE_TEXT_QUESTION_TYPES,
    CompletionReason,
    Form,
    FormProgress,
    FormQuestion,
    FormStrategy,
    MarkModeration,
    quiz_percentage_of,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
    RunStartReason,
)
from freedom_ls.learner_management.queries import run_numbers
from freedom_ls.learner_progress.attempt_numbers import attempt_numbers
from freedom_ls.learner_progress.attempts import (
    NO_EXTRA_ATTEMPTS,
    AttemptDecision,
    AttemptRefusal,
    ExtraAttempts,
    decide_attempt,
)
from freedom_ls.learner_progress.learning_time import (
    is_recording_course,
    part_minimum_seconds,
    quiz_minimum_seconds,
    topic_minimum_seconds,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.reports.at_risk import AT_RISK_RULES, AtRiskRule, LearnerDetailLike
from freedom_ls.reports.config import config
from freedom_ls.reports.indexes import (
    CohortRoster,
    CourseCatalogue,
    FormProgressIndex,
    ProgressIndex,
    QuestionIndex,
    SatQuestions,
    _registration_filter,
    _registration_ids,
    awarded_by_pair,
    build_course_catalogue,
    build_question_index,
    build_sat_questions,
    index_distractors,
    load_cohort,
    load_current_mark_moderations,
    load_distractor_rows,
    load_first_attempt_ids,
    load_organisation_logo_data_uri,
    load_progress_index,
    load_quiz_questions,
    load_registrations,
    load_restarted_runs,
    load_roster,
    load_selected_options_by_pair,
    resolve_site_name,
)
from freedom_ls.reports.report_data import (
    ATTENTION_LIST_MAX,
    CONFUSIONS_PER_QUIZ_MAX,
    MIN_RESPONDENTS_FOR_PERCENTAGE,
    AtRiskFlag,
    AttentionList,
    CohortProgressData,
    CohortReportData,
    CompletedItem,
    ConfusionBlock,
    CourseSection,
    Distractor,
    FlaggedLearnerLike,
    LearnerCourseDetail,
    LearnerDetail,
    LearnerRow,
    LearnerSummary,
    MarkModerationRecord,
    OrganisationBrand,
    PartLearningTime,
    QuizAttempt,
    QuizColumn,
    QuizConfusion,
    QuizResult,
    ReportTooLargeError,
    RunLabel,
    SummaryRow,
    SummaryTable,
    TopicLearningTime,
)
from freedom_ls.reports.statuses import ProgressStatus, progress_status

# The report contract, re-exported for the callers that have always imported it
# from this module. Naming them in __all__ is what stops ruff removing the
# imports as unused.
__all__ = [
    "ATTENTION_LIST_MAX",
    "CONFUSIONS_PER_QUIZ_MAX",
    "MIN_RESPONDENTS_FOR_PERCENTAGE",
    "AtRiskFlag",
    "AttentionList",
    "CohortFigures",
    "CohortProgressData",
    "CohortReportData",
    "CompletedItem",
    "ConfusionBlock",
    "CourseSection",
    "LearnerCourseDetail",
    "LearnerDetail",
    "LearnerRow",
    "LearnerSummary",
    "MarkModerationRecord",
    "OrganisationBrand",
    "QuizAttempt",
    "QuizColumn",
    "QuizConfusion",
    "QuizResult",
    "ReportTooLargeError",
    "RunLabel",
    "SummaryRow",
    "SummaryTable",
    "build_progress_data",
    "cohort_figures",
    "gather_cohort_progress",
    "gather_cohort_report_data",
    "gather_learner_course_details",
]

# Free-text answers have no correctness concept at all, so they are excluded
# from the confusion tally entirely, not scored
# wrong by default. The set itself lives with QuestionType in content_engine,
# so this module and the learner results page cannot drift apart on it.


@dataclasses.dataclass(frozen=True)
class QuizTallies:
    """The cohort-wide confusion tally, counted in one pass over the sat pairs."""

    # Cohort-wide confusion tally, first attempts only.
    respondent_counts: dict[UUID, int]
    wrong_counts_first: dict[UUID, int]


@dataclasses.dataclass(frozen=True)
class CohortFigures[LearnerT: FlaggedLearnerLike]:
    """Every figure derived from a cohort's learner rows.

    Built in one place so a reader that drops rows -- the screen cache, once a
    learner has left -- rebuilds exactly what the gather built.
    """

    attention_list: AttentionList[LearnerT]
    cohort_size: int
    median_completion: int
    not_started_count: int
    complete_count: int


# Character budgets for the cover wordmark and the footer identity line. Each
# is paired with a specific print.css rule -- the wordmark slot's width cap,
# and the width the identity line has left beside the centred "Powered by"
# box -- that a downstream project cannot change independently of the number
# here, so these stay plain constants rather than a ReportsConfig Setting: a
# Setting would let the two drift out of step with the CSS they describe, and
# letting a downstream override just the number is not a degree of freedom the
# layout actually has.
#
# Every number here was set by rendering a ladder of real names -- short, at
# each threshold, 150 characters, one unbroken 100-character token, and
# Cyrillic -- and reading the output, because a character count predicts
# neither how wide a name sets nor how many lines it takes.
#
# The identity line sets as two stacked lines, the organisation above the
# cohort, so each budget is measured against one line of the margin box rather
# than the two sharing it. FOOTER_LINE_MAX_CHARS is what one such line holds at
# 7pt on a portrait page; landscape is wider, so portrait is what binds. The
# cohort shares its line with the document label, and the organisation has its
# line to itself.
WORDMARK_FULL_MAX_CHARS = 42
WORDMARK_CONDENSED_MAX_CHARS = 87
FOOTER_LINE_MAX_CHARS = 66
FOOTER_ORGANISATION_MAX_CHARS = 40
FOOTER_COHORT_MAX_CHARS = 30


def _wordmark_size_class(name: str) -> str:
    """Which of print.css's two wordmark sizes this name is set at.

    WeasyPrint implements neither `text-overflow` nor `block-ellipsis`, so the
    stylesheet cannot rescue a long name at render time -- the size is a
    decision, made here, and asserted in a unit test.
    """
    return "full" if len(name) <= WORDMARK_FULL_MAX_CHARS else "condensed"


def _truncate_to_budget(text: str, max_chars: int) -> str:
    """`text` cut to `max_chars`, ending in a single ellipsis when it had to be.

    The cover wordmark slot and the footer identity line both hold a fixed
    amount of the organisation's name and neither can grow, so both need this;
    only the budget differs. One ellipsis character rather than three periods,
    because three periods cost three of the characters the budget was counting.
    """
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


def _abbreviate_quiz_title(title: str) -> str:
    """Short column-header form of a quiz title; the legend under the table spells it out.

    A trailing numeric token is kept whole -- "Hydrology Quiz 12" is `HQ12`, not
    `HQ1`; dropping a digit both loses the quiz number and invites collisions
    between quizzes whose numbers share a leading digit.
    """
    words = [word for word in title.split() if word]
    if not words:
        return ""
    number = words[-1] if words[-1].isdigit() else ""
    name_words = words[:-1] if number else words
    if not name_words:
        return number
    if len(name_words) == 1 and not number:
        return name_words[0][:4].upper()
    initials = "".join(word[0] for word in name_words[:4]).upper()
    return f"{initials}{number}"


def _unique_abbreviations(titles: list[str]) -> list[str]:
    """Abbreviations for one course's quizzes, disambiguated so no two collide."""
    taken: set[str] = set()
    abbreviations: list[str] = []
    for title in titles:
        base = _abbreviate_quiz_title(title)
        abbreviation = base
        suffix = 2
        while abbreviation in taken:
            abbreviation = f"{base}-{suffix}"
            suffix += 1
        taken.add(abbreviation)
        abbreviations.append(abbreviation)
    return abbreviations


def _chunk_quiz_columns(
    quizzes: list[QuizColumn], max_columns: int
) -> list[list[QuizColumn]]:
    """Split quiz columns into page-sized groups, always yielding at least one group.

    A course with no quizzes still gets one (empty) group so its Learner /
    Completion / Last-item columns still render.
    """
    if not quizzes:
        return [[]]
    return [
        quizzes[start : start + max_columns]
        for start in range(0, len(quizzes), max_columns)
    ]


def _completion_percentage(completed_count: int, total_count: int) -> int:
    """Whole-percent completion, and 0 rather than a division error for an empty course.

    Every progress status is read off this number, so rounding never crosses a
    status boundary: 199 of 200 is 99, not 100, and 1 of 201 is 1, not 0.
    """
    if not total_count or completed_count <= 0:
        return 0
    if completed_count >= total_count:
        return 100
    return min(99, max(1, round(completed_count / total_count * 100)))


def _counted_items(
    items: list[Topic | Form], uncounted_item_ids: frozenset[UUID]
) -> list[Topic | Form]:
    """The items that count toward completion: everything not in `uncounted_item_ids`.

    Those ids are a live course's retired items, or for a retired course the
    items that were already out of it when it was retired.
    """
    return [item for item in items if item.id not in uncounted_item_ids]


def _completion_counts(
    items: list[Topic | Form],
    learner_id: UUID,
    progress: ProgressIndex,
    uncounted_item_ids: frozenset[UUID] = frozenset(),
) -> tuple[int, int]:
    """(completed_count, total_count) for one learner over the given items.

    The uncounted items are in neither number, so a learner who finished a topic
    that was later retired is not shown as having completed more than the course
    now holds.
    """
    items = _counted_items(items, uncounted_item_ids)
    completed_topic_ids = progress.topics.completed_topic_ids_by_learner.get(
        learner_id, set()
    )
    completed_form_ids = progress.forms.completed_form_ids_by_learner.get(
        learner_id, set()
    )
    completed = 0
    for item in items:
        ids = completed_topic_ids if isinstance(item, Topic) else completed_form_ids
        if item.id in ids:
            completed += 1
    return completed, len(items)


def _has_opened_any(
    items: list[Topic | Form], learner_id: UUID, progress: ProgressIndex
) -> bool:
    """Whether the learner has a progress row, complete or not, on any of the items."""
    opened_topic_ids = progress.topics.opened_topic_ids_by_learner.get(
        learner_id, set()
    )
    return any(
        item.id in opened_topic_ids
        if isinstance(item, Topic)
        else (learner_id, item.id) in progress.forms.latest_by_learner_form
        for item in items
    )


def _latest_completion(
    items: list[Topic | Form],
    learner_id: UUID,
    progress: ProgressIndex,
    retired_item_ids: frozenset[UUID] = frozenset(),
) -> tuple[str | None, datetime | None, bool]:
    """Most recent completion title, timestamp and retired flag among the given items.

    Never CourseProgress.last_accessed_item — that tracks last viewed, not
    last completed.

    A failed quiz sitting counts here though it does not in _completion_counts:
    this answers when the learner was last active, which the inactivity rule
    reads, and sitting a quiz is activity whatever the verdict.
    """
    best_title: str | None = None
    best_at: datetime | None = None
    best_retired = False
    for item in items:
        if isinstance(item, Topic):
            at = progress.topics.complete_time.get((learner_id, item.id))
        else:
            key = (learner_id, item.id)
            at = (
                progress.forms.latest_by_learner_form[key].completed_time
                if progress.forms.completed_attempts_by_learner_form.get(key)
                else None
            )
        if at is not None and (best_at is None or at > best_at):
            best_at, best_title = at, item.title
            best_retired = item.id in retired_item_ids
    return best_title, best_at, best_retired


def _completed_items(
    items: list[Topic | Form],
    learner_id: UUID,
    progress: ProgressIndex,
    retired_item_ids: frozenset[UUID] = frozenset(),
) -> list[CompletedItem]:
    completed: list[CompletedItem] = []
    completed_form_ids = progress.forms.completed_form_ids_by_learner.get(
        learner_id, set()
    )
    for item in items:
        if isinstance(item, Topic):
            at = progress.topics.complete_time.get((learner_id, item.id))
            if at is not None:
                completed.append(
                    CompletedItem(
                        title=item.title,
                        completed_at=at,
                        is_quiz=False,
                        retired=item.id in retired_item_ids,
                    )
                )
        else:
            key = (learner_id, item.id)
            if item.id in completed_form_ids:
                fp = progress.forms.latest_by_learner_form[key]
                # A form only reaches completed_form_ids when its latest
                # completed sitting passed, and that sitting is the "latest" row
                # — so completed_time is never None here.
                if fp.completed_time is not None:
                    completed.append(
                        CompletedItem(
                            title=item.title,
                            completed_at=fp.completed_time,
                            is_quiz=item.strategy == FormStrategy.QUIZ,
                            retired=item.id in retired_item_ids,
                        )
                    )
    return completed


@dataclasses.dataclass(frozen=True)
class ScoreSummary:
    score: int | None
    max_score: int | None
    percentage: int | None
    passed: bool | None


@dataclasses.dataclass(frozen=True)
class AttemptScore:
    """One sitting's effective result, the system result it started from, and
    whether a mark moderation separates the two."""

    effective: ScoreSummary
    system: ScoreSummary
    moderated: bool


def score_summary(pair: Mapping[str, int] | None, form: Form) -> ScoreSummary:
    """A `{"score", "max_score"}` pair's figures and verdict.

    quiz_percentage_of() raises on anything it cannot read a percentage out of,
    and quiz_pass_percentage is genuinely nullable, so each is guarded here
    once for both sides.
    """
    if not pair:
        return ScoreSummary(None, None, None, None)
    score = pair.get("score")
    max_score = pair.get("max_score")
    try:
        if form.strategy != FormStrategy.QUIZ:
            raise ValueError("Only a quiz has a percentage")
        percentage = quiz_percentage_of(pair)
    except ValueError:
        return ScoreSummary(score, max_score, None, None)
    pass_percentage = form.quiz_pass_percentage
    passed = None if pass_percentage is None else percentage >= pass_percentage
    return ScoreSummary(score, max_score, percentage, passed)


def score_attempt(fp: FormProgress, form: Form) -> AttemptScore:
    """One sitting's effective and system score, percentage and verdict.

    One implementation, so a sitting reads the same in the attempts table as
    in the summary cell. A sitting that is not completed scores nothing.
    """
    if not fp.completed_time:
        empty = ScoreSummary(None, None, None, None)
        return AttemptScore(effective=empty, system=empty, moderated=False)
    return AttemptScore(
        effective=score_summary(fp.effective_scores(), form),
        system=score_summary(fp.scores, form),
        moderated=fp.is_moderated,
    )


def _attempt_status(
    form: Form,
    completed_rows: Sequence[FormProgress],
    now: datetime,
    extra_by_placement: dict[UUID, ExtraAttempts],
) -> tuple[AttemptDecision, UUID] | None:
    """The attempt decision for the latest sitting's course progress record, with
    the id of the placement it judged.

    `extra_by_placement` is that record's extra attempts per placement; each
    placement is judged with its own.

    `completed_rows` are one key's completed sittings, oldest first. A learner
    key mixes course progress records, so the rows are narrowed to the latest
    sitting's own record first. A form placed twice is judged at each
    placement on its own: a placement out of attempts gives its decision, so
    the learner is flagged whichever placement they used up; otherwise the
    latest sitting's placement gives it. Sittings at a removed placement are
    not judged. None when the form is not attempt-limited, or when the latest
    sitting's placement was removed and there is no placement left to judge."""
    if not form.is_attempt_limited():
        return None
    latest = completed_rows[-1].course_attempt
    if latest.collection_item_id is None:
        return None
    sittings_by_placement: dict[UUID, list[FormProgress]] = defaultdict(list)
    for row in reversed(completed_rows):
        attempt = row.course_attempt
        if (
            attempt.course_progress_id == latest.course_progress_id
            and attempt.collection_item_id is not None
        ):
            sittings_by_placement[attempt.collection_item_id].append(row)
    decisions = {
        placement_id: decide_attempt(
            form, sittings, now, extra_by_placement.get(placement_id, NO_EXTRA_ATTEMPTS)
        )
        for placement_id, sittings in sittings_by_placement.items()
    }
    placement_id = next(
        (
            placement_id
            for placement_id, decision in decisions.items()
            if decision.refusal is AttemptRefusal.NO_ATTEMPTS_LEFT
        ),
        latest.collection_item_id,
    )
    return decisions[placement_id], placement_id


def _quiz_result_for(
    learner_id: UUID,
    form: Form,
    forms: FormProgressIndex,
    *,
    now: datetime,
    judge_attempts: bool = True,
) -> QuizResult | None:
    """The learner's completed attempts at this quiz, or None if never attempted.

    `judge_attempts` is false where no further sitting can be started, at a
    closed run or a retired quiz: the result then has no attempt status."""
    key = (learner_id, form.id)
    attempt_rows = forms.completed_attempts_by_learner_form.get(key, [])
    if not attempt_rows:
        return None

    # Only rows with completed_time set are collected into this list; the
    # filter is what narrows the Optional for the type checker.
    completed_rows = [row for row in attempt_rows if row.completed_time is not None]
    numbers = attempt_numbers([row.pk for row in completed_rows])
    attempts: list[QuizAttempt] = []
    counted_completed_at: datetime | None = None
    counted_passed: bool | None = None
    for attempt_row in completed_rows:
        completed_at = attempt_row.completed_time
        if completed_at is None:
            continue
        scored = score_attempt(attempt_row, form)
        effective = scored.effective
        if attempt_row.completion_reason != CompletionReason.COURSE_RESTARTED:
            counted_completed_at = completed_at
            counted_passed = effective.passed
        attempts.append(
            QuizAttempt(
                form_progress_id=attempt_row.pk,
                attempt_number=numbers[attempt_row.pk],
                completed_at=completed_at,
                score=effective.score,
                max_score=effective.max_score,
                percentage=effective.percentage,
                passed=effective.passed,
                completion_reason=attempt_row.get_completion_reason_display(),
                disturbance_kind=(
                    attempt_row.get_disturbance_kind_display()
                    if attempt_row.disturbance_kind
                    else ""
                ),
                disturbed_at=attempt_row.disturbed_at,
                moderated=scored.moderated,
                system_score=scored.system.score,
                system_max_score=scored.system.max_score,
                system_percentage=scored.system.percentage,
                system_passed=scored.system.passed,
            )
        )

    # Safe to index rather than .get(): the attempt list above was non-empty,
    # and every completed sitting also set a latest row for the same key.
    fp = forms.latest_by_learner_form[key]
    latest_scored = score_attempt(fp, form)
    latest = latest_scored.effective
    status = (
        _attempt_status(
            form,
            completed_rows,
            now,
            forms.extra_attempts_by_course_progress.get(
                completed_rows[-1].course_attempt.course_progress_id, {}
            ),
        )
        if judge_attempts
        else None
    )
    return QuizResult(
        form_id=form.id,
        title=form.title,
        latest_score=latest.score,
        latest_max_score=latest.max_score,
        latest_percentage=latest.percentage,
        passed=latest.passed,
        attempt_count=len(attempts),
        completed_at=fp.completed_time,
        pass_percentage=form.quiz_pass_percentage,
        attempts=attempts,
        attempt_status=status[0] if status else None,
        collection_item_id=status[1] if status else None,
        moderated=latest_scored.moderated,
        system_score=latest_scored.system.score,
        system_max_score=latest_scored.system.max_score,
        system_percentage=latest_scored.system.percentage,
        system_passed=latest_scored.system.passed,
        counted_completed_at=counted_completed_at,
        counted_passed=counted_passed,
    )


def tally_quiz_answers(sat: SatQuestions, first_attempt_ids: set[UUID]) -> QuizTallies:
    """One pass over the sat pairs, counting respondents and first-attempt misses."""
    respondent_counts: dict[UUID, int] = defaultdict(int)
    wrong_counts_first: dict[UUID, int] = defaultdict(int)
    for attempt_id, question in sat.pairs:
        is_correct = sat.correctness[(attempt_id, question.id)]
        if attempt_id in first_attempt_ids:
            respondent_counts[question.id] += 1
            if not is_correct:
                wrong_counts_first[question.id] += 1

    return QuizTallies(
        respondent_counts=respondent_counts,
        wrong_counts_first=wrong_counts_first,
    )


def build_confusion_block(
    form_id: UUID,
    questions: QuestionIndex,
    tallies: QuizTallies,
    distractors_by_question: dict[UUID, list[Distractor]],
) -> ConfusionBlock:
    """The most-missed questions in one quiz, worst error rate first.

    `shown` caps the list at CONFUSIONS_PER_QUIZ_MAX while `total` keeps the
    full candidate count, so the page can say how many it left out.
    """
    candidates: list[tuple[float, FormQuestion, int, int]] = []
    for question in questions.by_form.get(form_id, []):
        if question.type in FREE_TEXT_QUESTION_TYPES:
            continue
        wrong = tallies.wrong_counts_first.get(question.id, 0)
        if wrong == 0:
            continue
        respondents = tallies.respondent_counts.get(question.id, 0)
        error_rate = wrong / respondents if respondents else 0.0
        candidates.append((error_rate, question, wrong, respondents))
    # Keyed on the error rate alone: sort is stable, so questions tying on rate
    # keep their question order, and the FormQuestion itself is never compared.
    candidates.sort(key=lambda candidate: candidate[0], reverse=True)
    shown_candidates = candidates[:CONFUSIONS_PER_QUIZ_MAX]

    confusion_questions = []
    for _, question, wrong, respondents in shown_candidates:
        show_percentage = respondents >= MIN_RESPONDENTS_FOR_PERCENTAGE
        confusion_questions.append(
            QuizConfusion(
                question_number=questions.number_by_id[question.id],
                question_text=question.question,
                respondent_count=respondents,
                wrong_count=wrong,
                show_percentage=show_percentage,
                wrong_percentage=round(wrong / respondents * 100)
                if show_percentage
                else None,
                distractors=distractors_by_question.get(question.id, []),
                correct_options=questions.correct_options[question.id],
                question_retired=question.is_retired,
            )
        )
    return ConfusionBlock(
        questions=confusion_questions,
        shown=len(confusion_questions),
        total=len(candidates),
    )


def build_confusions_by_quiz(
    quiz_form_ids: set[UUID],
    questions: QuestionIndex,
    tallies: QuizTallies,
    distractors_by_question: dict[UUID, list[Distractor]],
) -> dict[UUID, ConfusionBlock]:
    return {
        form_id: build_confusion_block(
            form_id, questions, tallies, distractors_by_question
        )
        for form_id in quiz_form_ids
    }


def _build_quiz_columns(
    items: list[Topic | Form], retired_item_ids: frozenset[UUID] = frozenset()
) -> list[QuizColumn]:
    """One column per quiz in the course, in the order the course lists them."""
    quiz_forms = [
        item
        for item in items
        if isinstance(item, Form) and item.strategy == FormStrategy.QUIZ
    ]
    abbreviations = _unique_abbreviations([form.title for form in quiz_forms])
    return [
        QuizColumn(
            form_id=form.id,
            title=form.title,
            abbreviation=abbreviation,
            pass_percentage=form.quiz_pass_percentage,
            retired=form.id in retired_item_ids,
        )
        for form, abbreviation in zip(quiz_forms, abbreviations, strict=True)
    ]


def _build_learner_row(
    learner_id: UUID,
    items: list[Topic | Form],
    quiz_columns: list[QuizColumn],
    roster: CohortRoster,
    catalogue: CourseCatalogue,
    progress: ProgressIndex,
    retired_item_ids: frozenset[UUID],
    uncounted_item_ids: frozenset[UUID],
    now: datetime,
    restarted: bool = False,
) -> LearnerRow:
    completed_count, total_count = _completion_counts(
        items, learner_id, progress, uncounted_item_ids
    )
    last_title, last_at, last_retired = _latest_completion(
        items, learner_id, progress, retired_item_ids
    )
    quiz_cells: dict[UUID, QuizResult | None] = {
        column.form_id: _quiz_result_for(
            learner_id,
            catalogue.forms_by_id[column.form_id],
            progress.forms,
            now=now,
        )
        for column in quiz_columns
    }
    return LearnerRow(
        learner_id=learner_id,
        full_name=roster.learners_by_id[learner_id].display_name,
        completion_percentage=_completion_percentage(completed_count, total_count),
        has_any_progress=_has_opened_any(items, learner_id, progress),
        completed_item_count=completed_count,
        total_item_count=total_count,
        last_completed_title=last_title,
        last_completed_at=last_at,
        quiz_cells=quiz_cells,
        last_completed_retired=last_retired,
        restarted=restarted,
    )


def _build_summary_tables(
    quiz_columns: list[QuizColumn], learner_rows: list[LearnerRow], max_columns: int
) -> list[SummaryTable]:
    """The course's learner rows, re-cut into page-width tables of quiz columns."""
    return [
        SummaryTable(
            quizzes=chunk,
            rows=[
                SummaryRow(
                    learner_id=row.learner_id,
                    full_name=row.full_name,
                    completion_percentage=row.completion_percentage,
                    has_any_progress=row.has_any_progress,
                    completed_item_count=row.completed_item_count,
                    total_item_count=row.total_item_count,
                    last_completed_title=row.last_completed_title,
                    last_completed_at=row.last_completed_at,
                    cells=[row.quiz_cells[column.form_id] for column in chunk],
                    last_completed_retired=row.last_completed_retired,
                    restarted=row.restarted,
                )
                for row in learner_rows
            ],
            continued=index > 0,
        )
        for index, chunk in enumerate(_chunk_quiz_columns(quiz_columns, max_columns))
    ]


def _build_course_section(
    reg: CohortCourseRegistration,
    roster: CohortRoster,
    catalogue: CourseCatalogue,
    progress: ProgressIndex,
    confusions_by_quiz: dict[UUID, ConfusionBlock],
    max_quiz_columns: int,
    now: datetime,
    restarted_course_ids: Mapping[UUID, frozenset[UUID]] | None = None,
) -> CourseSection:
    course = reg.course
    items = catalogue.course_items[reg.course_id]
    retired_item_ids = catalogue.retired_item_ids_by_course[reg.course_id]
    uncounted_item_ids = catalogue.uncounted_item_ids_by_course[reg.course_id]
    quiz_columns = _build_quiz_columns(items, retired_item_ids)
    restarted_course_ids = restarted_course_ids or {}
    learner_rows = [
        _build_learner_row(
            learner_id,
            items,
            quiz_columns,
            roster,
            catalogue,
            progress,
            retired_item_ids,
            uncounted_item_ids,
            now,
            restarted=reg.course_id in restarted_course_ids.get(learner_id, ()),
        )
        for learner_id in roster.learner_ids
    ]
    return CourseSection(
        course_id=course.id,
        title=course.title,
        is_active=reg.is_active,
        retired=course.is_retired,
        retired_at=course.retired_at,
        item_count=len(_counted_items(items, uncounted_item_ids)),
        quizzes=quiz_columns,
        learner_rows=learner_rows,
        summary_tables=_build_summary_tables(
            quiz_columns, learner_rows, max_quiz_columns
        ),
        confusions_by_quiz={
            column.form_id: confusions_by_quiz.get(
                column.form_id, ConfusionBlock(questions=[], shown=0, total=0)
            )
            for column in quiz_columns
        },
    )


def _flag_label(rule: AtRiskRule, detail: LearnerDetailLike) -> str:
    """A rule may word its badge per learner (naming the quiz, say); most use one label."""
    flag_label = getattr(rule, "flag_label", None)
    return flag_label(detail) if flag_label is not None else rule.label


def _evaluate_at_risk_flags(detail: LearnerDetailLike) -> list[AtRiskFlag]:
    """Every at-risk rule's verdict on one learner, from a single registry pass.

    Flags are evaluated exactly once per learner, here. The attention list
    filters and sorts these same LearnerDetail objects — it never re-evaluates,
    so a learner's flags read identically everywhere in the report.
    """
    return [
        AtRiskFlag(
            rule_id=rule.id,
            label=_flag_label(rule, detail),
            reason=reason,
            severity=rule.severity,
            # A rule written before rules carried this keeps its reason.
            reason_adds_information=getattr(rule, "reason_adds_information", True),
        )
        for rule in AT_RISK_RULES
        for reason in [rule.evaluate(detail)]
        if reason is not None
    ]


def _build_learner_detail(
    learner_id: UUID,
    roster: CohortRoster,
    catalogue: CourseCatalogue,
    progress: ProgressIndex,
    now: datetime,
    restarted_course_ids: Mapping[UUID, frozenset[UUID]] | None = None,
) -> LearnerDetail:
    user = roster.learners_by_id[learner_id]
    all_items = catalogue.all_items
    completed_count, total_count = _completion_counts(
        all_items, learner_id, progress, catalogue.retired_item_ids
    )
    last_title, last_at, _last_retired = _latest_completion(
        all_items, learner_id, progress, catalogue.retired_item_ids
    )
    completed_items = _completed_items(
        all_items, learner_id, progress, catalogue.retired_item_ids
    )
    quiz_results = [
        result
        for result in (
            _quiz_result_for(
                learner_id,
                form,
                progress.forms,
                now=now,
                judge_attempts=form_id not in catalogue.retired_item_ids,
            )
            for form_id, form in catalogue.forms_by_id.items()
            if form_id in catalogue.quiz_form_ids
        )
        if result is not None
    ]

    detail = LearnerDetail(
        learner_id=learner_id,
        full_name=user.display_name,
        sort_key=roster.sort_key_by_id[learner_id],
        completion_percentage=_completion_percentage(completed_count, total_count),
        completed_item_count=completed_count,
        total_item_count=total_count,
        last_completed_title=last_title,
        last_completed_at=last_at,
        has_any_progress=learner_id in progress.learner_ids_with_any_progress,
        completed_items=completed_items,
        quiz_results=quiz_results,
        report_generated_at=now,
        flags=[],
        restarted=bool((restarted_course_ids or {}).get(learner_id)),
    )
    return dataclasses.replace(detail, flags=_evaluate_at_risk_flags(detail))


def _build_attention_list[LearnerT: FlaggedLearnerLike](
    learners: list[LearnerT],
) -> AttentionList[LearnerT]:
    """The flagged learners a report leads with, least-complete first."""
    flagged = sorted(
        (learner for learner in learners if learner.flags),
        key=lambda learner: learner.completion_percentage,
    )
    shown_flagged = flagged[:ATTENTION_LIST_MAX]
    return AttentionList(
        learners=shown_flagged, shown=len(shown_flagged), total=len(flagged)
    )


def cohort_figures[LearnerT: FlaggedLearnerLike](
    learners: list[LearnerT],
) -> CohortFigures[LearnerT]:
    """The attention list, size, median and status counts of one set of learner rows."""
    completions = [learner.completion_percentage for learner in learners]
    return CohortFigures(
        attention_list=_build_attention_list(learners),
        cohort_size=len(learners),
        median_completion=round(statistics.median(completions)) if completions else 0,
        not_started_count=sum(
            1
            for learner in learners
            if progress_status(learner.completion_percentage, learner.has_any_progress)
            is ProgressStatus.NOT_STARTED
        ),
        complete_count=sum(
            1
            for learner in learners
            if progress_status(learner.completion_percentage, learner.has_any_progress)
            is ProgressStatus.COMPLETE
        ),
    )


@dataclasses.dataclass(frozen=True)
class ProgressCore:
    """What both gathers load before they diverge."""

    cohort: Cohort
    registrations: list[CohortCourseRegistration]
    roster: CohortRoster
    catalogue: CourseCatalogue
    progress: ProgressIndex
    # Every registration whose records the figures read: the cohort's own and
    # the restart registrations that replaced a member's cohort run.
    run_registrations: list[CohortCourseRegistration | LearnerCourseRegistration]
    restarted_course_ids: dict[UUID, frozenset[UUID]]


def _load_progress_core(cohort_id: str, site_id: int) -> ProgressCore:
    cohort = load_cohort(cohort_id, site_id)
    registrations = load_registrations(cohort, site_id)
    # Before the per-course traversals in the catalogue, so an oversized
    # cohort is refused without paying for them.
    roster = load_roster(cohort, site_id)
    catalogue = build_course_catalogue(registrations)
    restarted = load_restarted_runs(site_id, registrations, roster)
    run_registrations: list[CohortCourseRegistration | LearnerCourseRegistration] = [
        *registrations,
        *restarted.registrations,
    ]
    progress = load_progress_index(
        site_id, run_registrations, roster.learner_ids, catalogue
    )
    return ProgressCore(
        cohort,
        registrations,
        roster,
        catalogue,
        progress,
        run_registrations,
        restarted.course_ids_by_learner,
    )


def _summarise(detail: LearnerDetail) -> LearnerSummary:
    return LearnerSummary(
        learner_id=detail.learner_id,
        full_name=detail.full_name,
        sort_key=detail.sort_key,
        completion_percentage=detail.completion_percentage,
        has_any_progress=detail.has_any_progress,
        last_completed_title=detail.last_completed_title,
        last_completed_at=detail.last_completed_at,
        flags=detail.flags,
    )


def gather_cohort_progress(cohort_id: str, site_id: int) -> CohortProgressData:
    """The cohort's progress figures and at-risk flags, without the answer loaders.

    It builds each learner's detail the way the full gather does, so the two
    agree on every figure this one returns.
    """
    now = timezone.now()
    core = _load_progress_core(cohort_id, site_id)
    summaries = [
        _summarise(
            _build_learner_detail(
                learner_id,
                core.roster,
                core.catalogue,
                core.progress,
                now,
                core.restarted_course_ids,
            )
        )
        for learner_id in core.roster.learner_ids
    ]
    return build_progress_data(core.cohort.pk, core.cohort.name, now, summaries)


def build_progress_data(
    cohort_id: UUID,
    cohort_name: str,
    generated_at: datetime,
    summaries: list[LearnerSummary],
) -> CohortProgressData:
    """Every figure derived from the learner rows, so a reader that drops rows rebuilds them here."""
    completions = [summary.completion_percentage for summary in summaries]
    figures = cohort_figures(summaries)
    return CohortProgressData(
        cohort_id=cohort_id,
        cohort_name=cohort_name,
        generated_at=generated_at,
        learners=summaries,
        attention_list=figures.attention_list,
        cohort_size=figures.cohort_size,
        mean_completion=round(statistics.fmean(completions)) if completions else None,
        median_completion=figures.median_completion,
        not_started_count=figures.not_started_count,
        complete_count=figures.complete_count,
    )


def build_mark_moderation_records(
    moderations: list[MarkModeration],
    roster: CohortRoster,
    catalogue: CourseCatalogue,
    forms: FormProgressIndex,
    questions: QuestionIndex,
) -> tuple[MarkModerationRecord, ...]:
    """One record per current mark moderation of a sitting in the report, ordered
    by learner, quiz, attempt and question number.

    A sitting whose learner is no longer on the roster has no row in the report,
    so its mark moderation has none either.
    """
    numbers_by_pair = {
        key: attempt_numbers([row.pk for row in rows])
        for key, rows in forms.completed_attempts_by_learner_form.items()
    }
    keyed: list[tuple[tuple[tuple[str, str], str, int, int], MarkModerationRecord]] = []
    for moderation in moderations:
        learner_id, form_id = forms.learner_form_by_attempt_id[
            moderation.form_progress_id
        ]
        learner = roster.learners_by_id.get(learner_id)
        if learner is None:
            continue
        record = MarkModerationRecord(
            learner_name=learner.display_name,
            quiz_title=catalogue.forms_by_id[form_id].title,
            attempt_number=numbers_by_pair[(learner_id, form_id)][
                moderation.form_progress_id
            ],
            question_number=questions.number_by_id[moderation.question_id],
            system_mark=moderation.system_mark,
            moderated_mark=moderation.awarded,
            moderator_label=moderation.moderator_label,
            moderated_at=moderation.created_at,
            reason=moderation.reason,
        )
        keyed.append(
            (
                (
                    roster.sort_key_by_id[learner_id],
                    record.quiz_title,
                    record.attempt_number,
                    record.question_number,
                ),
                record,
            )
        )
    return tuple(record for _key, record in sorted(keyed, key=lambda pair: pair[0]))


def gather_cohort_report_data(
    cohort_id: str,
    site_id: int,
    *,
    requested_by_name: str = "",
    pdf_detail: bool = True,
) -> CohortReportData:
    """Assemble one cohort's report data with a fixed number of batched queries.

    No query runs inside a per-learner or per-question loop — every id list is
    collected up front and every downstream lookup reads from an in-memory map
    built from a batched queryset. Each loader below runs once, in this order,
    so the query total is fixed by the cohort's course structure and never by
    how many learners or questions it has.

    `pdf_detail=False` leaves out the one thing only the PDF draws: the
    organisation logo (a storage read and a base64 encode that would otherwise
    sit in every cached copy). Every figure, row and confusion block is the same
    either way.
    """
    now = timezone.now()

    core = _load_progress_core(cohort_id, site_id)
    cohort, registrations, roster = core.cohort, core.registrations, core.roster
    catalogue, progress = core.catalogue, core.progress
    first_attempt_ids = load_first_attempt_ids(
        site_id, core.run_registrations, roster.learner_ids, catalogue.quiz_form_ids
    )
    questions = build_question_index(
        *load_quiz_questions(site_id, catalogue.quiz_form_ids)
    )
    mark_moderations = load_current_mark_moderations(
        site_id, progress.forms.completed_attempt_ids
    )
    sat = build_sat_questions(
        questions,
        progress.forms,
        load_selected_options_by_pair(
            site_id, progress.forms.completed_attempt_ids, questions.question_ids
        ),
        awarded_by_pair(mark_moderations),
    )
    distractors_by_question = index_distractors(
        load_distractor_rows(site_id, questions.question_ids, first_attempt_ids),
        questions,
    )

    tallies = tally_quiz_answers(sat, first_attempt_ids)
    confusions_by_quiz = build_confusions_by_quiz(
        catalogue.quiz_form_ids, questions, tallies, distractors_by_question
    )

    course_sections = [
        _build_course_section(
            reg,
            roster,
            catalogue,
            progress,
            confusions_by_quiz,
            config.REPORTS_MAX_QUIZ_COLUMNS,
            now,
            core.restarted_course_ids,
        )
        for reg in registrations
    ]
    learner_details = [
        _build_learner_detail(
            learner_id,
            roster,
            catalogue,
            progress,
            now,
            core.restarted_course_ids,
        )
        for learner_id in roster.learner_ids
    ]
    figures = cohort_figures(learner_details)

    return CohortReportData(
        cohort_name=cohort.name,
        footer_cohort_name=_truncate_to_budget(cohort.name, FOOTER_COHORT_MAX_CHARS),
        organisation=OrganisationBrand(
            name=cohort.organisation.name,
            logo_data_uri=load_organisation_logo_data_uri(cohort.organisation)
            if pdf_detail
            else None,
            wordmark_size_class=_wordmark_size_class(cohort.organisation.name),
            wordmark_name=_truncate_to_budget(
                cohort.organisation.name, WORDMARK_CONDENSED_MAX_CHARS
            ),
            footer_name=_truncate_to_budget(
                cohort.organisation.name, FOOTER_ORGANISATION_MAX_CHARS
            ),
        ),
        site_name=resolve_site_name(site_id),
        show_powered_by=not cohort.organisation.is_default,
        generated_at=now,
        requested_by_name=requested_by_name,
        courses=course_sections,
        learners=learner_details,
        attention_list=figures.attention_list,
        cohort_size=figures.cohort_size,
        median_completion=figures.median_completion,
        not_started_count=figures.not_started_count,
        complete_count=figures.complete_count,
        mark_moderation_records=(
            build_mark_moderation_records(
                mark_moderations, roster, catalogue, progress.forms, questions
            )
            if pdf_detail
            else ()
        ),
    )


@dataclasses.dataclass(frozen=True)
class CourseRiskInput:
    """One course's view of a learner, in the shape the at-risk rules read."""

    has_any_progress: bool
    completed_item_count: int
    total_item_count: int
    last_completed_at: datetime | None
    report_generated_at: datetime
    quiz_results: list[QuizResult]


def active_registrations(
    learner: Learner,
) -> list[LearnerCourseRegistration | CohortCourseRegistration]:
    """The learner's current runs: their active individual registrations that a
    restart has not superseded, then the active registrations of their active
    cohorts that no restart registration has replaced, read from prefetched
    relations only.

    The individual registrations must be prefetched whole, inactive and
    superseded rows included: a restart registration is the learner's run of
    its course even when it is deactivated or has itself been restarted, and
    the cohort registration it replaced is only known by its
    `previous_cohort_registration_id`.
    """
    individual = list(learner.learnercourseregistration_set.all())
    replaced_cohort_registration_ids = {
        registration.previous_cohort_registration_id
        for registration in individual
        if registration.previous_cohort_registration_id is not None
    }
    restarted_course_ids = {
        registration.course_id
        for registration in individual
        if registration.superseded_at is None
        and registration.start_reason == RunStartReason.RESTARTED
    }
    registrations: list[LearnerCourseRegistration | CohortCourseRegistration] = [
        registration
        for registration in individual
        if registration.is_active and registration.superseded_at is None
    ]
    for membership in learner.cohortmembership_set.all():
        if membership.cohort.is_active:
            registrations.extend(
                registration
                for registration in membership.cohort.course_registrations.all()
                if registration.pk not in replaced_cohort_registration_ids
                and registration.course_id not in restarted_course_ids
            )
    return registrations


def _record_id_by_registration(
    rows: Iterable[tuple[UUID, UUID | None, UUID | None]],
) -> dict[UUID, UUID]:
    """Each registration's course progress record id, from
    (record id, cohort registration id, learner registration id) rows."""
    record_ids: dict[UUID, UUID] = {}
    for record_id, cohort_registration_id, learner_registration_id in rows:
        registration_id = cohort_registration_id or learner_registration_id
        if registration_id is not None:
            record_ids[registration_id] = record_id
    return record_ids


def _load_course_inputs(
    registrations: Sequence[LearnerCourseRegistration | CohortCourseRegistration],
    learner_ids: list[UUID],
    site_id: int,
) -> tuple[CourseCatalogue, ProgressIndex]:
    # One registration per course, so each course is traversed once.
    one_per_course = list({r.course_id: r for r in registrations}.values())
    catalogue = build_course_catalogue(one_per_course)
    progress = load_progress_index(
        site_id, registrations, learner_ids, catalogue, keyed_by="course_progress"
    )
    return catalogue, progress


def _run_labels(
    current: Sequence[LearnerCourseRegistration | CohortCourseRegistration],
    earlier: Sequence[LearnerCourseRegistration | CohortCourseRegistration] = (),
    restart_registrations: Sequence[LearnerCourseRegistration] = (),
    inactive: Sequence[LearnerCourseRegistration] = (),
) -> dict[UUID, RunLabel]:
    """Each registration's place among the learner's runs of its course.

    A run is closed by its own `superseded_at`, or, for a cohort run, by the
    moment the restart registration that follows it was made. Those come from
    `restart_registrations` as well as from the runs listed, since a cohort
    run's closing restart registration may be inactive and so not listed.
    Whether a run is current is the caller's word for the same reason.
    An `inactive` registration is neither current nor an earlier run: it
    is numbered along its chain but does not by itself make the course a
    course with several runs.
    """
    registrations = [*current, *earlier, *inactive]
    current_ids = {registration.pk for registration in current}
    numbers = run_numbers(registrations)
    followed_at: dict[UUID, datetime] = {}
    for registration in [*registrations, *restart_registrations]:
        if isinstance(registration, LearnerCourseRegistration):
            previous_id = (
                registration.previous_learner_registration_id
                or registration.previous_cohort_registration_id
            )
            if previous_id is not None:
                followed_at[previous_id] = registration.registered_at
    # Only a restart makes a second run. A course held both individually and
    # through a cohort, with no restart, is one run listed twice.
    several_courses = {
        registration.course_id
        for registration in registrations
        if numbers[registration.pk] > 1
        or registration.pk in followed_at
        or (
            isinstance(registration, LearnerCourseRegistration)
            and registration.superseded_at is not None
        )
    } | {registration.course_id for registration in earlier}
    labels: dict[UUID, RunLabel] = {}
    for registration in registrations:
        if isinstance(registration, LearnerCourseRegistration):
            start_reason = registration.start_reason
            restart_reason = registration.restart_reason
            closed_at = registration.superseded_at
        else:
            start_reason = RunStartReason.REGISTERED
            restart_reason = ""
            closed_at = followed_at.get(registration.pk)
        labels[registration.pk] = RunLabel(
            is_current=registration.pk in current_ids,
            number=numbers[registration.pk],
            course_has_several_runs=registration.course_id in several_courses,
            start_reason=start_reason,
            restart_reason=restart_reason,
            started_at=registration.registered_at,
            closed_at=closed_at,
        )
    return labels


def _current_runs_with_earlier_after(
    current: Sequence[LearnerCourseRegistration | CohortCourseRegistration],
    earlier: Sequence[LearnerCourseRegistration | CohortCourseRegistration],
    labels: dict[UUID, RunLabel],
    inactive: Sequence[LearnerCourseRegistration] = (),
) -> list[LearnerCourseRegistration | CohortCourseRegistration]:
    """Each current run followed by its course's inactive registrations and
    then its earlier runs, newest first.

    A course with earlier runs but no current run on the list comes last, in
    title order, so its history is never dropped.
    """
    earlier_by_course: dict[
        UUID, list[LearnerCourseRegistration | CohortCourseRegistration]
    ] = defaultdict(list)
    for registration in sorted(
        earlier,
        key=lambda r: (labels[r.pk].number, labels[r.pk].started_at),
        reverse=True,
    ):
        earlier_by_course[registration.course_id].append(registration)
    inactive_by_course: dict[UUID, list[LearnerCourseRegistration]] = defaultdict(list)
    for registration in inactive:
        inactive_by_course[registration.course_id].append(registration)
    ordered: list[LearnerCourseRegistration | CohortCourseRegistration] = []
    for registration in current:
        ordered.append(registration)
        ordered.extend(inactive_by_course.pop(registration.course_id, []))
        ordered.extend(earlier_by_course.pop(registration.course_id, []))
    # A course with no current run still lists its inactive registrations and
    # earlier runs, in title order.
    leftover: dict[UUID, list[LearnerCourseRegistration | CohortCourseRegistration]] = (
        defaultdict(list)
    )
    for course_id, inactive_runs in inactive_by_course.items():
        leftover[course_id].extend(inactive_runs)
    for course_id, earlier_runs in earlier_by_course.items():
        leftover[course_id].extend(earlier_runs)
    for runs in sorted(leftover.values(), key=lambda r: r[0].course.title):
        ordered.extend(runs)
    return ordered


def _restart_registrations_of_cohort_runs(
    learner: Learner,
    earlier: Sequence[LearnerCourseRegistration | CohortCourseRegistration],
) -> list[LearnerCourseRegistration]:
    """The learner's restart registrations that closed the earlier cohort runs,
    active or not, in one query."""
    cohort_run_ids = [
        registration.pk
        for registration in earlier
        if isinstance(registration, CohortCourseRegistration)
    ]
    if not cohort_run_ids:
        return []
    return list(
        LearnerCourseRegistration.objects.filter(
            learner=learner, previous_cohort_registration_id__in=cohort_run_ids
        )
    )


def gather_learner_course_details(
    learner: Learner,
    registrations: Sequence[LearnerCourseRegistration | CohortCourseRegistration],
    site_id: int,
    earlier_registrations: Sequence[
        LearnerCourseRegistration | CohortCourseRegistration
    ] = (),
    inactive_registrations: Sequence[LearnerCourseRegistration] = (),
) -> list[LearnerCourseDetail]:
    """One entry per registration, keyed by the registration's course progress record.

    Each of `registrations` comes in the order given, followed by the
    `inactive_registrations` of its course and then its
    `earlier_registrations`, newest run first. An inactive registration is
    not current and is not counted as an earlier run. A learner holding
    one course through a cohort and individually has two records, and each
    registration reads only its own.
    """
    now = timezone.now()
    labels = _run_labels(
        registrations,
        earlier_registrations,
        _restart_registrations_of_cohort_runs(learner, earlier_registrations),
        inactive_registrations,
    )
    shown = _current_runs_with_earlier_after(
        registrations, earlier_registrations, labels, inactive_registrations
    )
    ids = _registration_ids(shown)
    record_id_by_registration = _record_id_by_registration(
        CourseProgress.objects.filter(
            _registration_filter("", ids, keep_closed=True),
            learner=learner,
            site_id=site_id,
        ).values_list("id", "cohort_registration_id", "learner_registration_id")
    )
    catalogue, progress = _load_course_inputs(shown, [learner.pk], site_id)
    learning_times = _learning_time_by_record(shown, record_id_by_registration)
    return [
        _build_course_detail(
            registration,
            record_id_by_registration.get(registration.pk),
            catalogue,
            progress,
            now,
            labels[registration.pk],
            learning_times.get(record_id_by_registration.get(registration.pk)),
        )
        for registration in shown
    ]


@dataclasses.dataclass(frozen=True)
class _LearningTime:
    """What the Learner Courses tab shows about learning time for one record."""

    learning_seconds: int
    quiz_minimum_seconds: int | None
    topic_learning_times: list[TopicLearningTime]
    part_learning_times: list[PartLearningTime]


def _quiz_minimum_to_show(course: Course, learning_seconds: int) -> int | None:
    """The lowest quiz minimum the learner's total has not reached, else the
    highest, else None. A course can hold several quizzes with different minimums,
    and the next one still closed is the one an educator asks about."""
    minimums = [
        minimum
        for item in course.collection_items_flat()
        if isinstance(item.child, Form)
        and (minimum := quiz_minimum_seconds(item.child)) is not None
    ]
    unmet = [minimum for minimum in minimums if minimum > learning_seconds]
    if unmet:
        return min(unmet)
    return max(minimums, default=None)


def _part_learning_times(
    course: Course, rows: list[TopicProgress], position: dict[UUID | None, int]
) -> list[PartLearningTime]:
    """One entry per part that has a minimum, in course order.

    Reads the course's memoized placements, so it adds no query per part.
    """
    seconds_by_placement = {
        row.collection_item_id: row.learning_seconds or 0 for row in rows
    }
    parts: list[PartLearningTime] = []
    for placement in live_collection_items(course):
        part = placement.child
        if not isinstance(part, CoursePart):
            continue
        minimum = part_minimum_seconds(course, part)
        if minimum is None:
            continue
        # A topic placed in two parts has a placement in each, and each
        # placement's time counts toward its own part. A retired topic's time
        # still counts, as it does for the part's minimum.
        ids = frozenset(item.pk for item in live_collection_items(part))
        parts.append(
            PartLearningTime(
                title=part.title,
                learning_seconds=sum(
                    seconds_by_placement.get(item.pk, 0)
                    for item in part.collection_items()
                ),
                minimum_seconds=minimum,
                collection_item_ids=ids,
                position=position.get(placement.pk, len(position)),
            )
        )
    return parts


def _learning_time_by_record(
    registrations: Sequence[LearnerCourseRegistration | CohortCourseRegistration],
    record_id_by_registration: dict[UUID, UUID],
) -> dict[UUID | None, _LearningTime]:
    """The learning time of each record whose course records it, in one query.

    A course that records nothing has no entry. Rows are listed in the course's
    placement order; a row whose placement is null or no longer live goes last,
    by title.
    """
    recording = {
        registration.pk: registration.course
        for registration in registrations
        if registration.pk in record_id_by_registration
        and is_recording_course(registration.course)
    }
    record_ids = [record_id_by_registration[pk] for pk in recording]
    rows_by_record: dict[UUID, list[TopicProgress]] = defaultdict(list)
    for row in TopicProgress.objects.filter(
        course_progress_id__in=record_ids
    ).select_related("topic"):
        rows_by_record[row.course_progress_id].append(row)
    result: dict[UUID | None, _LearningTime] = {}
    for registration_pk, course in recording.items():
        record_id = record_id_by_registration[registration_pk]
        position: dict[UUID | None, int] = {
            item.pk: index for index, item in enumerate(course.collection_items_flat())
        }
        rows = sorted(
            rows_by_record[record_id],
            key=lambda row: (
                position.get(row.collection_item_id, len(position)),
                row.topic.title if row.collection_item_id not in position else "",
            ),
        )
        total = sum(row.learning_seconds or 0 for row in rows)
        result[record_id] = _LearningTime(
            learning_seconds=total,
            quiz_minimum_seconds=_quiz_minimum_to_show(course, total),
            topic_learning_times=[
                TopicLearningTime(
                    title=row.topic.title,
                    learning_seconds=row.learning_seconds,
                    minimum_seconds=topic_minimum_seconds(row.topic),
                    completed_at=row.complete_time,
                    collection_item_id=row.collection_item_id,
                    position=position.get(row.collection_item_id, len(position)),
                )
                for row in rows
            ],
            part_learning_times=_part_learning_times(course, rows, position),
        )
    return result


def gather_course_details_for_learners(
    learners: Sequence[Learner], site_id: int
) -> dict[UUID, list[LearnerCourseDetail]]:
    """Each learner's course details, one per registration, for a whole page of
    learners in a fixed number of queries.

    Reads the registrations and course progress records the learners table
    prefetches, so it adds no query per learner.
    """
    now = timezone.now()
    registrations_by_learner = {
        learner.pk: active_registrations(learner) for learner in learners
    }
    every_registration = [
        registration
        for registrations in registrations_by_learner.values()
        for registration in registrations
    ]
    catalogue, progress = _load_course_inputs(
        every_registration, [learner.pk for learner in learners], site_id
    )
    details: dict[UUID, list[LearnerCourseDetail]] = {}
    for learner in learners:
        labels = _run_labels(registrations_by_learner[learner.pk])
        record_ids = _record_id_by_registration(
            (record.pk, record.cohort_registration_id, record.learner_registration_id)
            for record in learner.course_progress_records.all()
        )
        details[learner.pk] = [
            _build_course_detail(
                registration,
                record_ids.get(registration.pk),
                catalogue,
                progress,
                now,
                labels[registration.pk],
            )
            for registration in registrations_by_learner[learner.pk]
        ]
    return details


def _build_course_detail(
    registration: LearnerCourseRegistration | CohortCourseRegistration,
    record_id: UUID | None,
    catalogue: CourseCatalogue,
    progress: ProgressIndex,
    now: datetime,
    run: RunLabel,
    learning_time: _LearningTime | None = None,
) -> LearnerCourseDetail:
    items = catalogue.course_items[registration.course_id]
    retired_item_ids = catalogue.retired_item_ids_by_course[registration.course_id]
    uncounted_item_ids = catalogue.uncounted_item_ids_by_course[registration.course_id]
    quiz_forms = [
        item
        for item in items
        if isinstance(item, Form) and item.strategy == FormStrategy.QUIZ
    ]
    if record_id is None:
        # No course progress record yet: nothing to look up, so the entry is
        # built as not started rather than searching the indexes for nothing.
        completed_count, last_title, last_at = 0, None, None
        total_count = len(_counted_items(items, uncounted_item_ids))
        completed_items: list[CompletedItem] = []
        quiz_results: list[QuizResult] = []
        has_any_progress = False
    else:
        completed_count, total_count = _completion_counts(
            items, record_id, progress, uncounted_item_ids
        )
        last_title, last_at, _last_retired = _latest_completion(
            items, record_id, progress, retired_item_ids
        )
        completed_items = _completed_items(items, record_id, progress, retired_item_ids)
        quiz_results = [
            result
            for result in (
                _quiz_result_for(
                    record_id,
                    form,
                    progress.forms,
                    now=now,
                    judge_attempts=run.is_current and form.id not in retired_item_ids,
                )
                for form in quiz_forms
            )
            if result is not None
        ]
        has_any_progress = record_id in progress.learner_ids_with_any_progress
    passable_quiz_ids = {
        form.id
        for form in quiz_forms
        if form.quiz_pass_percentage is not None and form.id not in retired_item_ids
    }
    completion = _completion_percentage(completed_count, total_count)
    risk_input = CourseRiskInput(
        has_any_progress, completed_count, total_count, last_at, now, quiz_results
    )
    return LearnerCourseDetail(
        course_id=registration.course_id,
        course_title=registration.course.title,
        cohort_name=(
            registration.cohort.name
            if isinstance(registration, CohortCourseRegistration)
            else None
        ),
        completion_percentage=completion,
        has_any_progress=has_any_progress,
        completed_item_count=completed_count,
        total_item_count=total_count,
        completed_items=completed_items,
        quiz_results=quiz_results,
        last_completed_title=last_title,
        last_completed_at=last_at,
        # A flag on a retired course asks for action nobody can take any more.
        flags=[]
        if registration.course.is_retired
        else _evaluate_at_risk_flags(risk_input),
        progress_status=progress_status(completion, has_any_progress),
        run=run,
        registration_id=registration.pk,
        is_active=not (
            isinstance(registration, LearnerCourseRegistration)
            and not registration.is_active
            and registration.superseded_at is None
        ),
        course_progress_id=record_id,
        passable_quiz_count=len(passable_quiz_ids),
        passed_quiz_count=sum(
            1
            for result in quiz_results
            if result.passed and result.form_id in passable_quiz_ids
        ),
        learning_seconds=learning_time.learning_seconds if learning_time else None,
        quiz_minimum_seconds=(
            learning_time.quiz_minimum_seconds if learning_time else None
        ),
        topic_learning_times=learning_time.topic_learning_times
        if learning_time
        else [],
        part_learning_times=learning_time.part_learning_times if learning_time else [],
    )

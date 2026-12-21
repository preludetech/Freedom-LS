"""The cohort report's output contract: the frozen tree the render layer walks.

Nothing here touches the ORM. `freedom_ls.reports.indexes` runs the queries and
`freedom_ls.reports.gather` assembles these dataclasses from what it loads; the
render layer walks the result and never queries. Keeping the contract in its own
module is what lets the render layer and its tests depend on the shape without
pulling in the query layer.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Protocol
from uuid import UUID

from panel_framework.errors import PanelBodyTooLargeError

from freedom_ls.form_engine.models import CompletionReason
from freedom_ls.reports.statuses import ProgressStatus

if TYPE_CHECKING:
    from freedom_ls.learner_progress.attempts import AttemptDecision

ATTENTION_LIST_MAX = 12
CONFUSIONS_PER_QUIZ_MAX = 10
MIN_RESPONDENTS_FOR_PERCENTAGE = 10


def over_limit_reason(learner_count: int, limit: int) -> str:
    """Why a cohort has no report figures, after its name: it is over the learner limit."""
    return (
        f"has {learner_count} learners, over the report's "
        f"learner limit of {limit}, so it is not included."
    )


def over_limit_message(cohort_name: str, learner_count: int, limit: int) -> str:
    """Why a cohort has no report figures: it is over the report's learner limit."""
    return f"{cohort_name} {over_limit_reason(learner_count, limit)}"


class ReportTooLargeError(PanelBodyTooLargeError):
    """Raised when a cohort has more members than `config.REPORTS_MAX_LEARNERS`.

    Its message is the one every screen shows, including a failed PDF's
    stored error, and the figures travel with it for a screen that words
    the refusal differently.
    """

    def __init__(self, cohort_name: str, learner_count: int, limit: int) -> None:
        super().__init__(over_limit_message(cohort_name, learner_count, limit))
        self.cohort_name = cohort_name
        self.learner_count = learner_count
        self.limit = limit


@dataclasses.dataclass(frozen=True)
class QuizAttempt:
    """One completed sitting of a quiz."""

    form_progress_id: UUID
    attempt_number: int
    completed_at: datetime
    score: int | None
    max_score: int | None
    percentage: int | None
    passed: bool | None
    # The label the attempts table prints, not the stored value. Built per
    # instance, so the label is in the language active then, not at import.
    completion_reason: str = dataclasses.field(
        default_factory=lambda: str(CompletionReason.LEARNER_SUBMITTED.label)
    )
    # The label of what ended a disturbed sitting, and when; empty and None for
    # every sitting that was not disturbed.
    disturbance_kind: str = ""
    disturbed_at: datetime | None = None

    # A mark moderation separates the figures above from the system's own;
    # the system_* fields hold what the system scored before it.
    moderated: bool = False
    system_score: int | None = None
    system_max_score: int | None = None
    system_percentage: int | None = None
    system_passed: bool | None = None


@dataclasses.dataclass(frozen=True)
class QuizResult:
    form_id: UUID
    title: str
    latest_score: int | None
    latest_max_score: int | None
    latest_percentage: int | None
    passed: bool | None
    attempt_count: int
    completed_at: datetime | None
    # The quiz's pass mark, or None when the author set none; carried so an
    # attempts table can show what each score was measured against.
    pass_percentage: int | None
    # Chronological, oldest first, so a learner's own section can show whether
    # retries improved on the first sitting. Built from the same rows the
    # latest_* fields above are read from, so the two cannot disagree.
    attempts: list[QuizAttempt]
    # The learner's attempt status at this quiz, or None when the quiz is not
    # attempt-limited or the latest sitting's placement was removed.
    attempt_status: AttemptDecision | None = None
    # The placement `attempt_status` was judged at, so an action on the result
    # targets the quiz placement the status describes. None when it has no status.
    collection_item_id: UUID | None = None
    # The latest attempt's moderation and system figures, as on QuizAttempt.
    # A mark moderation separates the figures above from the system's own;
    # the system_* fields hold what the system scored before it.
    moderated: bool = False
    system_score: int | None = None
    system_max_score: int | None = None
    system_percentage: int | None = None
    system_passed: bool | None = None
    # The latest sitting a course restart did not end. A restart closes the open
    # sitting with whatever it held, which says nothing about the learner, so the
    # at-risk rule reads these rather than completed_at and passed.
    counted_completed_at: datetime | None = None
    counted_passed: bool | None = None

    @property
    def best_percentage(self) -> int | None:
        """The highest percentage among the attempts, or None when none of
        them has a score to read."""
        return max(
            (a.percentage for a in self.attempts if a.percentage is not None),
            default=None,
        )


@dataclasses.dataclass(frozen=True)
class CorrectOption:
    """One option the author marked correct on a question."""

    text: str
    # The option is one a content save retired. It is still listed, since a
    # sitting served before the save was offered it, and the flag rides on the
    # option because a live option and a retired one can share a text.
    retired: bool = False


@dataclasses.dataclass(frozen=True)
class CompletedItem:
    title: str
    completed_at: datetime
    is_quiz: bool
    # The item is one a content save retired. It stays listed so recorded
    # progress is still readable, but it counts toward no completion figure.
    retired: bool = False


@dataclasses.dataclass(frozen=True)
class QuizColumn:
    form_id: UUID
    title: str
    abbreviation: str
    pass_percentage: int | None
    # The quiz is one a content save retired. Its column stays so recorded
    # results are still readable, but it counts toward no completion figure.
    retired: bool = False


@dataclasses.dataclass(frozen=True)
class LearnerRow:
    learner_id: UUID
    full_name: str
    completion_percentage: int
    has_any_progress: bool
    completed_item_count: int
    total_item_count: int
    last_completed_title: str | None
    last_completed_at: datetime | None
    quiz_cells: dict[UUID, QuizResult | None]
    # The last item completed is one a content save retired.
    last_completed_retired: bool = False
    # The figures are those of a run staff restarted off the cohort's own run.
    restarted: bool = False


@dataclasses.dataclass(frozen=True)
class SummaryRow:
    learner_id: UUID
    full_name: str
    completion_percentage: int
    has_any_progress: bool
    completed_item_count: int
    total_item_count: int
    last_completed_title: str | None
    last_completed_at: datetime | None
    # One entry per quiz in the owning SummaryTable, in the same order.
    cells: list[QuizResult | None]
    # The last item completed is one a content save retired.
    last_completed_retired: bool = False
    # The figures are those of a run staff restarted off the cohort's own run.
    restarted: bool = False


@dataclasses.dataclass(frozen=True)
class SummaryTable:
    quizzes: list[QuizColumn]
    rows: list[SummaryRow]
    continued: bool


@dataclasses.dataclass(frozen=True)
class AtRiskFlag:
    rule_id: str
    label: str
    reason: str
    # A role token name, so the report can weight a badge by how serious the
    # flag is. Read off the rule with a fallback, never required of it — see
    # where the flags are built.
    severity: str
    # False when the reason only restates the label, so a screen that shows the
    # label as a badge can leave the reason out.
    reason_adds_information: bool = True


@dataclasses.dataclass(frozen=True)
class RunLabel:
    """Where one registration sits among the learner's runs of its course."""

    is_current: bool
    number: int
    course_has_several_runs: bool
    start_reason: str  # a RunStartReason value
    restart_reason: str  # "" unless the run is a restart registration
    started_at: datetime
    # `superseded_at`, or when the restart registration that follows a cohort
    # run was made. None while the run is current.
    closed_at: datetime | None


@dataclasses.dataclass(frozen=True)
class TopicLearningTime:
    """The learning time recorded on one topic placement of a learner's course."""

    title: str
    learning_seconds: int | None  # None: nothing was recorded for this placement
    minimum_seconds: int | None
    completed_at: datetime | None
    # None: the row lost its placement, so it belongs to no part.
    collection_item_id: UUID | None = None
    # Index of the placement among the course's placements in course order;
    # past every placement when the row lost its own.
    position: int = 0


@dataclasses.dataclass(frozen=True)
class PartLearningTime:
    """The learning time recorded across one course part's topic placements,
    against the part's minimum."""

    title: str
    learning_seconds: int
    minimum_seconds: int
    # Placement pks of the part's own items, so the panel can put the part's
    # row just before its topics.
    collection_item_ids: frozenset[UUID]
    # Index of the part's own placement among the course's placements in course
    # order, so a part with no topic rows still lands in course order.
    position: int = 0


@dataclasses.dataclass(frozen=True)
class LearnerCourseDetail:
    """One course registration as the learner drill-down shows it."""

    course_id: UUID
    course_title: str
    cohort_name: str | None  # None for an individual registration
    completion_percentage: int
    has_any_progress: bool
    completed_item_count: int
    total_item_count: int
    completed_items: list[CompletedItem]
    quiz_results: list[QuizResult]
    last_completed_title: str | None
    last_completed_at: datetime | None
    flags: list[AtRiskFlag]
    progress_status: ProgressStatus
    run: RunLabel
    # The registration this entry was built from.
    registration_id: UUID | None = None
    # False for an individual registration that is deactivated and not
    # superseded. A superseded one is an earlier run whatever its flag says.
    is_active: bool = True
    # The registration's course progress record, or None when the learner
    # has not started the course and so has none.
    course_progress_id: UUID | None = None
    # Of the course's live quizzes that have a pass mark: how many there are,
    # and how many the learner's latest attempt passed.
    passable_quiz_count: int = 0
    passed_quiz_count: int = 0
    # None: the course sets no minimum, so no time is recorded for it.
    learning_seconds: int | None = None
    quiz_minimum_seconds: int | None = None
    topic_learning_times: list[TopicLearningTime] = dataclasses.field(
        default_factory=list
    )
    part_learning_times: list[PartLearningTime] = dataclasses.field(
        default_factory=list
    )

    @property
    def has_reportable_activity(self) -> bool:
        """Whether the learner has finished an item, sat a quiz or has learning
        time recorded on the course.

        Wider than a progress status past not started: a failed quiz sitting
        completes nothing, yet it is an attempt someone has to be able to open,
        and time on an unfinished topic is learning time an educator reads.
        """
        return bool(
            self.completed_items or self.quiz_results or self.topic_learning_times
        )


@dataclasses.dataclass(frozen=True)
class LearnerDetail:
    learner_id: UUID
    full_name: str
    sort_key: tuple[str, str]
    completion_percentage: int
    completed_item_count: int
    total_item_count: int
    last_completed_title: str | None
    last_completed_at: datetime | None
    has_any_progress: bool
    completed_items: list[CompletedItem]
    quiz_results: list[QuizResult]
    # The single instant the whole report is evaluated against, carried on
    # every learner so at-risk rules (freedom_ls.reports.at_risk) never
    # call timezone.now() themselves — see AtRiskRule.evaluate().
    report_generated_at: datetime
    flags: list[AtRiskFlag]
    # At least one course's figures are those of a run staff restarted off the
    # cohort's own run.
    restarted: bool = False

    @property
    def has_reportable_activity(self) -> bool:
        """Whether the learner's own section has a body to draw.

        Narrower than `has_any_progress`, which is true the moment a progress
        row exists: a learner who opened a topic without finishing it has a row
        but nothing to print, and the section must say so rather than end.
        """
        return bool(self.completed_items or self.quiz_results)


# One wrong option's tally in a confusion row: its text, how many first attempts
# chose it, and whether a content save has retired it. The flag rides on the row
# because a live option and a retired one can share a text.
type Distractor = tuple[str, int, bool]


@dataclasses.dataclass(frozen=True)
class QuizConfusion:
    question_number: int
    question_text: str
    respondent_count: int
    wrong_count: int
    show_percentage: bool
    # Populated only when show_percentage is True, None otherwise -- keeping
    # the threshold invariant in one place (the confusion block builder) rather
    # than leaving templates to compute a percentage themselves.
    wrong_percentage: int | None
    distractors: list[Distractor]
    correct_options: list[CorrectOption]
    question_retired: bool = False


@dataclasses.dataclass(frozen=True)
class ConfusionBlock:
    questions: list[QuizConfusion]
    shown: int
    total: int


class FlaggedLearnerLike(Protocol):
    """What the attention list reads off a learner row, whichever gather built it."""

    @property
    def completion_percentage(self) -> int: ...
    @property
    def has_any_progress(self) -> bool: ...
    @property
    def flags(self) -> Sequence[AtRiskFlag]: ...


@dataclasses.dataclass(frozen=True)
class LearnerSummary:
    """One learner's progress figures and flags, without the report-only detail."""

    learner_id: UUID
    full_name: str
    sort_key: tuple[str, str]
    completion_percentage: int
    has_any_progress: bool
    last_completed_title: str | None
    last_completed_at: datetime | None
    flags: list[AtRiskFlag]


@dataclasses.dataclass(frozen=True)
class AttentionList[LearnerT: FlaggedLearnerLike]:
    learners: list[LearnerT]
    shown: int
    total: int


@dataclasses.dataclass(frozen=True)
class CourseSection:
    course_id: UUID
    title: str
    is_active: bool
    item_count: int
    quizzes: list[QuizColumn]
    learner_rows: list[LearnerRow]
    # `quizzes` chunked at config.REPORTS_MAX_QUIZ_COLUMNS, so a wide course
    # splits across several tables instead of overflowing the landscape page.
    # Always at least one table, even for a course with no quizzes at all.
    summary_tables: list[SummaryTable]
    confusions_by_quiz: dict[UUID, ConfusionBlock]
    # The course is one a content save retired. Its section stays so recorded
    # progress is still readable.
    retired: bool = False
    # When the course was retired. A retired course's figures are read as of this
    # moment, so the report states it beside the course heading.
    retired_at: datetime | None = None


@dataclasses.dataclass(frozen=True)
class OrganisationBrand:
    """The organisation's identity as the report renders it — resolved, never a model."""

    # The full name, as the cover metadata list states it.
    name: str
    # A base64 `data:` URI, or None when there is no usable logo and the
    # wordmark stands in its place.
    logo_data_uri: str | None
    # "full" | "condensed" — meaningful only when logo_data_uri is None.
    wordmark_size_class: str
    # The name at the length the cover wordmark slot can hold.
    wordmark_name: str
    # The name at the length the footer identity line's first line can hold,
    # which is shorter still.
    footer_name: str


@dataclasses.dataclass(frozen=True)
class MarkModerationRecord:
    """One question's current mark moderation, as the PDF's record prints it."""

    learner_name: str
    quiz_title: str
    attempt_number: int
    question_number: int
    # True is one point, False none.
    system_mark: bool
    moderated_mark: bool
    moderator_label: str
    moderated_at: datetime
    reason: str


@dataclasses.dataclass(frozen=True)
class CohortReportData:
    cohort_name: str
    # The same name at the length the footer identity line's second line can
    # hold, where it sets beside the document label.
    footer_cohort_name: str
    # Which organisation's cohort this is, and the brand the document leads
    # with. Cohort names are unique per organisation rather than per site, so
    # the name alone does not identify a cohort on a site running more than one.
    organisation: OrganisationBrand
    # Who the report is from: the tenant's own display name.
    site_name: str
    # Whether the platform's "Powered by" attribution mark is drawn. A fact
    # about the platform rather than about the organisation, so it sits here
    # and not on the brand: a site's own house organisation is already the
    # platform, and marking it as powered by itself says the same thing twice.
    show_powered_by: bool
    generated_at: datetime
    requested_by_name: str
    courses: list[CourseSection]
    learners: list[LearnerDetail]
    attention_list: AttentionList[LearnerDetail]
    cohort_size: int
    median_completion: int
    not_started_count: int
    complete_count: int
    # Only the PDF prints these, so the screen gather leaves it empty.
    mark_moderation_records: tuple[MarkModerationRecord, ...] = ()


@dataclasses.dataclass(frozen=True)
class CohortProgressData:
    """The cohort's progress figures and at-risk flags, without the answer data."""

    cohort_id: UUID
    cohort_name: str
    generated_at: datetime
    learners: list[LearnerSummary]
    attention_list: AttentionList[LearnerSummary]
    cohort_size: int
    mean_completion: int | None
    median_completion: int
    not_started_count: int
    complete_count: int

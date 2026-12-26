"""The learner course page: one learner on one course.

The page is keyed by the course progress record. It is reached from the
course name on the learner's Courses tab, so the section has no list and
stays out of the menu.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from functools import cached_property
from typing import Literal, cast
from uuid import UUID

from panel_framework.actions import PanelAction
from panel_framework.context import PanelContext
from panel_framework.panels import DataTablePanel, Panel, PanelStack
from panel_framework.quick_view import QuickView
from panel_framework.scoping import ScopeDenied
from panel_framework.tables import BadgeColumn, Column, DataTable
from panel_framework.views import InstanceView, ListViewConfig, StatusBadge

from django.db.models import Model
from django.http import HttpRequest

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.capabilities import VIEW_DEADLINES
from freedom_ls.deadlines.resolver import course_deadlines
from freedom_ls.educator_interface.contributions import (
    LEARNER_COURSE_REGISTRATION_ACTIONS,
)
from freedom_ls.educator_interface.events import (
    LEARNER_CHANGED,
    REGISTRATION_CHANGED,
)
from freedom_ls.educator_interface.panels.common.attempt_status import (
    AttemptStatusLines,
    attempt_status_lines,
)
from freedom_ls.educator_interface.panels.common.badges import active_status_badge
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
    OrganisationSectionConfig,
)
from freedom_ls.educator_interface.panels.common.tables import _interface_link
from freedom_ls.educator_interface.panels.learner.course_registration_actions import (
    DeactivateCourseRegistration,
    ReactivateCourseRegistration,
    RestartCourseRun,
)
from freedom_ls.educator_interface.panels.learner.deadlines import (
    LearnerCourseDeadlinesPanel,
    LearnerCourseExtensionsPanel,
    LearnerCoursePausePanel,
)
from freedom_ls.educator_interface.panels.learner.extra_attempts_actions import (
    GiveExtraAttemptsOnCourse,
    RevokeExtraAttempts,
    offered_at_standing,
    run_extra_attempts_entries,
    run_standings,
)
from freedom_ls.educator_interface.panels.learner.quick_view import (
    visible_earlier_runs,
    visible_registrations_with_progress,
)
from freedom_ls.educator_interface.panels.learner.quiz_attempt import (
    MODERATED_BADGE,
    openable_form_answer_ids,
    openable_sitting_ids,
)
from freedom_ls.educator_interface.paths import interface_path
from freedom_ls.form_engine.models import FormProgress, FormStrategy
from freedom_ls.learner_management.capabilities import can
from freedom_ls.learner_management.models import (
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import learners_visible_to
from freedom_ls.learner_progress.attempts import AttemptStanding
from freedom_ls.learner_progress.learning_time import learning_duration_text
from freedom_ls.learner_progress.models import (
    AutoExit,
    CourseProgress,
    ExtraAttemptEntry,
)
from freedom_ls.learner_progress.queries import (
    LearnerRegistrationProgress,
    inactive_registrations_for_learner,
)
from freedom_ls.reports.gather import gather_learner_course_details
from freedom_ls.reports.report_data import (
    CompletedItem,
    LearnerCourseDetail,
    PartLearningTime,
    QuizAttempt,
    QuizResult,
    TopicLearningTime,
)

REMOVED_PAGE_LABEL = "Removed page"

__all__ = [
    "ExtraAttemptsRow",
    "LearnerCourseCompletedItemsPanel",
    "LearnerCourseConfig",
    "LearnerCourseExtraAttemptsPanel",
    "LearnerCourseExtraAttemptsTable",
    "LearnerCourseFacts",
    "LearnerCourseFiguresPanel",
    "LearnerCourseInstanceView",
    "LearnerCourseLearningTimePanel",
    "LearnerCourseLearningTimeTable",
    "LearnerCourseQuickView",
    "LearnerCourseQuizResultsPanel",
    "LearnerCourseQuizTable",
    "LearnerCourseRegistrationPanel",
    "LearnerCourseStack",
    "LearningTimeRow",
    "QuizResultRow",
    "learner_course_facts",
    "learning_time_rows",
    "quiz_result_rows",
]


@dataclass(frozen=True)
class LearnerCourseFacts:
    """What every part of the page reads: who, on which course, through
    which registration, and the figures gathered for that registration."""

    learner: Learner
    course: Course
    cohort_name: str | None
    detail: LearnerCourseDetail
    # The registrations the learner's Courses tab shows this educator, kept
    # so the attempts check does not load them again.
    shown: Sequence[LearnerRegistrationProgress]


_FACTS_CACHE_ATTR = "_learner_course_facts_cache"


def learner_course_facts(
    record: CourseProgress, request: OrganisationScopedRequest
) -> LearnerCourseFacts | None:
    """The page's facts, or None when this educator may not open the record:
    its learner is not one they see in this organisation, or its run is not
    among those the learner's Courses tab shows them: current, under an
    inactive individual registration, or earlier.

    Cached on the record, so the authorisation, header, panels and quick view
    of one request share a single lookup.
    """
    if _FACTS_CACHE_ATTR in record.__dict__:
        return cast("LearnerCourseFacts | None", record.__dict__[_FACTS_CACHE_ATTR])
    record.__dict__[_FACTS_CACHE_ATTR] = facts = _load_facts(record, request)
    return facts


def _load_facts(
    record: CourseProgress, request: OrganisationScopedRequest
) -> LearnerCourseFacts | None:
    learner = (
        learners_visible_to(request.user, request.organisation, include_inactive=True)
        .select_related("user", "organisation")
        .filter(pk=record.learner_id)
        .first()
    )
    if learner is None:
        return None
    registration_id = record.cohort_registration_id or record.learner_registration_id
    current = visible_registrations_with_progress(learner, request)
    entry = next(
        (entry for entry in current if entry.registration.pk == registration_id), None
    )
    if entry is not None:
        (detail,) = gather_learner_course_details(
            learner, [entry.registration], learner.site_id
        )
        return LearnerCourseFacts(
            learner=learner,
            course=entry.course,
            cohort_name=detail.cohort_name,
            detail=detail,
            shown=current,
        )
    inactive = next(
        (
            entry
            for entry in inactive_registrations_for_learner(learner)
            if entry.registration.pk == registration_id
        ),
        None,
    )
    return _past_run_facts(record, learner, current, inactive, request)


def _past_run_facts(
    record: CourseProgress,
    learner: Learner,
    current: Sequence[LearnerRegistrationProgress],
    inactive: LearnerRegistrationProgress | None,
    request: OrganisationScopedRequest,
) -> LearnerCourseFacts | None:
    """The facts of a run that is not current: one under an inactive individual
    registration, or an earlier run the Courses tab lists. None when the record
    is neither.

    The course's current runs are gathered with its past ones so each run is
    numbered as the Courses tab numbers it, and the detail is picked by its
    record, since one course can have several earlier runs.
    """
    earlier = visible_earlier_runs(learner, request)
    course_earlier = [entry for entry in earlier if entry.course.pk == record.course_id]
    if not course_earlier and inactive is None:
        return None
    course_current = [
        entry.registration for entry in current if entry.course.pk == record.course_id
    ]
    detail = next(
        (
            detail
            for detail in gather_learner_course_details(
                learner,
                course_current,
                learner.site_id,
                [entry.registration for entry in course_earlier],
                [cast(LearnerCourseRegistration, inactive.registration)]
                if inactive
                else [],
            )
            if detail.course_progress_id == record.pk and not detail.run.is_current
        ),
        None,
    )
    if detail is None:
        return None
    course = inactive.course if inactive else course_earlier[0].course
    return LearnerCourseFacts(
        learner=learner,
        course=course,
        cohort_name=detail.cohort_name,
        detail=detail,
        # Attempts open only from current and earlier runs, so an inactive
        # registration is not counted as shown.
        shown=[*current, *earlier],
    )


def _facts(instance: Model | None, request: HttpRequest) -> LearnerCourseFacts:
    """The facts of a record that passed `authorise_instance`."""
    facts = learner_course_facts(
        cast(CourseProgress, instance), cast(OrganisationScopedRequest, request)
    )
    if facts is None:
        raise ScopeDenied
    return facts


def _authorised_facts(instance: Model) -> LearnerCourseFacts:
    """The facts `authorise_instance` cached on the record, for the page
    header, which has no request to load them with. Raises ValueError for a
    record that never passed `authorise_instance`."""
    facts = instance.__dict__.get(_FACTS_CACHE_ATTR)
    if not isinstance(facts, LearnerCourseFacts):
        raise ValueError(f"Course progress record {instance.pk} was not authorised")
    return facts


def _percentage_text(percentage: int | None) -> str:
    return "" if percentage is None else f"{percentage}%"


@dataclass(frozen=True)
class QuizResultRow:
    """One row of the Quiz results table: a quiz, or one attempt at it. A
    quiz row holds its attempts in `children`, oldest first."""

    kind: Literal["quiz", "attempt"]
    title: str
    # The percentage the Latest column shows: the latest attempt's for a
    # quiz, its own for an attempt.
    percentage: int | None
    completed_at: datetime | None
    passed: bool | None
    attempt_status_lines: AttemptStatusLines | None = None
    best: str = ""
    pass_mark: str = ""
    # An attempt's marks, shown beside its percentage.
    score: int | None = None
    max_score: int | None = None
    # The attempt review page, empty when the educator may not open it.
    attempt_url: str = ""
    quiz_title: str = ""
    # Whether a mark moderation separates the figures above from the
    # system's, and what the system scored before it, as the cell prints it.
    moderated: bool = False
    system_text: str = ""
    children: tuple[QuizResultRow, ...] = ()
    # The placement the Give extra attempts button acts on, empty when the
    # viewer may not give extra attempts at this quiz.
    give_placement_id: UUID | None = None

    @property
    def moderated_badge(self) -> StatusBadge | None:
        return MODERATED_BADGE if self.moderated else None

    @property
    def percentage_text(self) -> str:
        text = _percentage_text(self.percentage)
        if text and self.score is not None and self.max_score is not None:
            return f"{text} ({self.score}/{self.max_score})"
        return text


def _system_marks_text(attempt: QuizAttempt) -> str:
    if attempt.system_score is None or attempt.system_max_score is None:
        return ""
    return f"{attempt.system_score}/{attempt.system_max_score}"


def _quiz_row(
    quiz: QuizResult,
    attempt_urls: dict[object, str],
    give_placement_id: UUID | None = None,
) -> QuizResultRow:
    return QuizResultRow(
        give_placement_id=give_placement_id,
        kind="quiz",
        title=quiz.title,
        percentage=quiz.latest_percentage,
        completed_at=quiz.completed_at,
        passed=quiz.passed,
        attempt_status_lines=attempt_status_lines(
            quiz.attempt_status, quiz.attempt_count
        ),
        moderated=quiz.moderated,
        system_text=_percentage_text(quiz.system_percentage),
        best=_percentage_text(quiz.best_percentage),
        pass_mark="—" if quiz.pass_percentage is None else f"{quiz.pass_percentage}%",
        children=tuple(
            QuizResultRow(
                kind="attempt",
                title=f"Attempt {attempt.attempt_number}",
                percentage=attempt.percentage,
                completed_at=attempt.completed_at,
                passed=attempt.passed,
                score=attempt.score,
                max_score=attempt.max_score,
                moderated=attempt.moderated,
                system_text=_system_marks_text(attempt),
                attempt_url=attempt_urls.get(attempt.form_progress_id, ""),
                quiz_title=quiz.title,
            )
            for attempt in quiz.attempts
        ),
    )


def _give_placement_id(
    quiz: QuizResult,
    facts: LearnerCourseFacts,
    request: OrganisationScopedRequest,
    standings: dict[UUID, AttemptStanding],
) -> UUID | None:
    """The quiz's placement when the viewer may give extra attempts there: the
    run is current and the offer rule passes for the placement's standing."""
    placement_id = quiz.collection_item_id
    if placement_id is None or not facts.detail.run.is_current:
        return None
    if offered_at_standing(
        standings.get(placement_id), cast(User, request.user), facts.learner
    ):
        return placement_id
    return None


def quiz_result_rows(
    facts: LearnerCourseFacts,
    request: OrganisationScopedRequest,
    standings: dict[UUID, AttemptStanding],
) -> list[QuizResultRow]:
    """One row per quiz the learner has attempted, a quiz whose latest
    attempt failed first, each holding its attempts. `standings` are the
    run's, which say where extra attempts can be given."""
    quizzes = facts.detail.quiz_results
    openable = openable_sitting_ids(
        request,
        [attempt.form_progress_id for quiz in quizzes for attempt in quiz.attempts],
        shown_registrations={facts.learner.pk: facts.shown},
    )
    attempt_urls: dict[object, str] = {
        pk: interface_path(request.organisation, f"quiz-attempts/{pk}")
        for pk in openable
    }
    # A stable sort: quizzes keep the course's order within each group.
    ordered = sorted(quizzes, key=lambda quiz: quiz.passed is not False)
    return [
        _quiz_row(
            quiz, attempt_urls, _give_placement_id(quiz, facts, request, standings)
        )
        for quiz in ordered
    ]


def _result_badge(row: object) -> StatusBadge | None:
    passed = cast(QuizResultRow, row).passed
    if passed is None:
        return None
    return (
        StatusBadge("success", "Passed") if passed else StatusBadge("error", "Failed")
    )


def shows_paused(ctx: PanelContext, detail: LearnerCourseDetail) -> bool:
    """Whether the viewer is told the course is paused: only those who may see
    deadlines are, and only on a current run. The deadlines are shared with the
    Deadlines panel, which reads them too."""
    record = cast(CourseProgress, ctx.instance)
    return (
        detail.run.is_current
        and can(ctx.request.user, VIEW_DEADLINES, record.learner)
        and ctx.once(
            ("course_deadlines", record.pk), lambda: course_deadlines(record)
        ).pause
        is not None
    )


class LearnerCourseFiguresPanel(Panel):
    """The status and at-risk badges the Courses tab row shows, above the
    course's four figures."""

    model = CourseProgress
    title = "Progress"
    template_name = "educator_interface/panels/learner_course_figures.html"
    refresh_events = (LEARNER_CHANGED,)

    def get_context_data(self) -> dict[str, object]:
        record = cast(CourseProgress, self.instance)
        facts = _facts(record, self.request)
        detail = facts.detail
        return {
            **super().get_context_data(),
            "detail": detail,
            "inactive_status_badge": active_status_badge(False),
            "paused": shows_paused(self.ctx, detail),
        }


def registration_actions() -> list[PanelAction]:
    """The Registration panel's actions, in the order it offers them."""
    return [
        RestartCourseRun(),
        *(action_class() for action_class in LEARNER_COURSE_REGISTRATION_ACTIONS),
        DeactivateCourseRegistration(),
        ReactivateCourseRegistration(),
    ]


class LearnerCourseRegistrationPanel(Panel):
    """How the learner holds the course, with the actions on that registration in
    the footer. Shown to anyone who may take one of them."""

    model = CourseProgress
    title = "Registration"
    template_name = "educator_interface/panels/learner_course_registration.html"
    refresh_events = (LEARNER_CHANGED, REGISTRATION_CHANGED)

    def has_permission(self, request: HttpRequest) -> bool:
        if not super().has_permission(request):
            return False
        url = self.ctx.base_url
        # An action URL always resolves, and the action itself answers: a dialog
        # left open is refused rather than missing, and a viewer without the
        # right is denied.
        if request.path.startswith(f"{url}/__actions/"):
            return True
        # The panel's own URL answers whoever may take one of the actions, so a
        # refresh after the last one has gone swaps the panel away.
        if request.path == url:
            return any(action.has_permission(self.ctx) for action in self.get_actions())
        return bool(self.available_actions)

    def get_actions(self) -> list[PanelAction]:
        return registration_actions()

    def get_context_data(self) -> dict[str, object]:
        record = cast(CourseProgress, self.instance)
        registration = record.learner_registration or record.cohort_registration
        facts = _facts(record, self.request)
        return {
            **super().get_context_data(),
            "cohort_name": facts.cohort_name,
            "registered_at": facts.detail.run.started_at,
            "status_badge": active_status_badge(
                registration is not None and registration.is_active
            ),
        }


class LearnerCourseQuizTable(DataTable):
    has_child_rows = True
    child_rows_collapsed = True
    cards_when_narrow = True
    card_template_name = "educator_interface/partials/learner_course_quiz_card.html"
    noun = "quizzes"
    noun_singular = "quiz"
    empty_message = "No quiz attempts yet."

    @staticmethod
    def get_columns() -> list[Column]:
        text = "educator_interface/partials/learner_course_quiz_figure.html"
        return [
            Column(
                header="Quiz",
                template_name="educator_interface/partials/learner_course_quiz_title.html",
                card="primary",
            ),
            Column(
                header="Attempts",
                template_name="educator_interface/partials/learner_course_quiz_attempts.html",
                cell_class="tabular-nums",
            ),
            Column(
                header="Best",
                template_name=text,
                attr="best",
                cell_class="tabular-nums",
            ),
            Column(
                header="Latest",
                template_name="educator_interface/partials/learner_course_quiz_latest.html",
                cell_class="whitespace-nowrap tabular-nums",
            ),
            Column(
                header="Pass mark",
                template_name=text,
                attr="pass_mark",
                cell_class="whitespace-nowrap tabular-nums",
            ),
            BadgeColumn(
                header="Result",
                template_name="cotton/data-table-cells/badge.html",
                badge=_result_badge,
            ),
            Column(
                header="Actions",
                template_name="educator_interface/partials/learner_course_quiz_actions.html",
            ),
        ]

    @staticmethod
    def get_child_rows(row: object) -> Sequence[object]:
        return cast(QuizResultRow, row).children

    @staticmethod
    def get_row_label(row: object) -> str:
        return cast(QuizResultRow, row).title


class LearnerCourseQuizResultsPanel(DataTablePanel):
    """One row per quiz, its attempts collapsed under it."""

    model = CourseProgress
    title = "Quiz results"
    data_table = LearnerCourseQuizTable
    table_key = "learner_course_quizzes"
    refresh_events = (REGISTRATION_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        return [GiveExtraAttemptsOnCourse()]

    def get_row_sequence(self, request: HttpRequest) -> Sequence[object]:
        record = cast(CourseProgress, self.instance)
        return quiz_result_rows(
            _facts(record, request),
            cast(OrganisationScopedRequest, request),
            run_standings(self.ctx, record),
        )


@dataclass(frozen=True)
class ExtraAttemptsRow:
    """One row of the Extra attempts table: a quiz with its current total, or
    one give or revoke under it. A quiz row holds its entries in `children`,
    newest first."""

    kind: Literal["quiz", "extra_attempts_entry"]
    # The quiz title, or "Given" / "Revoked" on an entry.
    title: str
    extra_attempts: int | None = None
    # The extra attempts the learner has not used, and the placement the Revoke
    # button acts on: set only while some are unused in the current run.
    unused: int | None = None
    revoke_placement_id: UUID | None = None
    count: int | None = None
    actor_label: str = ""
    created_at: datetime | None = None
    reason: str = ""
    start_now: bool = False
    children: tuple[ExtraAttemptsRow, ...] = ()


def _entry_row(entry: ExtraAttemptEntry) -> ExtraAttemptsRow:
    return ExtraAttemptsRow(
        kind="extra_attempts_entry",
        title=ExtraAttemptEntry.Kind(entry.kind).label,
        count=entry.count,
        actor_label=entry.actor_label,
        created_at=entry.created_at,
        reason=entry.reason,
        start_now=entry.waives_wait_after is not None,
    )


def extra_attempts_rows(
    entries: Sequence[ExtraAttemptEntry],
    standings: dict[UUID, AttemptStanding],
    *,
    is_current_run: bool,
) -> list[ExtraAttemptsRow]:
    """One row per placement the entries sit at, in the order of its newest
    entry, holding its entries newest first. `entries` are newest first. A
    placement with no standing is not a quiz and gets no row. Extra attempts
    can be revoked only in the current run."""
    by_placement: dict[UUID, list[ExtraAttemptEntry]] = {}
    for entry in entries:
        by_placement.setdefault(cast(UUID, entry.collection_item_id), []).append(entry)
    return [
        ExtraAttemptsRow(
            kind="quiz",
            title=standings[placement_id].form.title,
            extra_attempts=standings[placement_id].extra.count,
            unused=standings[placement_id].unused,
            revoke_placement_id=(
                placement_id
                if is_current_run and standings[placement_id].unused > 0
                else None
            ),
            children=tuple(_entry_row(entry) for entry in placement_entries),
        )
        for placement_id, placement_entries in by_placement.items()
        if placement_id in standings
    ]


class LearnerCourseExtraAttemptsTable(DataTable):
    has_child_rows = True
    cards_when_narrow = True
    card_template_name = (
        "educator_interface/partials/learner_course_extra_attempts_card.html"
    )
    noun = "quizzes"
    noun_singular = "quiz"
    empty_message = "No extra attempts given."

    @staticmethod
    def get_columns() -> list[Column]:
        return [
            Column(
                header="Quiz",
                template_name="cotton/data-table-cells/text.html",
                attr="title",
                card="primary",
            ),
            Column(
                header="Extra attempts",
                template_name="cotton/data-table-cells/text.html",
                attr="extra_attempts",
                cell_class="tabular-nums",
            ),
            Column(
                header="Unused",
                template_name="cotton/data-table-cells/text.html",
                attr="unused",
                cell_class="tabular-nums",
            ),
            Column(
                header="Details",
                template_name="educator_interface/partials/learner_course_extra_attempts_detail.html",
            ),
            Column(
                header="Actions",
                template_name="educator_interface/partials/learner_course_extra_attempts_actions.html",
            ),
        ]

    @staticmethod
    def get_child_rows(row: object) -> Sequence[object]:
        return cast(ExtraAttemptsRow, row).children

    @staticmethod
    def get_row_label(row: object) -> str:
        return cast(ExtraAttemptsRow, row).title


class LearnerCourseExtraAttemptsPanel(DataTablePanel):
    """Every extra attempts entry of the run, grouped under its quiz. Shown
    only once the run has an entry."""

    model = CourseProgress
    title = "Extra attempts"
    data_table = LearnerCourseExtraAttemptsTable
    table_key = "learner_course_extra_attempts"
    refresh_events = (REGISTRATION_CHANGED,)

    def is_shown(self) -> bool:
        return super().is_shown() and bool(
            run_extra_attempts_entries(self.ctx, cast(CourseProgress, self.instance))
        )

    def get_actions(self) -> list[PanelAction]:
        return [RevokeExtraAttempts()]

    def get_row_sequence(self, request: HttpRequest) -> Sequence[object]:
        record = cast(CourseProgress, self.instance)
        return extra_attempts_rows(
            run_extra_attempts_entries(self.ctx, record),
            run_standings(self.ctx, record),
            is_current_run=_facts(record, request).detail.run.is_current,
        )


@dataclass(frozen=True)
class LearningTimeRow:
    """One row of the Learning time table: a topic placement or a course part,
    with its time and its minimum in words."""

    title: str
    learning_time: str
    minimum: str
    is_part: bool = False


def _part_row(part: PartLearningTime) -> LearningTimeRow:
    return LearningTimeRow(
        title=part.title,
        learning_time=learning_duration_text(part.learning_seconds),
        minimum=learning_duration_text(part.minimum_seconds),
        is_part=True,
    )


def _learning_time_row(row: TopicLearningTime) -> LearningTimeRow:
    return LearningTimeRow(
        title=row.title,
        learning_time=(
            "Not recorded"
            if row.learning_seconds is None
            else learning_duration_text(row.learning_seconds)
        ),
        minimum=(
            "None"
            if row.minimum_seconds is None
            else learning_duration_text(row.minimum_seconds)
        ),
    )


def learning_time_rows(detail: LearnerCourseDetail) -> list[LearningTimeRow]:
    """One row per topic placement the learner has a progress row for, in
    course order, unfinished topics included. A part that has a minimum gets a
    row of its own just before its first topic row; one with no topic row sits
    before the first topic row that follows it in the course, or last when none
    does."""
    pending = list(detail.part_learning_times)
    rows: list[LearningTimeRow] = []
    for topic in detail.topic_learning_times:
        starting = [
            part
            for part in pending
            if topic.collection_item_id in part.collection_item_ids
            or part.position < topic.position
        ]
        rows.extend(_part_row(part) for part in starting)
        pending = [part for part in pending if part not in starting]
        rows.append(_learning_time_row(topic))
    rows.extend(_part_row(part) for part in pending)
    return rows


class LearnerCourseLearningTimeTable(DataTable):
    noun = "items"
    noun_singular = "item"
    empty_message = "No learning time recorded yet."

    @staticmethod
    def get_columns() -> list[Column]:
        text = "cotton/data-table-cells/text.html"
        return [
            Column(
                header="Item",
                template_name="educator_interface/data-table-cells/learning_time_item.html",
                attr="title",
                card="primary",
            ),
            Column(
                header="Learning time",
                template_name=text,
                attr="learning_time",
                cell_class="whitespace-nowrap tabular-nums",
            ),
            Column(
                header="Minimum",
                template_name=text,
                attr="minimum",
                cell_class="whitespace-nowrap tabular-nums",
            ),
        ]

    @staticmethod
    def get_row_label(row: object) -> str:
        return cast(LearningTimeRow, row).title


class LearnerCourseLearningTimePanel(DataTablePanel):
    """The learning time on each topic of a course that records it, with a row
    for each part that has a minimum. A course that sets no minimum records
    none, so the panel is not shown."""

    model = CourseProgress
    title = "Learning time"
    template_name = "educator_interface/panels/learner_course_learning_time.html"
    data_table = LearnerCourseLearningTimeTable
    table_key = "learner_course_learning_time"

    def is_shown(self) -> bool:
        return (
            super().is_shown()
            and _facts(self.instance, self.request).detail.learning_seconds is not None
        )

    def get_row_sequence(self, request: HttpRequest) -> Sequence[object]:
        return learning_time_rows(_facts(self.instance, request).detail)


def _completed_at(item: CompletedItem) -> datetime:
    return item.completed_at


class LearnerCourseCompletedItemsTable(DataTable):
    noun = "completed items"
    noun_singular = "completed item"
    empty_message = "Nothing completed yet."

    @staticmethod
    def get_columns() -> list[Column]:
        return [
            Column(
                header="Item",
                template_name="cotton/data-table-cells/text.html",
                attr="title",
                card="primary",
            ),
            Column(
                header="Completed",
                template_name="cotton/data-table-cells/date.html",
                attr="completed_at",
                cell_class="whitespace-nowrap",
            ),
        ]

    @staticmethod
    def get_row_label(row: object) -> str:
        return str(getattr(row, "title", ""))


class LearnerCourseCompletedItemsPanel(DataTablePanel):
    """What the learner has completed on the course, newest first."""

    model = CourseProgress
    title = "Completed items"
    data_table = LearnerCourseCompletedItemsTable
    table_key = "learner_course_completed"

    def get_row_sequence(self, request: HttpRequest) -> Sequence[object]:
        items = _facts(self.instance, request).detail.completed_items
        return sorted(items, key=_completed_at, reverse=True)


@dataclass(frozen=True)
class AutoExitRow:
    """One row of the Automatic exits table, with the page, exit, trigger and
    durations already in words."""

    page: str
    exited_at: datetime
    exit: str
    trigger: str
    last_interaction_at: datetime
    timeout: str
    warning: str


def run_auto_exits(record: CourseProgress) -> list[AutoExit]:
    """Every automatic exit of the run, newest first."""
    return list(
        AutoExit.objects.filter(course_progress=record)
        .select_related("collection_item")
        .prefetch_related("collection_item__collection", "collection_item__child")
        .order_by("-exited_at")
    )


def _auto_exit_page(auto_exit: AutoExit) -> str:
    """The page's item after the course or part it sits in, or
    REMOVED_PAGE_LABEL once the placement is gone."""
    item = auto_exit.collection_item
    if item is None or item.collection is None:
        return REMOVED_PAGE_LABEL
    return f"{item.collection.title} - {item.child}"


def _auto_exit_row(auto_exit: AutoExit) -> AutoExitRow:
    return AutoExitRow(
        page=_auto_exit_page(auto_exit),
        exited_at=auto_exit.exited_at,
        exit=auto_exit.get_exit_display(),
        trigger=auto_exit.get_trigger_display(),
        last_interaction_at=auto_exit.last_interaction_at,
        timeout=learning_duration_text(auto_exit.timeout_seconds),
        warning=learning_duration_text(auto_exit.warning_seconds),
    )


class LearnerCourseAutoExitsTable(DataTable):
    noun = "automatic exits"
    noun_singular = "automatic exit"
    empty_message = "No automatic exits yet."
    cards_when_narrow = True

    @staticmethod
    def get_columns() -> list[Column]:
        text = "cotton/data-table-cells/text.html"
        datetime_cell = "cotton/data-table-cells/datetime.html"
        return [
            # The page is each card's first line at phone width.
            Column(header="Page", template_name=text, attr="page", card="primary"),
            Column(
                header="Exited at",
                template_name=datetime_cell,
                attr="exited_at",
                cell_class="whitespace-nowrap",
            ),
            Column(header="Exit", template_name=text, attr="exit"),
            Column(header="Trigger", template_name=text, attr="trigger"),
            Column(
                header="Last interaction",
                template_name=datetime_cell,
                attr="last_interaction_at",
                cell_class="whitespace-nowrap",
            ),
            Column(
                header="Timeout",
                template_name=text,
                attr="timeout",
                cell_class="whitespace-nowrap tabular-nums",
            ),
            Column(
                header="Warning",
                template_name=text,
                attr="warning",
                cell_class="whitespace-nowrap tabular-nums",
            ),
        ]

    @staticmethod
    def get_row_label(row: object) -> str:
        return cast(AutoExitRow, row).page


class LearnerCourseAutoExitsPanel(DataTablePanel):
    """Every time the presence rule took the learner off a page of this run,
    newest first. Shown only once the run has one."""

    model = CourseProgress
    title = "Automatic exits"
    data_table = LearnerCourseAutoExitsTable
    table_key = "learner_course_auto_exits"

    @cached_property
    def exits(self) -> list[AutoExit]:
        return run_auto_exits(cast(CourseProgress, self.instance))

    def is_shown(self) -> bool:
        return super().is_shown() and bool(self.exits)

    def get_row_sequence(self, request: HttpRequest) -> Sequence[object]:
        return [_auto_exit_row(auto_exit) for auto_exit in self.exits]


def run_form_answer_sittings(record: CourseProgress) -> list[FormProgress]:
    """Every non-quiz sitting the learner made on the run, newest first."""
    return list(
        FormProgress.objects.filter(
            course_attempt__course_progress=record, user_id=record.learner.user_id
        )
        .exclude(form__strategy=FormStrategy.QUIZ)
        .select_related("form")
        .order_by("-start_time")
    )


@dataclass(frozen=True)
class FormAnswersRow:
    """One row of the Form answers table: a sitting, and whether the viewer
    may open its answers."""

    pk: UUID
    title: str
    start_time: datetime
    completed_time: datetime | None
    openable: bool


class LearnerCourseFormAnswersTable(DataTable):
    noun = "form sittings"
    noun_singular = "form sitting"
    empty_message = "No forms started yet."
    cards_when_narrow = True

    @staticmethod
    def get_columns() -> list[Column]:
        return [
            replace(
                _interface_link("Form", "title", "form-answers/{pk}", card="primary"),
                template_name="educator_interface/partials/learner_course_form_title.html",
            ),
            Column(
                header="Started",
                template_name="cotton/data-table-cells/datetime.html",
                attr="start_time",
                cell_class="whitespace-nowrap",
            ),
            Column(
                header="Completed",
                template_name="educator_interface/partials/learner_course_form_completed.html",
                cell_class="whitespace-nowrap",
            ),
        ]

    @staticmethod
    def get_row_label(row: object) -> str:
        return cast(FormAnswersRow, row).title


class LearnerCourseFormAnswersPanel(DataTablePanel):
    """The learner's non-quiz form sittings on this run, newest first, each
    opening its answers where the viewer may read them. Shown only once the
    run has one."""

    model = CourseProgress
    title = "Form answers"
    data_table = LearnerCourseFormAnswersTable
    table_key = "learner_course_form_answers"
    refresh_events = (REGISTRATION_CHANGED,)

    @cached_property
    def sittings(self) -> list[FormProgress]:
        return run_form_answer_sittings(cast(CourseProgress, self.instance))

    def is_shown(self) -> bool:
        return super().is_shown() and bool(self.sittings)

    def get_row_sequence(self, request: HttpRequest) -> Sequence[object]:
        facts = _facts(self.instance, request)
        openable = openable_form_answer_ids(
            cast(OrganisationScopedRequest, request),
            [sitting.pk for sitting in self.sittings],
            shown_registrations={facts.learner.pk: facts.shown},
        )
        return [
            FormAnswersRow(
                pk=sitting.pk,
                title=sitting.form.title,
                start_time=sitting.start_time,
                completed_time=sitting.completed_time,
                openable=sitting.pk in openable,
            )
            for sitting in self.sittings
        ]


class LearnerCourseStack(PanelStack):
    title = "Learner course"
    children = {
        "figures": LearnerCourseFiguresPanel,
        "registration": LearnerCourseRegistrationPanel,
        "pause": LearnerCoursePausePanel,
        "deadlines": LearnerCourseDeadlinesPanel,
        "extensions": LearnerCourseExtensionsPanel,
        "learning_time": LearnerCourseLearningTimePanel,
        "auto_exits": LearnerCourseAutoExitsPanel,
        "quizzes": LearnerCourseQuizResultsPanel,
        "form_answers": LearnerCourseFormAnswersPanel,
        "extra_attempts": LearnerCourseExtraAttemptsPanel,
        "completed": LearnerCourseCompletedItemsPanel,
    }


def _registration_text(facts: LearnerCourseFacts) -> str:
    """Who the page is about and how they hold the course."""
    name = facts.learner.user.display_name
    if facts.cohort_name:
        return f"{name} · via {facts.cohort_name}"
    return f"{name} · Individual registration"


class LearnerCourseInstanceView(InstanceView):
    panel = LearnerCourseStack

    def get_subtitle(self) -> str:
        facts = _authorised_facts(self.instance)
        subtitle = _registration_text(facts)
        shared_by = facts.course.shared_by(facts.learner.organisation)
        return f"{subtitle} · Shared by {shared_by}" if shared_by else subtitle


class LearnerCourseQuickView(QuickView):
    """The course's figures and each quiz's latest result at a glance. The
    header's "Open full page" icon is its one link to the page."""

    template_name = "educator_interface/quick_views/learner_course.html"
    refresh_events = (LEARNER_CHANGED, REGISTRATION_CHANGED)

    def get_title(self) -> str:
        return _facts(self.instance, self.request).course.title

    def get_subtitle(self) -> str:
        return _registration_text(_facts(self.instance, self.request))

    def get_context_data(self) -> dict[str, object]:
        detail = _facts(self.instance, self.request).detail
        page_ctx = self._page_context()
        return {
            "detail": detail,
            "inactive_status_badge": active_status_badge(False),
            "paused": shows_paused(page_ctx, detail),
            "actions": self._page_actions(page_ctx),
        }

    def _page_context(self) -> PanelContext:
        """The context the learner course page binds its panels with."""
        organisation = cast(OrganisationScopedRequest, self.request).organisation
        url = interface_path(organisation, f"learner-courses/{self.instance.pk}")
        return PanelContext(
            request=self.request,
            instance=self.instance,
            config=LearnerCourseConfig,
            base_url=url,
            name="",
            page_url=url,
        )

    @staticmethod
    def _page_actions(
        page_ctx: PanelContext,
    ) -> list[tuple[PanelAction, PanelContext]]:
        """Every panel-level action the page offers on this record, each with the
        context of the panel that offers it, read from the page's own panels so
        the drawer never offers what the page does not."""
        stack = LearnerCourseStack(page_ctx)
        panels = {panel.ctx.name: panel for panel in stack.get_children()}
        return [
            (action, panels[name].ctx)
            for name in ("deadlines", "pause", "registration")
            if name in panels
            for action in panels[name].available_actions
            # Row actions belong to their table's rows, not to the whole record.
            if action.renders_in_footer
        ]


class LearnerCourseConfig(OrganisationSectionConfig, ListViewConfig):
    url_name = "learner-courses"
    menu_label = "Learner courses"
    model = CourseProgress
    list_view = None
    in_menu = False
    instance_view = LearnerCourseInstanceView
    quick_view = LearnerCourseQuickView

    @classmethod
    def authorise_instance(cls, request: HttpRequest, instance: Model) -> None:
        _facts(instance, request)

    @classmethod
    def get_instance_label(cls, instance: Model) -> str:
        return cast(CourseProgress, instance).course.title

    @classmethod
    def get_back_link(cls, request: HttpRequest, instance: Model) -> tuple[str, str]:
        learner = _facts(instance, request).learner
        organisation = cast(OrganisationScopedRequest, request).organisation
        return (
            f"Back to {learner.user.display_name}",
            interface_path(organisation, f"learners/{learner.pk}/__tabs/courses"),
        )

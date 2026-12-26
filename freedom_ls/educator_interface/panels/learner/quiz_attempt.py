"""The attempt review page: one completed quiz sitting of one learner.

A sitting is reached from an attempt row on the learner course page, so the
section has no list and stays out of the menu.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from panel_framework.actions import PanelAction
from panel_framework.lazy_panels import LazyBodyPanel
from panel_framework.panels import InstanceDetailsPanel, PanelStack
from panel_framework.quick_view import QuickView
from panel_framework.scoping import ScopeDenied
from panel_framework.views import (
    HeaderStat,
    InstanceView,
    ListViewConfig,
    StatusBadge,
)

from django.db.models import F, Model, Q, prefetch_related_objects
from django.http import Http404, HttpRequest
from django.template import RequestContext
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.base.templatetags.time_tags import local_time
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.educator_interface.events import MARK_MODERATED
from freedom_ls.educator_interface.panels.common.attempt_status import (
    attempt_status_lines,
    attempt_status_text,
)
from freedom_ls.educator_interface.panels.common.badges import question_version_badge
from freedom_ls.educator_interface.panels.common.question_detail import (
    question_detail_withheld_note,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
    OrganisationSectionConfig,
)
from freedom_ls.educator_interface.panels.learner.quick_view import (
    visible_earlier_runs,
    visible_registrations_with_progress,
)
from freedom_ls.educator_interface.paths import interface_path
from freedom_ls.form_engine.conditions import (
    SERVED_TREE_LOOKUPS,
    FormChild,
    SittingPath,
    answers_by_question,
    sitting_path,
)
from freedom_ls.form_engine.models import (
    CompletionReason,
    FormProgress,
    FormQuestion,
    FormQuestionVersion,
    FormStrategy,
    MarkModeration,
    QuestionAnswer,
    latest_versions,
)
from freedom_ls.form_engine.queries import format_quiz_time_limit, stored_score_outdated
from freedom_ls.form_engine.scoring import (
    QuestionVerdict,
    effective_mark,
    question_system_verdict,
)
from freedom_ls.learner_management.capabilities import (
    can_moderate_quiz_marks,
    can_view_course_questions,
    record_question_view,
)
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_management.queries import learners_visible_to
from freedom_ls.learner_progress.attempt_numbers import attempt_number_of
from freedom_ls.learner_progress.attempts import AttemptDecision, attempt_decision
from freedom_ls.learner_progress.models import CourseFormAttempt, CourseProgress
from freedom_ls.learner_progress.queries import (
    LearnerRegistrationProgress,
    is_earlier_run,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.reports.gather import score_attempt

__all__ = [
    "PaperCallout",
    "PaperMessage",
    "PaperState",
    "QuestionMark",
    "QuizAttemptConfig",
    "QuizAttemptFacts",
    "QuizAttemptInstanceView",
    "QuizAttemptPaperPanel",
    "QuizAttemptQuestionQuickView",
    "QuizAttemptQuickView",
    "QuizAttemptResult",
    "QuizAttemptStack",
    "QuizAttemptSummaryPanel",
    "can_moderate_sitting",
    "openable_form_answer_ids",
    "openable_sitting_ids",
    "paper_callout",
    "quiz_attempt_facts",
    "quiz_attempt_paper_context",
    "quiz_attempt_result",
]


def _openable_sittings(
    request: OrganisationScopedRequest,
    sitting_ids: Collection[UUID],
    sitting_filter: Q,
    shown_registrations: Mapping[UUID, Sequence[LearnerRegistrationProgress]]
    | None = None,
) -> set[UUID]:
    """The sittings among `sitting_ids` matching `sitting_filter` this
    educator may open: sat on a course by the learner the course progress
    record belongs to, whom the educator sees in this organisation, on a
    current or earlier-run registration the Courses tab shows them.

    A registration made through a cohort the educator cannot see is hidden
    on the tab, so its sittings must not open from a guessed URL either.

    `shown_registrations` maps a learner's pk to the registrations the tab
    already loaded for them, so the tab does not load them twice. The
    queries grow with the number of learners named, never with the number
    of sittings.
    """
    sittings = FormProgress.objects.filter(
        sitting_filter,
        pk__in=sitting_ids,
        course_attempt__isnull=False,
        # The page shows the sitting user's answers, so that user must be
        # the learner the educator was authorised to see.
        user_id=F("course_attempt__course_progress__learner__user_id"),
    ).select_related("course_attempt__course_progress__learner")
    records = {s.pk: s.course_attempt.course_progress for s in sittings}
    learners = {record.learner_id: record.learner for record in records.values()}
    visible_learner_ids = set(
        learners_visible_to(request.user, request.organisation, include_inactive=True)
        .filter(pk__in=list(learners))
        .values_list("pk", flat=True)
    )
    shown = shown_registrations or {}
    shown_registration_ids = {
        entry.registration.pk
        for learner_id in visible_learner_ids
        for entry in (
            shown[learner_id]
            if learner_id in shown
            else [
                *visible_registrations_with_progress(learners[learner_id], request),
                *visible_earlier_runs(learners[learner_id], request),
            ]
        )
    }
    return {
        pk
        for pk, record in records.items()
        if record.learner_id in visible_learner_ids
        and (record.cohort_registration_id or record.learner_registration_id)
        in shown_registration_ids
    }


def openable_sitting_ids(
    request: OrganisationScopedRequest,
    sitting_ids: Collection[UUID],
    shown_registrations: Mapping[UUID, Sequence[LearnerRegistrationProgress]]
    | None = None,
) -> set[UUID]:
    """The completed quiz sittings among `sitting_ids` this educator may open."""
    return _openable_sittings(
        request,
        sitting_ids,
        Q(form__strategy=FormStrategy.QUIZ, completed_time__isnull=False),
        shown_registrations,
    )


def openable_form_answer_ids(
    request: OrganisationScopedRequest,
    sitting_ids: Collection[UUID],
    shown_registrations: Mapping[UUID, Sequence[LearnerRegistrationProgress]]
    | None = None,
) -> set[UUID]:
    """The non-quiz sittings among `sitting_ids` this educator may open,
    complete or not."""
    return _openable_sittings(
        request,
        sitting_ids,
        ~Q(form__strategy=FormStrategy.QUIZ),
        shown_registrations,
    )


@dataclass(frozen=True)
class QuizAttemptFacts:
    sitting: FormProgress
    learner: Learner
    course: Course
    attempt_number: int
    # The course progress record the sitting counts toward: the learner
    # course page the attempt is opened from.
    course_progress_id: UUID
    course_progress: CourseProgress
    # None when the placement the sitting was sat at has since been removed.
    collection_item: ContentCollectionItem | None


_FACTS_CACHE_ATTR = "_quiz_attempt_facts_cache"


def quiz_attempt_facts(sitting: FormProgress) -> QuizAttemptFacts:
    """Who sat what, on which course, as which attempt. Raises ValueError
    for a sitting with no number: one that never passed authorise_instance.

    Cached on the sitting, so the page title, back link, subtitle and quick
    view of one request share a single lookup.
    """
    cached = sitting.__dict__.get(_FACTS_CACHE_ATTR)
    if isinstance(cached, QuizAttemptFacts):
        return cached
    attempt = CourseFormAttempt.objects.select_related(
        "course_progress__learner__user",
        "course_progress__learner__organisation",
        "course_progress__course",
        "collection_item",
    ).get(form_progress=sitting)
    number = attempt_number_of(sitting, attempt.course_progress_id)
    if number is None:
        raise ValueError(f"Sitting {sitting.pk} has no attempt number")
    facts = QuizAttemptFacts(
        sitting=sitting,
        learner=attempt.course_progress.learner,
        course=attempt.course_progress.course,
        attempt_number=number,
        course_progress_id=attempt.course_progress_id,
        course_progress=attempt.course_progress,
        collection_item=attempt.collection_item,
    )
    sitting.__dict__[_FACTS_CACHE_ATTR] = facts
    return facts


MODERATED_BADGE = StatusBadge("info", "Moderated")


@dataclass(frozen=True)
class QuizAttemptResult:
    score: int | None
    max_score: int | None
    percentage: int | None
    passed: bool | None
    pass_percentage: int | None
    moderated: bool
    system_score: int | None
    system_max_score: int | None
    system_passed: bool | None


def quiz_attempt_result(sitting: FormProgress) -> QuizAttemptResult:
    """The effective score and the verdict against the quiz's current pass
    mark, with the system score beside it when a mark moderation separates
    the two."""
    attempt_score = score_attempt(sitting, sitting.form)
    return QuizAttemptResult(
        score=attempt_score.effective.score,
        max_score=attempt_score.effective.max_score,
        percentage=attempt_score.effective.percentage,
        passed=attempt_score.effective.passed,
        pass_percentage=sitting.form.quiz_pass_percentage,
        moderated=attempt_score.moderated,
        system_score=attempt_score.system.score,
        system_max_score=attempt_score.system.max_score,
        system_passed=attempt_score.system.passed,
    )


def verdict_text(passed: bool | None, pass_percentage: int | None) -> str:
    if pass_percentage is None:
        return "No pass mark"
    if passed is None:
        return "Not scored"
    return "Passed" if passed else "Failed"


def pass_mark_text(sitting: FormProgress) -> str:
    """The quiz's current pass mark, which the verdict is judged against, and the
    one in force at completion when the two differ. A sitting with none recorded
    is either older than the record or of a quiz that had no pass mark, and
    nothing tells the two apart, so it says nothing about a change."""
    current = sitting.form.quiz_pass_percentage
    recorded = sitting.quiz_pass_percentage
    text = "No pass mark" if current is None else f"{current}%"
    if recorded is None or recorded == current:
        return text
    return f"{text}. It was {recorded}% when this attempt was completed."


_DECISION_CACHE_ATTR = "_current_attempt_decision_cache"


def current_attempt_decision(sitting: FormProgress) -> AttemptDecision | None:
    """The learner's attempt decision now at the placement `sitting` was sat at.

    None when the quiz does not limit attempts, when the placement was removed
    (there is nothing to judge), or when a restart closed the run (no further
    sitting can follow). Cached on the sitting, so the standing row and the
    give action of one request share one decision."""
    if _DECISION_CACHE_ATTR in sitting.__dict__:
        return cast("AttemptDecision | None", sitting.__dict__[_DECISION_CACHE_ATTR])
    decision: AttemptDecision | None = None
    if sitting.form.is_attempt_limited():
        facts = quiz_attempt_facts(sitting)
        if facts.collection_item is not None and not is_earlier_run(
            facts.course_progress
        ):
            decision = attempt_decision(
                facts.course_progress,
                facts.collection_item,
                sitting.form,
                timezone.now(),
            )
    sitting.__dict__[_DECISION_CACHE_ATTR] = decision
    return decision


class QuizAttemptSummaryPanel(InstanceDetailsPanel):
    """When the sitting started and finished, why it finished, the time limit it
    ran under, and the pass mark it is judged against today, with the one in force
    at completion if that differs. For an attempt-limited quiz on the learner's
    current run it also shows how many attempts the learner has used now, and when
    the next attempt opens during a wait. The score and verdict are in the page
    header."""

    model = FormProgress
    title = "Summary"

    def get_actions(self) -> list[PanelAction]:
        # Imported here because the action module reads this one's helpers.
        from freedom_ls.educator_interface.panels.learner.extra_attempts_actions import (
            GiveExtraAttemptsFromReview,
        )

        return [GiveExtraAttemptsFromReview()]

    def _time_row(self, label: str, value: datetime | None) -> dict[str, object]:
        """A time in the viewer's own zone, as the learner's result page shows it, so
        both pages give the same clock time for one attempt."""
        if value is None:
            return self.detail_row(label, "-")
        return self.detail_row(label, local_time(RequestContext(self.request), value))

    def get_rows(self) -> list[dict[str, object]]:
        sitting = cast(FormProgress, self.instance)
        pass_percentage = sitting.form.quiz_pass_percentage
        rows = [
            {"name": "started", **self._time_row("Started", sitting.start_time)},
            {
                "name": "completed",
                **self._time_row("Completed", sitting.completed_time),
            },
            {
                "name": "completion_reason",
                **self.detail_row(
                    "Completion reason", sitting.get_completion_reason_display()
                ),
            },
        ]
        if sitting.disturbance_kind:
            rows.append(
                {
                    "name": "triggered_by",
                    **self.detail_row(
                        "Triggered by", sitting.get_disturbance_kind_display()
                    ),
                }
            )
            rows.append(
                {
                    "name": "disturbed_at",
                    **self._time_row("Disturbed at", sitting.disturbed_at),
                }
            )
        # The limit recorded on the sitting, not the quiz's current one.
        if sitting.time_limit_minutes is not None:
            rows.append(
                {
                    "name": "time_limit",
                    **self.detail_row(
                        "Time limit",
                        format_quiz_time_limit(sitting.time_limit_minutes),
                    ),
                }
            )
        rows.append(
            {
                "name": "pass_mark",
                **self.detail_row("Pass mark", pass_mark_text(sitting)),
            }
        )
        result = quiz_attempt_result(sitting)
        if result.moderated:
            rows.append(
                {
                    "name": "system_result",
                    **self.detail_row(
                        "System result",
                        verdict_text(result.system_passed, pass_percentage),
                    ),
                }
            )
        rows.extend(self._attempt_status_rows(sitting))
        return rows

    def _attempt_status_rows(self, sitting: FormProgress) -> list[dict[str, object]]:
        """The learner's standing at this quiz now, not as of this sitting: an
        educator opening attempt 1 is asking whether the learner can sit again."""
        decision = current_attempt_decision(sitting)
        if decision is None:
            return []
        lines = attempt_status_lines(decision, decision.used)
        rows: list[dict[str, object]] = [
            {
                "name": "attempts_standing",
                **self.detail_row("Attempts used", attempt_status_text(lines)),
            }
        ]
        if lines.opens_at is not None:
            rows.append(
                {
                    "name": "next_attempt_opens",
                    **self._time_row("Next attempt opens", lines.opens_at),
                }
            )
        return rows


@dataclass(frozen=True)
class QuestionMark:
    """How one question is marked: `verdict` is the effective mark,
    `system_verdict` the system's, and `mark_moderation` the current change
    between them, if any."""

    verdict: QuestionVerdict
    system_verdict: QuestionVerdict
    answered: bool
    mark_moderation: MarkModeration | None


def _mark(
    question: FormQuestion,
    answers: Mapping[UUID, QuestionAnswer],
    path: SittingPath,
    moderations: Mapping[UUID, MarkModeration],
) -> QuestionMark:
    """How the sitting's answer to `question` is marked today, and whether
    there is an answer at all. Reads only the prefetched answers and options.

    Judged against the options the recomputed score uses, so the mark agrees
    with what `stored_score_outdated` compares against: an option added since
    the sitting counts, and a retired option it was never served does not.
    A question the system does not mark stays unmarked whatever a stale mark
    moderation says."""
    answer = answers.get(question.id)
    selected_ids = (
        {option.id for option in answer.selected_options.all()} if answer else set()
    )
    answered = answer is not None and bool(
        selected_ids or answer.text_answer or hasattr(answer, "answer_file")
    )
    system_verdict = question_system_verdict(question, answers, path)
    current = moderations.get(question.id)
    verdict = system_verdict
    if system_verdict != "not_marked":
        verdict = (
            "correct"
            if effective_mark(system_verdict == "correct", current)
            else "incorrect"
        )
    return QuestionMark(
        verdict=verdict,
        system_verdict=system_verdict,
        answered=answered,
        mark_moderation=current,
    )


def can_moderate_sitting(
    request: HttpRequest, sitting: FormProgress, learner: Learner
) -> bool:
    """Whether the viewer may change marks on `sitting`: it is a completed
    quiz sitting that is not the viewer's own, and they may both moderate
    quiz marks and see question detail in the learner's organisation."""
    user = request.user
    return (
        sitting.completed_time is not None
        and sitting.form.strategy == FormStrategy.QUIZ
        and learner.user_id != user.pk
        and can_moderate_quiz_marks(user, learner.organisation)
        and can_view_course_questions(user, learner.organisation)
    )


@dataclass(frozen=True)
class SittingMarks:
    answers: Mapping[UUID, QuestionAnswer]
    path: SittingPath
    moderations: Mapping[UUID, MarkModeration]
    marks: Mapping[UUID, QuestionMark]


def _read_as_answered(
    path: SittingPath, answers: Mapping[UUID, QuestionAnswer]
) -> SittingPath:
    """`path` with each answered question read as the version its answer
    records, as a served paper would pin it.

    A sitting with no served paper is built over the live questions, though its
    answers still record the version they were given on. An unanswered question
    stays live.
    """
    version_ids = {
        a.question_version_id for a in answers.values() if a.question_version_id
    }
    if not version_ids:
        return path
    versions = FormQuestionVersion.unfiltered.in_bulk(version_ids)

    def answered(child: FormChild) -> FormChild:
        answer = answers.get(child.id)
        if not isinstance(child, FormQuestion) or answer is None:
            return child
        version = versions.get(answer.question_version_id)
        return child if version is None else version.as_question(child)

    return replace(
        path,
        children_by_page={
            page_id: tuple(answered(child) for child in children)
            for page_id, children in path.children_by_page.items()
        },
    )


def sitting_marks(sitting: FormProgress) -> SittingMarks:
    """The sitting's served path, answers and a mark per question.

    The path is the only source of pages, children, option order and
    numbering, so the review stays right when what a path holds changes.
    """
    # Options for every question in one query, so marking a sitting with no
    # served paper costs no more queries than one with.
    prefetch_related_objects([sitting.form], *SERVED_TREE_LOOKUPS)
    answers = answers_by_question(sitting)
    prefetch_related_objects(list(answers.values()), "answer_file")
    path = sitting_path(sitting, answers)
    if sitting.served_paper is None:
        path = _read_as_answered(path, answers)
    moderations = sitting.current_mark_moderations()
    return SittingMarks(
        answers=answers,
        path=path,
        moderations=moderations,
        marks={q.id: _mark(q, answers, path, moderations) for q in path.questions()},
    )


@dataclass(frozen=True)
class QuestionVersionLine:
    """What the paper says about the version of one question a sitting
    answered. `saved_at` is None and `source_commit` is blank when the
    question has no pinned version."""

    badge: StatusBadge
    saved_at: datetime | None
    source_commit: str
    number: int | None
    retired: bool


def _question_version_line(
    question: FormQuestion, latest_number: int | None
) -> QuestionVersionLine:
    badge = question_version_badge(question, latest_number)
    version = question.pinned_version
    if version is None:
        return QuestionVersionLine(badge, None, "", None, question.is_retired)
    return QuestionVersionLine(
        badge,
        version.saved_at,
        version.source_commit,
        version.number,
        question.is_retired,
    )


PaperState = Literal[
    "disturbed_fail",
    "score_outdated",
    "has_missing_served_items",
    "predates_served_order",
]


@dataclass(frozen=True)
class PaperMessage:
    state: PaperState
    tone: Literal["warning", "info"]
    text: str


# Most severe first: the first that holds leads.
_PAPER_MESSAGES: tuple[PaperMessage, ...] = (
    PaperMessage(
        "disturbed_fail",
        "warning",
        "Failed because of a disturbance. These marks are not counted.",
    ),
    PaperMessage(
        "score_outdated",
        "warning",
        "This quiz changed after the attempt was marked. The score was not "
        "recalculated, but the marks below use the current answers.",
    ),
    PaperMessage(
        "has_missing_served_items",
        "warning",
        "Parts of this attempt were later removed from the quiz and are not shown.",
    ),
    PaperMessage(
        "predates_served_order",
        "info",
        "The order this learner saw was not recorded. The paper follows the "
        "quiz's current order.",
    ),
)

_UNRECORDED_ORDER_DETAIL = (
    "Questions the learner did not answer show their current wording."
)


@dataclass(frozen=True)
class PaperCallout:
    """The one message above the paper."""

    lead: PaperMessage
    # What sits under "Details". Empty when there is nothing more to say.
    details: tuple[str, ...]


def paper_callout(states: Collection[PaperState]) -> PaperCallout | None:
    """The callout for a paper in which `states` hold: the most severe one's
    message, with the others' under it. None when nothing holds."""
    holding = [message for message in _PAPER_MESSAGES if message.state in states]
    if not holding:
        return None
    lead, *others = holding
    details = [message.text for message in others]
    if "predates_served_order" in states:
        details.append(_UNRECORDED_ORDER_DETAIL)
    return PaperCallout(lead, tuple(details))


def quiz_attempt_paper_context(
    sitting: FormProgress, *, can_moderate: bool = False
) -> dict[str, object]:
    """Every page of the sitting's path with its children, the learner's
    answers and a mark per question.

    `can_moderate` says whether the viewer may change marks, which decides
    whether a question with nothing moderated yet offers its mark details.
    """
    loaded = sitting_marks(sitting)
    answers, path = loaded.answers, loaded.path
    # Looked up here and not in sitting_marks(), which the question quick view
    # also calls and which has no use for the newest version. The lookup is not
    # filtered by site, which is safe because every id comes from this
    # sitting's own path.
    latest = {
        question_id: version.number
        for question_id, version in latest_versions(path.question_ids).items()
    }
    holds: dict[PaperState, bool] = {
        "disturbed_fail": sitting.completion_reason == CompletionReason.DISTURBED_FAIL,
        "score_outdated": stored_score_outdated(sitting, path, answers),
        "has_missing_served_items": path.has_missing_served_items,
        "predates_served_order": sitting.served_paper is None,
    }
    return {
        "paper_pages": [
            {
                "position": position,
                "page": page,
                "page_children": path.children_of(page),
            }
            for position, page in enumerate(path.pages, start=1)
        ],
        "total_pages": path.page_count,
        "sitting_path": path,
        "question_positions": path.question_positions(),
        "existing_answers": answers,
        "show_answer_key": True,
        "question_marks": loaded.marks,
        "question_versions": {
            q.id: _question_version_line(q, latest.get(q.id)) for q in path.questions()
        },
        "can_moderate": can_moderate,
        "moderated_badge": MODERATED_BADGE,
        "sitting_url": interface_path(
            quiz_attempt_facts(sitting).learner.organisation,
            f"quiz-attempts/{sitting.pk}",
        ),
        # Marks read every current option, so an option added since the
        # sitting is listed too, or a changed mark would have no visible cause.
        "options_added_since": {
            q.id: added
            for q in path.questions()
            if (added := path.options_added_since(q))
        },
        "paper_callout": paper_callout(
            [state for state, held in holds.items() if held]
        ),
    }


def moderate_mark_action_url(organisation: Organisation, sitting: FormProgress) -> str:
    """The URL of the paper panel's moderate-mark action for `sitting`; a
    trigger adds `?question=<question id>`."""
    return interface_path(
        organisation,
        f"quiz-attempts/{sitting.pk}/__panels/paper/__actions/moderate-mark",
    )


class QuizAttemptPaperPanel(LazyBodyPanel):
    """The paper as this sitting was served, with the learner's answers and
    how each question is marked now.

    The paper loads only on the page's own htmx request, and each load is
    recorded against the sitting and the learner, so the paper is never
    computed for anyone who may not see it.
    """

    model = FormProgress
    title = "Paper"
    load_label = "Load the paper"
    region_template_name = "educator_interface/panels/quiz_attempt_paper_region.html"
    skeleton_lines = 8

    def get_actions(self) -> list[PanelAction]:
        # Imported here because the action module reads this one's helpers.
        from freedom_ls.educator_interface.panels.learner.mark_moderation_action import (
            ModerateMarkAction,
        )

        return [ModerateMarkAction()]

    def get_loaded_context(self) -> dict[str, object]:
        sitting = cast(FormProgress, self.instance)
        learner = quiz_attempt_facts(sitting).learner
        note = question_detail_withheld_note(self.request, learner.organisation)
        if note:
            return {"question_detail_note": note}
        record_question_view(
            actor=cast(User, self.request.user),
            target=sitting,
            target_label=QuizAttemptConfig.get_instance_label(sitting),
            organisation=learner.organisation,
            subjects=[learner],
            details={
                "surface": "attempt_review",
                "forms": [{"id": str(sitting.form.pk), "title": sitting.form.title}],
            },
        )
        return quiz_attempt_paper_context(
            sitting, can_moderate=can_moderate_sitting(self.request, sitting, learner)
        )


class QuizAttemptStack(PanelStack):
    title = "Quiz attempt"
    children = {"summary": QuizAttemptSummaryPanel, "paper": QuizAttemptPaperPanel}


class QuizAttemptInstanceView(InstanceView):
    panel = QuizAttemptStack

    @property
    def facts(self) -> QuizAttemptFacts:
        return quiz_attempt_facts(cast(FormProgress, self.instance))

    def get_subtitle(self) -> str:
        learner = self.facts.learner
        subtitle = f"{learner.user.display_name} · {self.facts.course.title}"
        shared_by = self.facts.course.shared_by(learner.organisation)
        return f"{subtitle} · Shared by {shared_by}" if shared_by else subtitle

    def get_status_badge(self) -> StatusBadge | None:
        return MODERATED_BADGE if self.facts.sitting.is_moderated else None

    def get_stats(self) -> list[HeaderStat]:
        result = quiz_attempt_result(self.facts.sitting)
        stats: list[HeaderStat] = []
        if result.score is not None and result.max_score is not None:
            stats.append(HeaderStat("Score", f"{result.score}/{result.max_score}"))
        if result.percentage is not None:
            stats.append(HeaderStat("Percentage", f"{result.percentage}%"))
        stats.append(
            HeaderStat("Result", verdict_text(result.passed, result.pass_percentage))
        )
        if (
            result.moderated
            and result.system_score is not None
            and result.system_max_score is not None
        ):
            stats.append(
                HeaderStat(
                    "System score", f"{result.system_score}/{result.system_max_score}"
                )
            )
        return stats


class QuizAttemptQuickView(QuickView):
    """The attempt's result at a glance. The header's "Open full page" icon is its one link to the review."""

    template_name = "educator_interface/quick_views/quiz_attempt.html"

    def __new__(cls, request: HttpRequest, instance: Model) -> QuizAttemptQuickView:
        """A request that names a `question` gets that question's quick view,
        so each class keeps one template and one job."""
        if cls is QuizAttemptQuickView and "question" in request.GET:
            return super().__new__(QuizAttemptQuestionQuickView)
        return super().__new__(cls)

    def get_title(self) -> str:
        return QuizAttemptConfig.get_instance_label(self.instance)

    def get_subtitle(self) -> str:
        return quiz_attempt_facts(
            cast(FormProgress, self.instance)
        ).learner.user.display_name

    def get_context_data(self) -> dict[str, object]:
        sitting = cast(FormProgress, self.instance)
        return {
            "sitting": sitting,
            "result": quiz_attempt_result(sitting),
            "pass_mark_text": pass_mark_text(sitting),
            "moderated_badge": MODERATED_BADGE,
        }


def _history_rows(history: Sequence[MarkModeration]) -> list[dict[str, object]]:
    """The question's mark moderations, newest first: the first is current,
    the rest superseded."""
    return [
        {
            "status": "Current" if index == 0 else "Superseded",
            "outcome": "Marked correct" if moderation.awarded else "Marked incorrect",
            "awarded": moderation.awarded,
            "set_back": moderation.awarded == moderation.system_mark,
            "moderator_label": moderation.moderator_label,
            "reason": moderation.reason,
            "when": moderation.created_at,
        }
        for index, moderation in enumerate(history)
    ]


class QuizAttemptQuestionQuickView(QuizAttemptQuickView):
    """One question of the sitting: the system mark, the moderated mark and the
    history of changes. Served by the attempt's quick view URL with the
    question's id as `question`."""

    template_name = "educator_interface/quick_views/quiz_attempt_question.html"
    refresh_events = (MARK_MODERATED,)

    def _withheld_note(self) -> str:
        sitting = cast(FormProgress, self.instance)
        return question_detail_withheld_note(
            self.request, quiz_attempt_facts(sitting).learner.organisation
        )

    def _resolve(self) -> tuple[SittingMarks, FormQuestion]:
        cached = self.__dict__.get("_resolved")
        if cached is not None:
            return cast("tuple[SittingMarks, FormQuestion]", cached)
        loaded = sitting_marks(cast(FormProgress, self.instance))
        asked = self.request.GET.get("question", "")
        question = next(
            (q for q in loaded.path.questions() if str(q.id) == asked), None
        )
        if question is None:
            raise Http404("This sitting has no such question")
        self.__dict__["_resolved"] = (loaded, question)
        return loaded, question

    def get_title(self) -> str:
        if self._withheld_note():
            return "Question"
        loaded, question = self._resolve()
        return f"Question {loaded.path.question_positions()[question.id]}"

    def get_context_data(self) -> dict[str, object]:
        note = self._withheld_note()
        if note:
            return {"question_detail_note": note}
        sitting = cast(FormProgress, self.instance)
        loaded, question = self._resolve()
        mark = loaded.marks[question.id]
        history = list(
            sitting.mark_moderations.filter(question=question).order_by("-created_at")
        )
        learner = quiz_attempt_facts(sitting).learner
        offered = (
            can_moderate_sitting(self.request, sitting, learner)
            and mark.system_verdict != "not_marked"
        )
        position = loaded.path.question_positions()[question.id]
        verb = "Remove" if mark.verdict == "correct" else "Award"
        return {
            "question": question,
            "mark": mark,
            "history": _history_rows(history),
            "moderated_badge": MODERATED_BADGE,
            "moderate_url": (
                f"{moderate_mark_action_url(learner.organisation, sitting)}"
                f"?question={question.id}"
                if offered
                else ""
            ),
            "moderate_label": f"{verb} mark",
            "moderate_aria_label": f"{verb} the mark for question {position}",
        }


class QuizAttemptConfig(OrganisationSectionConfig, ListViewConfig):
    url_name = "quiz-attempts"
    menu_label = "Quiz attempts"
    model = FormProgress
    list_view = None
    in_menu = False
    instance_view = QuizAttemptInstanceView
    quick_view = QuizAttemptQuickView

    @classmethod
    def authorise_instance(cls, request: HttpRequest, instance: Model) -> None:
        scoped = cast(OrganisationScopedRequest, request)
        if instance.pk not in openable_sitting_ids(scoped, [instance.pk]):
            raise ScopeDenied

    @classmethod
    def get_instance_label(cls, instance: Model) -> str:
        facts = quiz_attempt_facts(cast(FormProgress, instance))
        return f"{facts.sitting.form.title}, attempt {facts.attempt_number}"

    @classmethod
    def get_back_link(cls, request: HttpRequest, instance: Model) -> tuple[str, str]:
        facts = quiz_attempt_facts(cast(FormProgress, instance))
        organisation = cast(OrganisationScopedRequest, request).organisation
        return (
            f"Back to {facts.course.title}",
            interface_path(organisation, f"learner-courses/{facts.course_progress_id}"),
        )

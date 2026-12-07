"""Awarding or removing the mark of one question in a completed quiz sitting."""

from __future__ import annotations

from typing import cast
from uuid import UUID

from panel_framework.actions import (
    ConfirmAction,
    current_page_within,
    navigation_response,
    refusal_response,
)
from panel_framework.context import PanelContext
from panel_framework.events import build_hx_trigger

from django.db.models import Model, QuerySet
from django.http import HttpResponse
from django.utils.dateformat import format as format_date
from django.utils.timezone import localtime

from freedom_ls.accounts.models import User
from freedom_ls.educator_interface.events import MARK_MODERATED
from freedom_ls.educator_interface.panels.common.actions import EducatorReasonMixin
from freedom_ls.educator_interface.panels.learner.quiz_attempt import (
    QuestionMark,
    SittingMarks,
    can_moderate_sitting,
    quiz_attempt_facts,
    sitting_marks,
    verdict_text,
)
from freedom_ls.form_engine.models import (
    FormProgress,
    FormQuestion,
    MarkModeration,
)
from freedom_ls.form_engine.scoring import moderated_scores_for
from freedom_ls.learner_management.capabilities import (
    MODERATE_QUIZ_MARKS,
    can_view_course_questions,
)
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_progress.mark_moderation import (
    MarkModerationError,
    moderate_mark,
)
from freedom_ls.reports.gather import ScoreSummary, score_summary

__all__ = ["ModerateMarkAction"]


def _mark_text(verdict: str) -> str:
    return "Marked correct" if verdict == "correct" else "Marked incorrect"


def _score_text(summary: ScoreSummary) -> str:
    if summary.score is None or summary.max_score is None:
        return "Not scored"
    return f"{summary.score}/{summary.max_score}"


class ModerateMarkAction(EducatorReasonMixin, ConfirmAction):
    """Awards a mark the effective mark withholds, or removes one it gives,
    after a reason. The question travels as `question`; the id of the mark
    moderation the dialog showed as current travels as `expected_current`, so a
    submit can tell that another moderator changed the question meanwhile."""

    label = "Moderate mark"
    action_name = "moderate-mark"
    renders_in_footer = False
    capability = MODERATE_QUIZ_MARKS
    row_param = "question"
    reason_required = True
    confirm_variant = "primary"
    loading_text = "Saving…"
    template_name = "educator_interface/modal/moderate_mark_confirmation.html"

    def _sitting(self, ctx: PanelContext) -> FormProgress:
        return cast(FormProgress, ctx.instance)

    def _learner(self, ctx: PanelContext) -> Learner:
        return quiz_attempt_facts(self._sitting(ctx)).learner

    def _marks(self, ctx: PanelContext) -> SittingMarks:
        sitting = self._sitting(ctx)
        return ctx.once(
            (type(self), ctx.base_url, "marks", sitting.pk),
            lambda: sitting_marks(sitting),
        )

    def _question_mark(self, ctx: PanelContext) -> QuestionMark:
        question = cast(FormQuestion, self.get_row_object(ctx))
        return self._marks(ctx).marks[question.id]

    def permission_object(self, ctx: PanelContext) -> Model | None:
        return self._learner(ctx).organisation

    def has_permission(self, ctx: PanelContext) -> bool:
        organisation = self._learner(ctx).organisation
        return super().has_permission(ctx) and can_view_course_questions(
            ctx.request.user, organisation
        )

    def is_offered(self, ctx: PanelContext) -> bool:
        if not can_moderate_sitting(
            ctx.request, self._sitting(ctx), self._learner(ctx)
        ):
            return False
        if self.row_param not in ctx.request.GET:
            return True
        return self._question_mark(ctx).system_verdict != "not_marked"

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[FormQuestion]:
        return FormQuestion.objects.filter(
            pk__in=[question.pk for question in self._marks(ctx).path.questions()]
        )

    def _current(self, ctx: PanelContext) -> MarkModeration | None:
        question = cast(FormQuestion, self.get_row_object(ctx))
        return self._marks(ctx).moderations.get(question.id)

    def get_hidden_fields(self, ctx: PanelContext) -> dict[str, str]:
        # A re-render after a refused submit keeps the id the dialog first
        # showed, so a change made since still reads as stale.
        shown = ctx.request.POST.get("expected_current")
        if shown is None:
            current = self._current(ctx)
            shown = str(current.pk) if current else ""
        return {**super().get_hidden_fields(ctx), "expected_current": shown}

    def _awarded_next(self, ctx: PanelContext) -> bool:
        return self._question_mark(ctx).verdict != "correct"

    def _position(self, ctx: PanelContext) -> int:
        question = cast(FormQuestion, self.get_row_object(ctx))
        return self._marks(ctx).path.question_positions()[question.id]

    def get_title(self, ctx: PanelContext) -> str:
        verb = "Award" if self._awarded_next(ctx) else "Remove"
        return f"{verb} the mark for question {self._position(ctx)}?"

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        if not self._sitting(ctx).scores:
            return refusal_response(
                ctx,
                title="Mark not changed",
                message="This attempt has no score to moderate.",
            )
        if self._question_mark(ctx).system_verdict == "not_marked":
            return refusal_response(
                ctx,
                title="Question not marked",
                message="That question has no marked answer.",
            )
        return super().render_fragment(ctx)

    def _next_scores(self, ctx: PanelContext) -> tuple[ScoreSummary, ScoreSummary]:
        """The quiz's effective score now and after this question's mark flips."""
        sitting = self._sitting(ctx)
        question = cast(FormQuestion, self.get_row_object(ctx))
        marks = self._marks(ctx)
        awarded = self._awarded_next(ctx)
        system_correct = marks.marks[question.id].system_verdict == "correct"
        pending = MarkModeration(
            question=question, awarded=awarded, system_mark=system_correct
        )
        current = sitting.effective_scores() or {}
        system = sitting.scores or {}
        next_pair = moderated_scores_for(
            system, {**marks.moderations, question.id: pending}.values()
        )
        return (
            score_summary(current, sitting.form),
            score_summary(next_pair, sitting.form),
        )

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        sitting = self._sitting(ctx)
        learner = self._learner(ctx)
        mark = self._question_mark(ctx)
        current_summary, next_summary = self._next_scores(ctx)
        pass_percentage = sitting.form.quiz_pass_percentage
        moderation = self._current(ctx)
        status_changes = (
            current_summary.passed is not None
            and next_summary.passed is not None
            and current_summary.passed != next_summary.passed
        )
        return {
            "confirm_label": "Award mark" if self._awarded_next(ctx) else "Remove mark",
            "learner": learner,
            "current_mark": _mark_text(mark.verdict),
            "current_score": _score_text(current_summary),
            "next_score": _score_text(next_summary),
            "current_status": verdict_text(current_summary.passed, pass_percentage),
            "next_status": verdict_text(next_summary.passed, pass_percentage),
            "status_changes": status_changes,
            "last_moderated_by": moderation.moderator_label if moderation else None,
            "last_moderated_at": (
                format_date(localtime(moderation.created_at), "j M Y, H:i")
                if moderation
                else None
            ),
        }

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        question = cast(FormQuestion, self.get_row_object(ctx))
        raw_expected = ctx.request.POST.get("expected_current", "")
        try:
            expected = UUID(raw_expected) if raw_expected else None
        except ValueError:
            return refusal_response(
                ctx,
                title="Mark not changed",
                message="This mark was changed since you opened it. Reload and try again.",
            )
        try:
            moderate_mark(
                sitting=self._sitting(ctx),
                question=question,
                awarded=self._awarded_next(ctx),
                moderator=cast(User, ctx.request.user),
                reason=ctx.reason,
                expected_current_id=expected,
            )
        except MarkModerationError as error:
            return refusal_response(ctx, title="Mark not changed", message=str(error))
        # The review re-renders in full, but the quick view drawer lives
        # outside it, so it is told its sitting changed and refetches.
        response = navigation_response(current_page_within(ctx.request, ctx.page_url))
        response["HX-Trigger"] = build_hx_trigger(
            {MARK_MODERATED: [str(self._sitting(ctx).pk)]}, close_modal=True
        )
        return response

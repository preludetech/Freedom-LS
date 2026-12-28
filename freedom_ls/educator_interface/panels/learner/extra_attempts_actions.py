"""Giving a learner extra attempts at an attempt-limited quiz."""

from __future__ import annotations

from collections.abc import Mapping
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
from panel_framework.forms import ReasonForm

from django.db.models import Model, QuerySet
from django.http import HttpResponse
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.educator_interface.events import EXTRA_ATTEMPTS_CHANGED
from freedom_ls.educator_interface.forms import ExtraAttemptsReasonForm
from freedom_ls.educator_interface.panels.common.actions import (
    EducatorReasonMixin,
    _action_params,
)
from freedom_ls.educator_interface.panels.common.registration_actions import (
    CHANGE_LEARNER_REGISTRATION,
)
from freedom_ls.educator_interface.panels.learner.quiz_attempt import (
    current_attempt_decision,
    quiz_attempt_facts,
)
from freedom_ls.form_engine.models import Form, FormProgress
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_progress.attempts import (
    AttemptDecision,
    AttemptRefusal,
    AttemptStanding,
    load_attempt_standings,
)
from freedom_ls.learner_progress.extra_attempts import (
    COUNT_OUT_OF_RANGE_MESSAGE,
    LEARNER_PASSED_MESSAGE,
    MAX_EXTRA_ATTEMPTS_PER_GIVE,
    NO_ATTEMPT_LIMIT_MESSAGE,
    ExtraAttemptsCode,
    ExtraAttemptsError,
    give_extra_attempts,
    restarted_message,
    revoke_extra_attempts,
)
from freedom_ls.learner_progress.models import CourseProgress, ExtraAttemptEntry
from freedom_ls.learner_progress.queries import is_earlier_run

REVOKE_COUNT_MESSAGE = "Revoke between 1 and {bound} extra attempts."
NO_UNUSED_MESSAGE = "{name} has no unused extra attempts at {title}."

__all__ = [
    "GiveExtraAttempts",
    "GiveExtraAttemptsFromReview",
    "GiveExtraAttemptsOnCourse",
    "RevokeExtraAttempts",
    "offered_at_standing",
    "run_extra_attempts_entries",
    "run_standings",
]


class ExtraAttemptsActionMixin(EducatorReasonMixin, ConfirmAction):
    """What giving and revoking extra attempts share across the pages that
    offer them: who may, the run the dialog opened on, the refusals, the submit
    and the response after a change. A subclass says which run and placement,
    the decision at them, and the change a confirmed submit makes."""

    capability = CHANGE_LEARNER_REGISTRATION
    reason_required = True
    loading_text = "Saving…"
    #: "give" or "revoke", for the messages that name the change.
    verb: str
    refused_title: str

    def course_progress(self, ctx: PanelContext) -> CourseProgress:
        raise NotImplementedError

    def collection_item(self, ctx: PanelContext) -> ContentCollectionItem | None:
        raise NotImplementedError

    def decision(self, ctx: PanelContext) -> AttemptDecision | None:
        """The learner's attempt decision at the placement now, or None when
        extra attempts cannot be given there: the run was restarted, the
        placement was removed, or its quiz has no cap."""
        raise NotImplementedError

    def learner(self, ctx: PanelContext) -> Learner:
        return self.course_progress(ctx).learner

    def quiz_title(self, ctx: PanelContext) -> str:
        placement = self.collection_item(ctx)
        return cast("Form", placement.child).title if placement else "This quiz"

    def permission_object(self, ctx: PanelContext) -> Model | None:
        # A Learner scope lets cohort-level roles pass through the learner's
        # cohort memberships; an organisation scope would admit only
        # organisation-level roles.
        return self.learner(ctx)

    def get_hidden_fields(self, ctx: PanelContext) -> dict[str, str]:
        # A re-render after a refused submit keeps the run the dialog first
        # opened on, so a restart made since still reads as a stale dialog.
        shown = ctx.request.POST.get("course_progress")
        if shown is None:
            shown = str(self.course_progress(ctx).pk)
        return {**super().get_hidden_fields(ctx), "course_progress": shown}

    def expected_course_progress_id(self, ctx: PanelContext) -> UUID | None:
        """The run the dialog opened on, or None when the posted id is not one."""
        try:
            return UUID(ctx.request.POST.get("course_progress", ""))
        except ValueError:
            return None

    def success_response(
        self, ctx: PanelContext, changed: Model | None
    ) -> HttpResponse:
        # The page re-renders in full, and the event tells any panel that
        # shows extra attempts outside it to refetch.
        response = navigation_response(current_page_within(ctx.request, ctx.page_url))
        response["HX-Trigger"] = build_hx_trigger(
            {EXTRA_ATTEMPTS_CHANGED: [str(cast(CourseProgress, changed).pk)]},
            close_modal=True,
        )
        return response

    def restarted_message(self, ctx: PanelContext) -> str:
        return restarted_message(self.learner(ctx).user.display_name, self.verb)

    def unavailable_message(self, ctx: PanelContext) -> str:
        """Why the dialog cannot open, for a request that reached the action
        when it is not offered."""
        if is_earlier_run(self.course_progress(ctx)):
            return self.restarted_message(ctx)
        return NO_ATTEMPT_LIMIT_MESSAGE.format(title=self.quiz_title(ctx))

    def refusal_on_open(self, ctx: PanelContext) -> str | None:
        """Why the dialog cannot open now, or None when it can. A button left
        on a page since the standing changed reaches here."""
        if self.decision(ctx) is None:
            return self.unavailable_message(ctx)
        return None

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        message = self.refusal_on_open(ctx)
        if message is not None:
            return refusal_response(ctx, title=self.refused_title, message=message)
        return super().render_fragment(ctx)

    def apply_change(
        self, ctx: PanelContext, cleaned_data: Mapping[str, object], expected: UUID
    ) -> None:
        """Make the give or revoke a confirmed submit asks for. Raises
        `ExtraAttemptsError` when the service refuses it."""
        raise NotImplementedError

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        form = self.get_reason_form(ctx, ctx.request.POST)
        form.is_valid()
        expected = self.expected_course_progress_id(ctx)
        try:
            if expected is None:
                raise ExtraAttemptsError(
                    self.restarted_message(ctx),
                    code=ExtraAttemptsCode.RUN_RESTARTED,
                )
            self.apply_change(ctx, form.cleaned_data, expected)
        except ExtraAttemptsError as error:
            return refusal_response(ctx, title=self.refused_title, message=str(error))
        return self.success_response(ctx, self.course_progress(ctx))


def _offered(decision: AttemptDecision | None, viewer: User, learner: Learner) -> bool:
    """Whether extra attempts can be given: there is a decision at a capped
    quiz in a current run, the learner has not passed, and the viewer is not
    the learner."""
    return (
        decision is not None
        and decision.refusal is not AttemptRefusal.PASSED
        and viewer.pk != learner.user_id
    )


class GiveExtraAttempts(ExtraAttemptsActionMixin):
    """Gives the learner extra attempts at one quiz in one run, after a number
    and a reason. A subclass says which run and placement."""

    label = confirm_label = "Give extra attempts"
    action_name = "give_extra_attempts"
    verb = "give"
    refused_title = "Extra attempts not given"
    template_name = "educator_interface/modal/give_extra_attempts_confirmation.html"

    def is_offered(self, ctx: PanelContext) -> bool:
        return _offered(
            self.decision(ctx), cast(User, ctx.request.user), self.learner(ctx)
        )

    def get_reason_form(
        self, ctx: PanelContext, data: Mapping[str, str] | None = None
    ) -> ReasonForm:
        return ExtraAttemptsReasonForm(
            data,
            required=True,
            max_count=MAX_EXTRA_ATTEMPTS_PER_GIVE,
            initial_count=1,
            bound_message=COUNT_OUT_OF_RANGE_MESSAGE.format(
                max_count=MAX_EXTRA_ATTEMPTS_PER_GIVE
            ),
            offer_start_now=self.has_running_wait(ctx),
        )

    def has_running_wait(self, ctx: PanelContext) -> bool:
        decision = self.decision(ctx)
        return decision is not None and decision.wait_ends is not None

    def get_title(self, ctx: PanelContext) -> str:
        name = self.learner(ctx).user.display_name
        return f"Give {name} extra attempts at {self.quiz_title(ctx)}?"

    def refusal_on_open(self, ctx: PanelContext) -> str | None:
        decision = self.decision(ctx)
        if decision is not None and decision.refusal is AttemptRefusal.PASSED:
            return LEARNER_PASSED_MESSAGE.format(
                name=self.learner(ctx).user.display_name
            )
        return super().refusal_on_open(ctx)

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        decision = cast(AttemptDecision, self.decision(ctx))
        return {
            "used": decision.used,
            "max_attempts": decision.max_attempts,
            "left": decision.left,
            "wait_ends": decision.wait_ends,
            "wait_already_ended": decision.wait_already_ended,
        }

    def apply_change(
        self, ctx: PanelContext, cleaned_data: Mapping[str, object], expected: UUID
    ) -> None:
        give_extra_attempts(
            self.course_progress(ctx),
            self.collection_item(ctx),
            actor=cast(User, ctx.request.user),
            count=int(str(cleaned_data["count"])),
            reason=ctx.reason,
            start_now=bool(cleaned_data.get("start_now", False)),
            expected_course_progress_id=expected,
        )


class GiveExtraAttemptsFromReview(GiveExtraAttempts):
    """The give action on the attempt review page: the run and placement are
    the ones the reviewed sitting was sat at."""

    def _sitting(self, ctx: PanelContext) -> FormProgress:
        return cast(FormProgress, ctx.instance)

    def course_progress(self, ctx: PanelContext) -> CourseProgress:
        return quiz_attempt_facts(self._sitting(ctx)).course_progress

    def collection_item(self, ctx: PanelContext) -> ContentCollectionItem | None:
        return quiz_attempt_facts(self._sitting(ctx)).collection_item

    def decision(self, ctx: PanelContext) -> AttemptDecision | None:
        if not self._sitting(ctx).form.max_attempts:
            return None
        return current_attempt_decision(self._sitting(ctx))


def run_standings(
    ctx: PanelContext, course_progress: CourseProgress
) -> dict[UUID, AttemptStanding]:
    """The run's standings at every placement that holds a sitting or an extra
    attempts entry, read once per request whoever asks: the table's cells, the
    cards and the action share it."""
    return ctx.once(
        ("attempt_standings", course_progress.pk),
        lambda: load_attempt_standings(course_progress, timezone.now()),
    )


def run_extra_attempts_entries(
    ctx: PanelContext, course_progress: CourseProgress
) -> list[ExtraAttemptEntry]:
    """The run's extra attempts entries that have a placement, newest first,
    read once per request: the panel's visibility and its rows share it."""
    return ctx.once(
        ("extra_attempts_entries", course_progress.pk),
        lambda: list(
            ExtraAttemptEntry.objects.filter(
                course_progress=course_progress, collection_item__isnull=False
            ).order_by("-created_at")
        ),
    )


def offered_at_standing(
    standing: AttemptStanding | None, viewer: User, learner: Learner
) -> bool:
    """Whether extra attempts can be given at the placement `standing`
    describes. The caller has already established that the run is current."""
    return (
        standing is not None
        and bool(standing.form.max_attempts)
        and _offered(standing.decision, viewer, learner)
    )


class CourseRowExtraAttemptsMixin(ExtraAttemptsActionMixin):
    """What the row actions of the learner course page share: the run is the
    page's own and a row of a table names the placement, so the quiz, the run
    check and the standing all come from the run's standings."""

    renders_in_footer = False
    row_param = "placement"

    def course_progress(self, ctx: PanelContext) -> CourseProgress:
        return cast(CourseProgress, ctx.instance)

    def standing(self, ctx: PanelContext) -> AttemptStanding:
        placement = cast(ContentCollectionItem, self.get_row_object(ctx))
        return run_standings(ctx, self.course_progress(ctx))[placement.pk]

    def is_earlier_run(self, ctx: PanelContext) -> bool:
        record = self.course_progress(ctx)
        return ctx.once(("earlier_run", record.pk), lambda: is_earlier_run(record))

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[ContentCollectionItem]:
        return ContentCollectionItem.objects.filter(
            pk__in=run_standings(ctx, self.course_progress(ctx)).keys()
        )

    def collection_item(self, ctx: PanelContext) -> ContentCollectionItem | None:
        return cast(ContentCollectionItem, self.get_row_object(ctx))

    def quiz_title(self, ctx: PanelContext) -> str:
        return self.standing(ctx).form.title

    def decision(self, ctx: PanelContext) -> AttemptDecision | None:
        if self.is_earlier_run(ctx):
            return None
        standing = self.standing(ctx)
        return standing.decision if standing.form.max_attempts else None

    def row_is_named(self, ctx: PanelContext) -> bool:
        return "placement" in _action_params(ctx.request)

    def run_offers_rows(self, ctx: PanelContext) -> bool:
        """The table-level check, asked before any row: whether any row could
        offer the action at all."""
        return not self.is_earlier_run(ctx) and (
            cast(User, ctx.request.user).pk != self.course_progress(ctx).learner.user_id
        )


class GiveExtraAttemptsOnCourse(CourseRowExtraAttemptsMixin, GiveExtraAttempts):
    """The give action on the learner course page: a row of the Quiz results
    table names the placement, and the run is the page's own."""

    def is_offered(self, ctx: PanelContext) -> bool:
        if self.row_is_named(ctx):
            return super().is_offered(ctx)
        return self.run_offers_rows(ctx)


class RevokeExtraAttempts(CourseRowExtraAttemptsMixin):
    """Revokes extra attempts the learner has not used at one quiz in one run,
    after a number and a reason. A row of the Extra attempts table names the
    placement."""

    label = confirm_label = "Revoke extra attempts"
    action_name = "revoke_extra_attempts"
    verb = "revoke"
    refused_title = "Extra attempts not revoked"
    confirm_variant = "error"
    template_name = "educator_interface/modal/revoke_extra_attempts_confirmation.html"

    def is_offered(self, ctx: PanelContext) -> bool:
        if not self.row_is_named(ctx):
            return self.run_offers_rows(ctx)
        return self.run_offers_rows(ctx) and self.standing(ctx).unused > 0

    def get_reason_form(
        self, ctx: PanelContext, data: Mapping[str, str] | None = None
    ) -> ReasonForm:
        unused = self.standing(ctx).unused
        # A submit is bounded by the number the dialog opened with, so a count
        # that was fine then but exceeds what is unused now reaches the
        # service and is refused with the current number.
        bound = self.shown_unused(ctx) if data is not None else unused
        return ExtraAttemptsReasonForm(
            data,
            required=True,
            max_count=bound,
            initial_count=unused,
            bound_message=REVOKE_COUNT_MESSAGE.format(bound=bound),
        )

    def shown_unused(self, ctx: PanelContext) -> int:
        """The unused number the dialog opened with, or the current one when
        the submit does not carry it."""
        try:
            return int(ctx.request.POST["unused_shown"])
        except (KeyError, ValueError):
            return self.standing(ctx).unused

    def get_hidden_fields(self, ctx: PanelContext) -> dict[str, str]:
        return {
            **super().get_hidden_fields(ctx),
            "unused_shown": str(self.shown_unused(ctx)),
        }

    def get_title(self, ctx: PanelContext) -> str:
        name = self.learner(ctx).user.display_name
        return f"Revoke extra attempts for {name} at {self.quiz_title(ctx)}?"

    def refusal_on_open(self, ctx: PanelContext) -> str | None:
        refusal = super().refusal_on_open(ctx)
        if refusal is None and self.standing(ctx).unused == 0:
            name = self.learner(ctx).user.display_name
            return NO_UNUSED_MESSAGE.format(name=name, title=self.quiz_title(ctx))
        return refusal

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        standing = self.standing(ctx)
        return {"extra_attempts": standing.extra.count, "unused": standing.unused}

    def apply_change(
        self, ctx: PanelContext, cleaned_data: Mapping[str, object], expected: UUID
    ) -> None:
        revoke_extra_attempts(
            self.course_progress(ctx),
            self.collection_item(ctx),
            actor=cast(User, ctx.request.user),
            count=int(str(cleaned_data["count"])),
            reason=ctx.reason,
            expected_course_progress_id=expected,
        )

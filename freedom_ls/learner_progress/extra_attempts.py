"""Giving a learner extra attempts at one attempt-limited quiz in one run, and
revoking the ones they have not used.

A give or a revoke is a new `ExtraAttemptEntry` row, never an edit: the extra attempts a
placement holds are the rows added up (see `attempts.extra_attempts_from`), so
the rows and the audit log tell the same story in order.
"""

from __future__ import annotations

from enum import StrEnum
from typing import cast
from uuid import UUID

from django.db import transaction
from django.dispatch import Signal
from django.utils import timezone
from django.utils.translation import ngettext

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_progress.attempts import (
    AttemptDecision,
    AttemptRefusal,
    attempt_decision,
    attempt_standing,
    complete_expired_open_sitting,
)
from freedom_ls.learner_progress.models import CourseProgress, ExtraAttemptEntry
from freedom_ls.learner_progress.queries import EarlierRunError, require_current_run

#: Sent once the transaction that changed a run's extra attempts commits, with
#: `sender=CourseProgress` and `course_progress=<the run>`. Defined here and not
#: in `signals.py`, which holds receivers only.
extra_attempts_changed = Signal()

MAX_EXTRA_ATTEMPTS_PER_GIVE = 5


OWN_GIVE_MESSAGE = "You cannot give yourself extra attempts."
OWN_REVOKE_MESSAGE = "You cannot revoke your own extra attempts."
NO_ATTEMPT_LIMIT_MESSAGE = "{title} no longer limits attempts."
REASON_MISSING_MESSAGE = "Give a reason for the change."
REASON_TOO_LONG_MESSAGE = "The reason must be at most {max_length} characters."
COUNT_OUT_OF_RANGE_MESSAGE = "Give between 1 and {max_count} extra attempts."
LEARNER_PASSED_MESSAGE = "{name} has passed this quiz."
NO_RUNNING_WAIT_MESSAGE = "The wait before {name}'s next attempt has already ended."


class ExtraAttemptsCode(StrEnum):
    RUN_RESTARTED = "run_restarted"
    NO_ATTEMPT_LIMIT = "no_attempt_limit"
    OWN_RUN = "own_run"
    REASON_MISSING = "reason_missing"
    REASON_TOO_LONG = "reason_too_long"
    COUNT_OUT_OF_RANGE = "count_out_of_range"
    LEARNER_PASSED = "learner_passed"
    NO_RUNNING_WAIT = "no_running_wait"
    MORE_THAN_UNUSED = "more_than_unused"


class ExtraAttemptsError(ValueError):
    """A give or a revoke was refused. The message is written for staff."""

    def __init__(self, message: str, *, code: ExtraAttemptsCode) -> None:
        super().__init__(message)
        self.code = code


def restarted_message(name: str, verb: str) -> str:
    """The refusal for a give or revoke (`verb`) on a run a restart closed."""
    return f"{name}'s course was restarted. Open the new run to {verb} extra attempts."


def unused_message(name: str, unused: int) -> str:
    """The refusal for a revoke of a number outside one to `unused`."""
    return ngettext(
        "%(name)s has only %(count)d unused extra attempt left.",
        "%(name)s has only %(count)d unused extra attempts left.",
        unused,
    ) % {"name": name, "count": unused}


def _require_open_for_change(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem | None,
    actor: User,
    reason: str,
    expected_course_progress_id: UUID,
    verb: str,
    own_run_message: str,
) -> Form:
    """The quiz's form, when extra attempts may be changed at this placement in
    this run. Raises `ExtraAttemptsError` otherwise. Call it under the course
    progress lock, with `reason` already stripped. `verb` is "give" or
    "revoke"."""
    learner = course_progress.learner
    restarted = ExtraAttemptsError(
        restarted_message(learner.user.display_name, verb),
        code=ExtraAttemptsCode.RUN_RESTARTED,
    )
    try:
        require_current_run(course_progress)
    except EarlierRunError:
        raise restarted from None
    if course_progress.pk != expected_course_progress_id:
        raise restarted
    form = cast("Form | None", collection_item.child if collection_item else None)
    if form is None or not form.max_attempts:
        title = form.title if form else "This quiz"
        raise ExtraAttemptsError(
            NO_ATTEMPT_LIMIT_MESSAGE.format(title=title),
            code=ExtraAttemptsCode.NO_ATTEMPT_LIMIT,
        )
    if actor.pk == learner.user_id:
        raise ExtraAttemptsError(own_run_message, code=ExtraAttemptsCode.OWN_RUN)
    if not reason:
        raise ExtraAttemptsError(
            REASON_MISSING_MESSAGE, code=ExtraAttemptsCode.REASON_MISSING
        )
    if len(reason) > REASON_LENGTH:
        raise ExtraAttemptsError(
            REASON_TOO_LONG_MESSAGE.format(max_length=REASON_LENGTH),
            code=ExtraAttemptsCode.REASON_TOO_LONG,
        )
    return form


def _record(
    *,
    action: str,
    entry: ExtraAttemptEntry,
    form: Form,
    collection_item: ContentCollectionItem,
    before: AttemptDecision,
    after: AttemptDecision,
    start_now: bool,
) -> None:
    course_progress = entry.course_progress
    learner = course_progress.learner
    record_entry(
        action=action,
        actor=entry.actor,
        target=course_progress,
        target_label=f"{form.title}, extra attempts",
        organisation=learner.organisation,
        subjects=[learner],
        reason=entry.reason,
        details={
            "quiz_title": form.title,
            "collection_item_id": str(collection_item.pk),
            "count": entry.count,
            "quiz_max_attempts": form.max_attempts,
            "allowance_before": before.max_attempts,
            "allowance_after": after.max_attempts,
            "attempts_used": before.used,
            "start_now": start_now,
            "replaced_wait_ends": (
                before.wait_ends.isoformat() if before.wait_ends else None
            ),
            "wait_already_ended": before.wait_already_ended,
        },
    )


def give_extra_attempts(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem | None,
    *,
    actor: User,
    count: int,
    reason: str,
    start_now: bool,
    expected_course_progress_id: UUID,
) -> ExtraAttemptEntry:
    """Give the learner `count` extra attempts at this placement in this run.

    With `start_now`, the retry wait running after their latest sitting ends
    too, for the next attempt only: the wait after a later failure applies as
    usual.

    Runs under a lock on the course progress row, so a give and a start for one
    run serialise. `expected_course_progress_id` is the run the dialog opened
    on; a restart since then makes the give refuse. Raises
    `ExtraAttemptsError` when it is refused, leaving nothing written.
    """
    reason = reason.strip()
    with transaction.atomic():
        CourseProgress.objects.select_for_update().get(pk=course_progress.pk)
        form = _require_open_for_change(
            course_progress,
            collection_item,
            actor,
            reason,
            expected_course_progress_id,
            "give",
            OWN_GIVE_MESSAGE,
        )
        # The checks above return a placement for a quiz with a cap.
        placement = cast("ContentCollectionItem", collection_item)
        if not 1 <= count <= MAX_EXTRA_ATTEMPTS_PER_GIVE:
            raise ExtraAttemptsError(
                COUNT_OUT_OF_RANGE_MESSAGE.format(
                    max_count=MAX_EXTRA_ATTEMPTS_PER_GIVE
                ),
                code=ExtraAttemptsCode.COUNT_OUT_OF_RANGE,
            )
        # An expired open sitting is completed first, so the count below is the
        # one the learner sees.
        complete_expired_open_sitting(course_progress, placement)
        before = attempt_decision(course_progress, placement, form, timezone.now())
        if before.refusal is AttemptRefusal.PASSED:
            name = course_progress.learner.user.display_name
            raise ExtraAttemptsError(
                LEARNER_PASSED_MESSAGE.format(name=name),
                code=ExtraAttemptsCode.LEARNER_PASSED,
            )
        if start_now and before.wait_ends is None:
            name = course_progress.learner.user.display_name
            raise ExtraAttemptsError(
                NO_RUNNING_WAIT_MESSAGE.format(name=name),
                code=ExtraAttemptsCode.NO_RUNNING_WAIT,
            )
        entry: ExtraAttemptEntry = ExtraAttemptEntry.objects.create(
            site_id=course_progress.site_id,
            course_progress=course_progress,
            collection_item=placement,
            kind=ExtraAttemptEntry.Kind.GIVEN,
            count=count,
            reason=reason,
            actor=actor,
            actor_label=actor.display_name,
            waives_wait_after=before.used if start_now else None,
        )
        after = attempt_decision(course_progress, placement, form, timezone.now())
        _record(
            action="extra_attempts.given",
            entry=entry,
            form=form,
            collection_item=placement,
            before=before,
            after=after,
            start_now=start_now,
        )
        transaction.on_commit(
            lambda: extra_attempts_changed.send(
                sender=CourseProgress, course_progress=course_progress
            )
        )
    return entry


def revoke_extra_attempts(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem | None,
    *,
    actor: User,
    count: int,
    reason: str,
    expected_course_progress_id: UUID,
) -> ExtraAttemptEntry:
    """Revoke `count` of the extra attempts the learner has not used at this
    placement in this run. A learner who has passed can have them revoked too.

    Runs under the same lock as a give and a start, so the unused number the
    count is checked against cannot change under it. Raises
    `ExtraAttemptsError` when it is refused, leaving nothing written.
    """
    reason = reason.strip()
    with transaction.atomic():
        CourseProgress.objects.select_for_update().get(pk=course_progress.pk)
        form = _require_open_for_change(
            course_progress,
            collection_item,
            actor,
            reason,
            expected_course_progress_id,
            "revoke",
            OWN_REVOKE_MESSAGE,
        )
        # The checks above return a placement for a quiz with a cap.
        placement = cast("ContentCollectionItem", collection_item)
        # An expired open sitting is completed first, so the unused number is
        # the one the learner sees.
        complete_expired_open_sitting(course_progress, placement)
        standing = attempt_standing(course_progress, placement, timezone.now())
        if not 1 <= count <= standing.unused:
            name = course_progress.learner.user.display_name
            raise ExtraAttemptsError(
                unused_message(name, standing.unused),
                code=ExtraAttemptsCode.MORE_THAN_UNUSED,
            )
        entry: ExtraAttemptEntry = ExtraAttemptEntry.objects.create(
            site_id=course_progress.site_id,
            course_progress=course_progress,
            collection_item=placement,
            kind=ExtraAttemptEntry.Kind.REVOKED,
            count=count,
            reason=reason,
            actor=actor,
            actor_label=actor.display_name,
        )
        after = attempt_decision(course_progress, placement, form, timezone.now())
        _record(
            action="extra_attempts.revoked",
            entry=entry,
            form=form,
            collection_item=placement,
            before=standing.decision,
            after=after,
            start_now=False,
        )
        transaction.on_commit(
            lambda: extra_attempts_changed.send(
                sender=CourseProgress, course_progress=course_progress
            )
        )
    return entry

"""Giving a learner extra attempts at one attempt-limited quiz in one run, and
revoking the ones they have not used.

A give or a revoke is a new `ExtraAttemptEntry` row, never an edit: the extra attempts a
placement holds are the rows added up (see `attempts.extra_attempts_from`), so
the rows and the audit log tell the same story in order.
"""

from __future__ import annotations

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


class ExtraAttemptsError(ValueError):
    """A give or a revoke was refused. The message is written for staff."""


def restarted_message(name: str, verb: str) -> str:
    """The refusal for a give or revoke (`verb`) on a run a restart closed."""
    return f"{name}'s course was restarted. Open the new run to {verb} extra attempts."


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
    restarted = ExtraAttemptsError(restarted_message(learner.user.display_name, verb))
    try:
        require_current_run(course_progress)
    except EarlierRunError:
        raise restarted from None
    if course_progress.pk != expected_course_progress_id:
        raise restarted
    form = cast("Form | None", collection_item.child if collection_item else None)
    if form is None or not form.max_attempts:
        title = form.title if form else "This quiz"
        raise ExtraAttemptsError(f"{title} no longer limits attempts.")
    if actor.pk == learner.user_id:
        raise ExtraAttemptsError(own_run_message)
    if not reason:
        raise ExtraAttemptsError("Give a reason for the change.")
    if len(reason) > REASON_LENGTH:
        raise ExtraAttemptsError(
            f"The reason must be at most {REASON_LENGTH} characters."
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
            "You cannot give yourself extra attempts.",
        )
        # The checks above return a placement for a quiz with a cap.
        placement = cast("ContentCollectionItem", collection_item)
        if not 1 <= count <= MAX_EXTRA_ATTEMPTS_PER_GIVE:
            raise ExtraAttemptsError(
                f"Give between 1 and {MAX_EXTRA_ATTEMPTS_PER_GIVE} extra attempts."
            )
        # An expired open sitting is completed first, so the count below is the
        # one the learner sees.
        complete_expired_open_sitting(course_progress, placement)
        before = attempt_decision(course_progress, placement, form, timezone.now())
        if before.refusal is AttemptRefusal.PASSED:
            name = course_progress.learner.user.display_name
            raise ExtraAttemptsError(f"{name} has passed this quiz.")
        if start_now and before.wait_ends is None:
            name = course_progress.learner.user.display_name
            raise ExtraAttemptsError(
                f"The wait before {name}'s next attempt has already ended."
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
            "You cannot revoke your own extra attempts.",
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
                ngettext(
                    "%(name)s has only %(count)d unused extra attempt left.",
                    "%(name)s has only %(count)d unused extra attempts left.",
                    standing.unused,
                )
                % {"name": name, "count": standing.unused}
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

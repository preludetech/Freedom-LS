"""Resolving form attempts inside a course progress record.

`form_engine` answers "which attempt at this form is open for this user"; that
is the right question for a form sat on its own, and the wrong one here. A
learner holding two registrations for one course has two records, and an attempt
begun under one must never be resumed under the other -- so the course asks
"which attempt at this placement is open in this record", which only a
`CourseFormAttempt` can answer.

Every course-side caller goes through here, so an attempt is only ever resolved
against the record it was begun in. Nothing outside this module may resolve one
from `(user, form)`: that question cannot tell two records of the same course
apart, and it cannot tell a course attempt from a standalone one.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import cast
from uuid import UUID

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.form_engine.enums import DisturbanceKind
from freedom_ls.form_engine.models import Form, FormDeclaration, FormProgress
from freedom_ls.form_engine.queries import quiz_verdict
from freedom_ls.learner_progress.disturbance import DisturbanceRule, away_at
from freedom_ls.learner_progress.models import (
    CourseFormAttempt,
    CourseProgress,
    ExtraAttemptEntry,
)
from freedom_ls.learner_progress.queries import require_current_run

# A sitting opened this recently is reused by a second start rather than finalised:
# a double click or two tabs opened together belong to one sitting.
START_REUSE_WINDOW = timedelta(seconds=10)


def get_open_course_form_attempt(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> CourseFormAttempt | None:
    """The learner's open course form attempt at this placement in this record, if any."""
    return (
        CourseFormAttempt.objects.filter(
            course_progress=course_progress,
            collection_item=collection_item,
            form_progress__completed_time__isnull=True,
        )
        .select_related("form_progress__form")
        .order_by("-form_progress__start_time")
        .first()
    )


def get_latest_incomplete(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> FormProgress | None:
    """The learner's open attempt at this placement in this record, if any."""
    course_attempt = get_open_course_form_attempt(course_progress, collection_item)
    return course_attempt.form_progress if course_attempt else None


def _open_sitting_unless_expired(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
    *,
    disturbance: DisturbanceRule | None,
    spared_before: datetime | None,
) -> FormProgress | None:
    """The open sitting at this placement, after completing it if its time has
    run out or, under a disturbance rule, if the learner has been away from it.
    Call it under the course progress lock."""
    attempt = get_open_course_form_attempt(course_progress, collection_item)
    if attempt is None:
        return None
    sitting = attempt.form_progress
    now = timezone.now()
    if sitting.complete_if_expired(now):
        return None
    if disturbance is not None:
        instant = away_at(attempt, now, spared_before=spared_before)
        if instant is not None and sitting.complete_disturbed(
            DisturbanceKind.AWAY, instant, disturbance.outcome
        ):
            return None
    return sitting


def complete_expired_open_sitting(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> None:
    """Complete the open sitting at this placement if its time has run out, so
    a count taken next is the one the learner sees. Call it under the course
    progress lock."""
    _open_sitting_unless_expired(
        course_progress, collection_item, disturbance=None, spared_before=None
    )


def latest_attempt(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> FormProgress | None:
    """This record's most recent attempt at this placement, complete or not."""
    course_attempt = (
        CourseFormAttempt.objects.filter(
            course_progress=course_progress, collection_item=collection_item
        )
        .select_related("form_progress__form")
        .order_by("-form_progress__start_time")
        .first()
    )
    return course_attempt.form_progress if course_attempt else None


def ensure_attempt(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> FormProgress:
    """This record's latest attempt at this placement, started if there is none.

    Unlike `get_or_create_incomplete`, a finished attempt satisfies this: the
    callers are seeding fixtures that need *an* attempt to hang answers off, not
    an open one to carry a learner forward.
    """
    return latest_attempt(course_progress, collection_item) or get_or_create_incomplete(
        course_progress, collection_item
    )


def get_or_create_incomplete(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> FormProgress:
    """The learner's open attempt at this placement, or a fresh one.

    The attempt and its course side are written together: a `FormProgress` with
    no `CourseFormAttempt` reads as one sat outside a course, so a half-written
    pair would silently stop counting toward the record's percentage.

    Raises `EarlierRunError` for a run a restart has closed: a sitting there
    would be one nothing can ever close or count.
    """
    require_current_run(course_progress)
    incomplete = get_latest_incomplete(course_progress, collection_item)
    if incomplete:
        return incomplete

    with transaction.atomic():
        attempt: FormProgress = FormProgress.objects.create(
            site_id=course_progress.site_id,
            user=course_progress.learner.user,
            form=collection_item.child,
        )
        CourseFormAttempt.objects.create(
            site_id=course_progress.site_id,
            course_progress=course_progress,
            collection_item=collection_item,
            form_progress=attempt,
        )
    return attempt


def finalise_stale_incomplete(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
    *,
    kept_if_untouched_since: datetime | None = None,
    disturbance: DisturbanceRule | None,
) -> FormProgress | None:
    """For submit-on-exit forms: complete the learner's open attempt, if there is one.

    A sitting under a disturbance rule is never finalised here: it ends by its
    rule, so reopening the quiz does not end it.

    An attempt last touched at or before `kept_if_untouched_since` was interrupted, not
    left, so it stays open for the learner to continue. Safe for save-on-exit forms
    (no-op) and idempotent via complete().
    """
    form = cast("Form", collection_item.child)
    if disturbance is not None or not form.submit_on_exit:
        return None
    incomplete = get_latest_incomplete(course_progress, collection_item)
    if incomplete is None:
        return None
    if (
        kept_if_untouched_since is not None
        and incomplete.last_updated_time <= kept_if_untouched_since
    ):
        return None
    incomplete.complete()
    return incomplete


def _kept_open(open_sitting: FormProgress, *, signing: bool) -> bool:
    """Whether a new start should carry on with this open sitting rather than
    finalise it: it is unanswered and either a double start or, when the
    learner is signing, not yet signed."""
    if open_sitting.answers.exists():
        return False
    if open_sitting.start_time >= timezone.now() - START_REUSE_WINDOW:
        return True
    # Nothing is served for an unsigned sitting until it is signed, so the
    # learner never left it; finalising it would leave an attempt with no
    # declaration.
    return (
        signing
        and not FormDeclaration.objects.filter(form_progress=open_sitting).exists()
    )


def close_left_signed_sitting(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
    *,
    kept_if_untouched_since: datetime | None = None,
    disturbance: DisturbanceRule | None,
) -> FormProgress | None:
    """The open sitting a declaration quiz should resume, after finalising one
    the learner left (submit-on-exit forms only).

    The counterpart of `start_attempt` for a start that signs nothing: it
    decides under the same lock, and by the same rules, whether the open
    sitting carries on. An unsigned sitting is never finalised here, since the
    learner is sent to sign it. Returns None when no sitting is left open.
    """
    with transaction.atomic():
        CourseProgress.objects.select_for_update().get(pk=course_progress.pk)
        require_current_run(course_progress)
        open_sitting = _open_sitting_unless_expired(
            course_progress,
            collection_item,
            disturbance=disturbance,
            spared_before=kept_if_untouched_since,
        )
        if open_sitting is None or _kept_open(open_sitting, signing=True):
            return open_sitting
        finalised = finalise_stale_incomplete(
            course_progress,
            collection_item,
            kept_if_untouched_since=kept_if_untouched_since,
            disturbance=disturbance,
        )
        return None if finalised is not None else open_sitting


class AttemptRefusal(StrEnum):
    PASSED = "passed"
    NO_ATTEMPTS_LEFT = "no_attempts_left"
    WAITING = "waiting"


@dataclass(frozen=True)
class AttemptDecision:
    """Whether a new sitting may start at a placement, and the numbers a page shows."""

    used: int
    max_attempts: int
    left: int | None
    opens_at: datetime | None = None
    remaining_seconds: int = 0
    refusal: AttemptRefusal | None = None
    # When a retry wait still running ends, whatever the refusal: a give at a
    # spent cap can still offer to end the wait that would follow it.
    wait_ends: datetime | None = None
    # Staff ended a wait that would still be running. A revoke does not bring
    # it back, so a later give says so instead of offering to end it.
    wait_already_ended: bool = False


@dataclass(frozen=True)
class ExtraAttempts:
    """Extra attempts at one placement in one run: given minus revoked."""

    count: int = 0
    waives_wait_after: frozenset[int] = frozenset()


NO_EXTRA_ATTEMPTS = ExtraAttempts()


def extra_attempts_from(
    extra_attempts_entries: Sequence[ExtraAttemptEntry],
) -> ExtraAttempts:
    """The extra attempts one placement's rows in one run add up to. Runs no query."""
    net = sum(
        row.count if row.kind == ExtraAttemptEntry.Kind.GIVEN else -row.count
        for row in extra_attempts_entries
    )
    return ExtraAttempts(
        count=max(net, 0),
        waives_wait_after=frozenset(
            row.waives_wait_after
            for row in extra_attempts_entries
            if row.waives_wait_after is not None
        ),
    )


def load_extra_attempts_for(
    course_progress_ids: Collection[UUID],
) -> dict[UUID, dict[UUID, ExtraAttempts]]:
    """Extra attempts per placement, per run, in one query."""
    # The base manager: a report gathers with no request in scope, and the run
    # ids already pin the site. A row whose placement was removed has no
    # placement to count at, so it is left out.
    rows = ExtraAttemptEntry._base_manager.filter(
        course_progress_id__in=course_progress_ids, collection_item__isnull=False
    )
    grouped: defaultdict[UUID, defaultdict[UUID, list[ExtraAttemptEntry]]] = (
        defaultdict(lambda: defaultdict(list))
    )
    for row in rows:
        grouped[row.course_progress_id][cast("UUID", row.collection_item_id)].append(
            row
        )
    return {
        run_id: {
            placement_id: extra_attempts_from(entries)
            for placement_id, entries in placements.items()
        }
        for run_id, placements in grouped.items()
    }


def load_extra_attempts(
    course_progress: CourseProgress, collection_item: ContentCollectionItem
) -> ExtraAttempts:
    """The extra attempts at this placement in this run, in one query."""
    by_placement = load_extra_attempts_for([course_progress.pk]).get(
        course_progress.pk, {}
    )
    return by_placement.get(collection_item.pk, ExtraAttempts())


class AttemptRefused(Exception):  # noqa: N818
    """A start was refused under the lock. Carries the decision that refused it."""

    def __init__(self, decision: AttemptDecision) -> None:
        super().__init__(decision.refusal)
        self.decision = decision


def _unwaived_wait_ends(
    form: Form, sittings: Sequence[FormProgress]
) -> datetime | None:
    """When the wait after the latest failed sitting ends, ignoring any wait
    staff ended. None when the form has no waits or the latest sitting did not
    fail."""
    waits = form.retry_wait_minutes
    if not waits or not sittings or quiz_verdict(form, sittings[0]) is not False:
        return None
    # Entry N follows the Nth failure at this placement, and the last entry
    # repeats for every failure after the list runs out.
    failures = sum(1 for sitting in sittings if quiz_verdict(form, sitting) is False)
    wait = waits[min(failures, len(waits)) - 1]
    return cast("datetime", sittings[0].completed_time) + timedelta(minutes=wait)


def decide_attempt(
    form: Form,
    sittings: Sequence[FormProgress],
    now: datetime,
    extra: ExtraAttempts = NO_EXTRA_ATTEMPTS,
) -> AttemptDecision:
    """The one place the attempt limit is decided, over sittings already loaded.

    `sittings` are the completed sittings at one placement in one course
    progress record, newest first by `completed_time`. Runs no query, so a
    report holding a page of learners' sittings can ask per learner. `now` is
    passed in so the caller under the lock and the page that explains the
    refusal can be tested against a fixed instant.

    `extra` raises the cap of a form that has one; a form with only a wait has
    no cap to raise, so it is ignored there."""
    used = len(sittings)
    if not form.is_attempt_limited():
        return AttemptDecision(used=used, max_attempts=0, left=None)
    allowance = form.max_attempts + extra.count if form.max_attempts else 0
    left = max(allowance - used, 0) if form.max_attempts else None
    # A pass is checked first: passing as the last allowed sitting reads as
    # passed, not as out of attempts.
    latest_verdict = quiz_verdict(form, sittings[0]) if sittings else None
    ends = _unwaived_wait_ends(form, sittings)
    running = ends if ends is not None and now < ends else None
    # A waiver ends the wait that follows this many completed sittings.
    waived = running is not None and len(sittings) in extra.waives_wait_after
    wait_ends = None if waived else running
    # opens_at is set only under WAITING, so it is None under every other refusal.
    opens_at: datetime | None = None
    if latest_verdict is True:
        refusal = AttemptRefusal.PASSED
    elif left == 0:
        refusal = AttemptRefusal.NO_ATTEMPTS_LEFT
    elif wait_ends is not None:
        refusal = AttemptRefusal.WAITING
        opens_at = wait_ends
    else:
        refusal = None
    remaining_seconds = math.ceil((opens_at - now).total_seconds()) if opens_at else 0
    return AttemptDecision(
        used=used,
        max_attempts=allowance,
        left=left,
        opens_at=opens_at,
        remaining_seconds=remaining_seconds,
        refusal=refusal,
        wait_ends=wait_ends,
        wait_already_ended=waived,
    )


def attempt_decision(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
    form: Form,
    now: datetime,
) -> AttemptDecision:
    """`decide_attempt` for the sittings this record holds at this placement."""
    return decide_attempt(
        form,
        list(completed_attempts(course_progress, collection_item)),
        now,
        load_extra_attempts(course_progress, collection_item),
    )


def start_refusal(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
    now: datetime,
) -> AttemptDecision | None:
    """The decision, when it refuses a start that would create a sitting.

    None when the form is not attempt-limited, when an open sitting is held
    (the learner resumes it whatever the count says), or when the start is
    allowed. The gate and the locked start both ask here, so the advisory
    answer and the enforced one cannot drift apart."""
    form = cast("Form", collection_item.child)
    if (
        not form.is_attempt_limited()
        or get_latest_incomplete(course_progress, collection_item) is not None
    ):
        return None
    decision = attempt_decision(course_progress, collection_item, form, now)
    return decision if decision.refusal is not None else None


def start_attempt(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
    *,
    kept_if_untouched_since: datetime | None = None,
    disturbance: DisturbanceRule | None,
    declaration: FormDeclaration | None = None,
) -> FormProgress:
    """Begin, or resume, the learner's sitting at this placement.

    Runs under a lock on the course progress row, so two starts for one record
    serialise instead of each finalising the other's brand-new sitting. An open
    sitting started within `START_REUSE_WINDOW` and not yet answered is reused
    untouched, since that is a double start; any other is finalised first for
    submit-on-exit forms (see `finalise_stale_incomplete`). A sitting the
    learner has been away from, under a `disturbance` rule, is completed first,
    so the attempt count and any retry wait include it.

    `declaration` is an unsaved `FormDeclaration` with its text, typed name and
    IP address set. It is saved against the sitting returned, in the same
    transaction that creates or resumes it, unless that sitting is already
    signed. The lock is what stops two posts of one signature writing two rows.

    Raises `AttemptRefused` when the form limits attempts and the learner may
    not start another sitting. Nothing is created then, but a stale sitting
    completed on the way stays completed.
    """
    with transaction.atomic():
        CourseProgress.objects.select_for_update().get(pk=course_progress.pk)
        require_current_run(course_progress)
        open_sitting = _open_sitting_unless_expired(
            course_progress,
            collection_item,
            disturbance=disturbance,
            spared_before=kept_if_untouched_since,
        )
        reusable = open_sitting is not None and _kept_open(
            open_sitting, signing=declaration is not None
        )
        if not reusable:
            finalise_stale_incomplete(
                course_progress,
                collection_item,
                kept_if_untouched_since=kept_if_untouched_since,
                disturbance=disturbance,
            )
        # Asked after the stale handling, so a sitting the lines above just
        # completed is counted.
        refused = start_refusal(course_progress, collection_item, timezone.now())
        if refused is None:
            sitting = get_or_create_incomplete(course_progress, collection_item)
            if (
                declaration is not None
                and not FormDeclaration.objects.filter(form_progress=sitting).exists()
            ):
                declaration.form_progress = sitting
                # Set from the record, as get_or_create_incomplete does for the
                # sitting, so the declaration shares its sitting's site with no
                # request in scope.
                declaration.site_id = course_progress.site_id
                declaration.save()
            return sitting
    # Raised after the block so the transaction commits: a stale sitting completed
    # above stays completed.
    raise AttemptRefused(refused)


@dataclass(frozen=True)
class SittingsAtPlacement:
    """Whether this record holds an open sitting, and a finished one, at a placement."""

    has_open: bool
    has_completed: bool


def sittings_at_placement(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> SittingsAtPlacement:
    """Both flags from one query, for a caller that offers something for each: the open
    sitting can be submitted as it stands, the finished one has results to show."""
    completed_times = CourseFormAttempt.objects.filter(
        course_progress=course_progress, collection_item=collection_item
    ).values_list("form_progress__completed_time", flat=True)
    times = list(completed_times)
    return SittingsAtPlacement(
        has_open=any(time is None for time in times),
        has_completed=any(time is not None for time in times),
    )


def latest_sitting_was_disturbed(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> bool:
    """Whether the learner's newest sitting at this placement is finished and
    was ended by a disturbance. False while a sitting is open, because an open
    sitting is newer than any finished one."""
    return bool(
        FormProgress.objects.filter(
            course_attempt__course_progress=course_progress,
            course_attempt__collection_item=collection_item,
        )
        .order_by("-start_time")
        .values_list("disturbance_kind", flat=True)[:1]
        .first()
    )


def completed_attempts(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> QuerySet[FormProgress]:
    """This record's finished attempts at this placement, newest first.

    Filtered through the reverse one-to-one, so callers keep working in
    `FormProgress` -- what they actually read is the score and the verdict.
    `select_related("form")` because every caller reaches for
    `form.quiz_pass_percentage` to decide whether the attempt passed.
    """
    return (
        FormProgress.objects.filter(
            course_attempt__course_progress=course_progress,
            course_attempt__collection_item=collection_item,
            completed_time__isnull=False,
        )
        .select_related("form")
        .order_by("-completed_time")
    )


def latest_completed_attempts(
    course_progress: CourseProgress,
) -> dict[UUID, FormProgress]:
    """This record's newest finished attempt at each placement, keyed by collection item id.

    One query for the whole record, so a page listing every result in the course
    does not read each placement on its own."""
    latest: dict[UUID, FormProgress] = {}
    attempts = (
        FormProgress.objects.filter(
            course_attempt__course_progress=course_progress,
            course_attempt__collection_item__isnull=False,
            completed_time__isnull=False,
        )
        .select_related("form", "course_attempt")
        .order_by("-completed_time")
    )
    for attempt in attempts:
        item_id = attempt.course_attempt.collection_item_id
        if item_id is not None:
            latest.setdefault(item_id, attempt)
    return latest


def unused_extra_attempts(
    decision: AttemptDecision, extra: ExtraAttempts, has_open: bool
) -> int:
    """How many of the extra attempts the learner has not used, so how many
    staff may still revoke."""
    # An open sitting has not been counted as used yet, but it has taken one of
    # the attempts left.
    return max(0, min(extra.count, (decision.left or 0) - int(has_open)))


@dataclass(frozen=True)
class AttemptStanding:
    """What one run holds at one placement now."""

    collection_item_id: UUID
    form: Form
    decision: AttemptDecision
    extra: ExtraAttempts
    has_open: bool

    @property
    def unused(self) -> int:
        return unused_extra_attempts(self.decision, self.extra, self.has_open)


def _build_standings(
    course_progress: CourseProgress,
    now: datetime,
    placement: ContentCollectionItem | None,
) -> dict[UUID, AttemptStanding]:
    """The standings of every placement of this run that holds a sitting or an
    extra attempts entry, or of `placement` alone, which is always included."""
    sittings = CourseFormAttempt.objects.filter(
        course_progress=course_progress, collection_item__isnull=False
    )
    if placement is not None:
        sittings = sittings.filter(collection_item=placement)
    attempts = list(
        sittings.select_related("form_progress__form").order_by(
            "-form_progress__completed_time"
        )
    )
    completed: defaultdict[UUID, list[FormProgress]] = defaultdict(list)
    forms: dict[UUID, Form] = {}
    open_placements: set[UUID] = set()
    for attempt in attempts:
        placement_id = cast("UUID", attempt.collection_item_id)
        forms[placement_id] = attempt.form_progress.form
        if attempt.form_progress.completed_time is None:
            open_placements.add(placement_id)
        else:
            completed[placement_id].append(attempt.form_progress)
    extras = load_extra_attempts_for([course_progress.pk]).get(course_progress.pk, {})
    if placement is not None:
        extras = {pk: held for pk, held in extras.items() if pk == placement.pk}
        forms.setdefault(placement.pk, cast("Form", placement.child))
    # A placement that holds entries and no sitting has no form loaded yet.
    unloaded = [placement_id for placement_id in extras if placement_id not in forms]
    if unloaded:
        form_ids = dict(
            ContentCollectionItem.objects.filter(
                pk__in=unloaded,
                child_type=ContentType.objects.get_for_model(Form),
            ).values_list("pk", "child_id")
        )
        loaded = Form.objects.in_bulk(form_ids.values())
        forms.update(
            {
                placement_id: loaded[child_id]
                for placement_id, child_id in form_ids.items()
                if child_id in loaded
            }
        )
    return {
        placement_id: AttemptStanding(
            collection_item_id=placement_id,
            form=form,
            decision=decide_attempt(
                form,
                completed[placement_id],
                now,
                extras.get(placement_id, NO_EXTRA_ATTEMPTS),
            ),
            extra=extras.get(placement_id, NO_EXTRA_ATTEMPTS),
            has_open=placement_id in open_placements,
        )
        for placement_id, form in forms.items()
    }


def load_attempt_standings(
    course_progress: CourseProgress, now: datetime
) -> dict[UUID, AttemptStanding]:
    """Every placement of this run that holds a sitting or an extra attempts
    entry, in a fixed number of queries whatever the quiz count."""
    return _build_standings(course_progress, now, None)


def attempt_standing(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
    now: datetime,
) -> AttemptStanding:
    """What this run holds at one placement now, whether or not it holds a
    sitting or an extra attempts entry there."""
    return _build_standings(course_progress, now, collection_item)[collection_item.pk]

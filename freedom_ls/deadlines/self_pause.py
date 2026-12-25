"""A learner pausing their own course: whether they may, and the pause itself.

The pause and resume services in `actions` serve staff and the system; this module adds the
rules that apply only when the learner is the actor."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from django.db import transaction
from django.utils import formats, timezone
from django.utils.translation import gettext, gettext_lazy

from freedom_ls.audit_log.models import REASON_LENGTH as REASON_LENGTH
from freedom_ls.base.date_display import DATE_DISPLAY_FORMAT
from freedom_ls.deadlines.actions import (
    ALREADY_PAUSED_MESSAGE,
    COMPLETE_MESSAGE,
    RESTARTED_MESSAGE,
    DeadlineActionCode,
    DeadlineActionError,
    local_today,
    locked_record,
    pause_course,
    resume_course,
)
from freedom_ls.deadlines.consequences import has_access_ended
from freedom_ls.deadlines.loader import get_deadline_policy
from freedom_ls.deadlines.models import CoursePause
from freedom_ls.deadlines.policy import ResolvedDeadlinePolicy
from freedom_ls.deadlines.queries import open_pause
from freedom_ls.deadlines.resolver import course_deadlines
from freedom_ls.learner_progress.models import CourseFormAttempt, CourseProgress
from freedom_ls.learner_progress.queries import is_earlier_run

# Lazy because they are built at import time, before any language is active.
NOT_ENABLED_MESSAGE = gettext_lazy(
    "You can't pause this course yourself. Ask your educator."
)
ACCESS_ENDED_MESSAGE = gettext_lazy(
    "Your access to this course has ended. Ask your educator to restore it."
)
OPEN_TIMED_SITTING_MESSAGE = gettext_lazy(
    "Finish or submit your open quiz before pausing."
)


def used_up_message(max_pauses: int) -> str:
    if max_pauses == 1:
        return gettext("You have used your only pause.")
    return gettext("You have used all %(count)d of your pauses.") % {
        "count": max_pauses
    }


SELF_RESUME_REASON = "Resumed by the learner."


@dataclass(frozen=True)
class SelfPauseDecision:
    enabled: bool
    may_pause: bool
    refusal: str
    refusal_code: DeadlineActionCode | None
    max_pauses: int
    pauses_used: int
    max_pause_days: int
    latest_resume_on: date | None

    @property
    def pauses_left(self) -> int:
        # Staff pauses count too and are not limited, so the count can pass the maximum.
        return max(0, self.max_pauses - self.pauses_used)

    @property
    def refused_by_count(self) -> bool:
        """Whether the pause limit is the reason. A learner who fails an earlier check
        may also have no pauses left to use, so the code is compared, not the count."""
        return self.refusal_code == DeadlineActionCode.PAUSES_USED_UP


def count_pauses(record: CourseProgress) -> int:
    """Every pause on the record, staff and system pauses included: the count the pause
    limit is checked against."""
    # _base_manager: the count must be right with no site in the ambient context.
    return CoursePause._base_manager.filter(course_progress=record).count()


def self_pause_decision(
    record: CourseProgress,
    *,
    now: datetime | None = None,
    policy: ResolvedDeadlinePolicy | None = None,
) -> SelfPauseDecision:
    """Whether the record's learner may pause the course now, and the pause limits to show.

    `policy` is the record's resolved policy when the caller already has it, so course
    detail resolves it once."""
    now = now or timezone.now()
    policy = policy or get_deadline_policy().resolve(record)
    if not policy.learners_may_pause or policy.max_pauses == 0:
        # With no count limit a learner could pause and resume at once, repeatedly, and the
        # whole-day shift would move every deadline a day each time.
        return SelfPauseDecision(
            enabled=False,
            may_pause=False,
            refusal=str(NOT_ENABLED_MESSAGE),
            refusal_code=DeadlineActionCode.NOT_ENABLED,
            max_pauses=policy.max_pauses,
            pauses_used=0,
            max_pause_days=policy.max_pause_days,
            latest_resume_on=None,
        )
    pauses_used = count_pauses(record)
    latest = (
        local_today(record, now) + timedelta(days=policy.max_pause_days)
        if policy.max_pause_days
        else None
    )
    refusal_code, refusal = _first_refusal(record, policy, pauses_used, now)
    return SelfPauseDecision(
        enabled=True,
        may_pause=refusal_code is None,
        refusal=refusal,
        refusal_code=refusal_code,
        max_pauses=policy.max_pauses,
        pauses_used=pauses_used,
        max_pause_days=policy.max_pause_days,
        latest_resume_on=latest,
    )


def _first_refusal(
    record: CourseProgress,
    policy: ResolvedDeadlinePolicy,
    pauses_used: int,
    now: datetime,
) -> tuple[DeadlineActionCode | None, str]:
    """The code and learner copy for the first check that fails, or (None, "") when the
    learner may pause."""
    if is_earlier_run(record):
        return DeadlineActionCode.RESTARTED, str(RESTARTED_MESSAGE)
    if record.completed_time is not None:
        return DeadlineActionCode.COMPLETE, str(COMPLETE_MESSAGE)
    if open_pause(record, now) is not None:
        return DeadlineActionCode.ALREADY_PAUSED, str(ALREADY_PAUSED_MESSAGE)
    time_limit = course_deadlines(record, now=now, items=False).time_limit
    if has_access_ended(time_limit, policy, now):
        return DeadlineActionCode.ACCESS_ENDED, str(ACCESS_ENDED_MESSAGE)
    if pauses_used >= policy.max_pauses:
        return DeadlineActionCode.PAUSES_USED_UP, used_up_message(policy.max_pauses)
    if _has_open_timed_sitting(record, now):
        return DeadlineActionCode.OPEN_TIMED_SITTING, str(OPEN_TIMED_SITTING_MESSAGE)
    return None, ""


def _has_open_timed_sitting(record: CourseProgress, now: datetime) -> bool:
    """Whether a timed quiz sitting on the record is still running.

    Its clock keeps running through a pause, and the pause closes the routes
    that would finish it, so the sitting would be submitted with whatever was
    saved."""
    open_timed = CourseFormAttempt._base_manager.filter(
        course_progress=record,
        form_progress__completed_time__isnull=True,
        form_progress__form__time_limit_minutes__isnull=False,
    ).select_related("form_progress__form")
    return any(not attempt.form_progress.is_expired(now) for attempt in open_timed)


def self_pause_course(
    record: CourseProgress,
    *,
    reason: str,
    planned_resume_on: date | None = None,
    now: datetime | None = None,
) -> CoursePause:
    now = now or timezone.now()
    with transaction.atomic():
        # Counting and creating under one row lock keeps two concurrent posts from both
        # passing the count check.
        locked = locked_record(record)
        decision = self_pause_decision(locked, now=now)
        if decision.refusal_code is not None:
            raise DeadlineActionError(decision.refusal, code=decision.refusal_code)
        latest = decision.latest_resume_on
        if latest is not None:
            if planned_resume_on is None:
                # The pause then ends on that date by the read rule, whether or not a
                # sweep runs.
                planned_resume_on = latest
            elif planned_resume_on > latest:
                raise DeadlineActionError(
                    gettext("Pick a resume date on or before %(date)s.")
                    % {"date": formats.date_format(latest, DATE_DISPLAY_FORMAT)},
                    code=DeadlineActionCode.RESUME_DATE_TOO_LATE,
                )
        # Staff may pause with no reason; a learner pausing themselves must give one.
        if not reason.strip():
            raise DeadlineActionError(
                gettext("Give a reason."), code=DeadlineActionCode.REASON_MISSING
            )
        return pause_course(
            locked,
            actor=locked.learner.user,
            reason=reason,
            planned_resume_on=planned_resume_on,
            now=now,
        )


def is_self_pause(pause: CoursePause, record: CourseProgress) -> bool:
    # A pause with no started_by was made by staff or the system, never by the learner.
    return (
        pause.started_by_id is not None
        and pause.started_by_id == record.learner.user_id
    )


def self_resume_course(
    record: CourseProgress, *, now: datetime | None = None
) -> CoursePause | None:
    """End the learner's own open pause. None, writing nothing, when nothing is paused.

    A pause staff started stays staff's to end."""
    now = now or timezone.now()
    with transaction.atomic():
        locked = locked_record(record)
        pause = open_pause(locked, now)
        if pause is None:
            return None
        if not is_self_pause(pause, locked):
            raise DeadlineActionError(
                gettext("Your educator paused this course. Only they can resume it."),
                code=DeadlineActionCode.PAUSED_BY_EDUCATOR,
            )
        return resume_course(
            locked,
            actor=locked.learner.user,
            reason=SELF_RESUME_REASON,
            now=now,
        )

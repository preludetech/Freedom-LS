"""The reminder work the housekeeping sweep hands out in batches of records.

Everything here runs with no request, so each read goes through `_base_manager` with an
explicit site and every notification is given its `site_id`."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from functools import partial
from itertools import batched
from typing import NamedTuple
from uuid import UUID

import sentry_sdk

from django.contrib.sites.models import Site
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.tasks import task
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.comms.models import NO_LINK
from freedom_ls.comms.notify import raise_notification
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.deadlines.actions import course_webhook_payload
from freedom_ls.deadlines.loader import get_deadline_policy
from freedom_ls.deadlines.models import (
    DeadlineReminder,
    DeadlineReminderKind,
    PendingEducatorRecount,
)
from freedom_ls.deadlines.policy import ResolvedDeadlinePolicy
from freedom_ls.deadlines.queries import scanned_course_progress
from freedom_ls.deadlines.reminders import (
    ReminderClaim,
    UnmetDeadline,
    educator_summary,
    learner_summary,
    reminder_for,
    unmet_deadlines,
)
from freedom_ls.deadlines.resolver import CourseDeadlines, course_deadlines_for
from freedom_ls.learner_management.models import Cohort, CohortCourseRegistration
from freedom_ls.learner_management.queries import educators_of
from freedom_ls.learner_management.utils import fire_webhook_event_on_commit
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import (
    completed_collection_item_ids_by_course_progress,
)

# Records per remind_deadlines task, so one task stays well inside the worker's time limit.
REMINDER_BATCH_SIZE = 200
# How long a queued educator recount may wait before a new miss queues another.
RECOUNT_MARKER_MAX_AGE = timedelta(hours=1)

ReminderKey = tuple[UUID, UUID | None, str, int, datetime]


class _EducatorTarget(NamedTuple):
    """What a newly missed deadline's educators are counted under: the cohort registration
    for a cohort learner's record, the course for an individually registered learner's."""

    cohort_registration_id: UUID | None
    course_id: UUID


class _BatchState(NamedTuple):
    deadlines: dict[UUID, CourseDeadlines]
    policies: dict[UUID, ResolvedDeadlinePolicy]
    completed: dict[UUID, set[UUID]]
    # Reminder keys already claimed for the batch's records.
    existing: set[ReminderKey]
    item_titles: dict[UUID, str]


def _key(record: CourseProgress, claim: ReminderClaim) -> ReminderKey:
    return (
        record.pk,
        claim.collection_item_id,
        claim.kind,
        claim.days_before,
        claim.due_at,
    )


def _batch_state(records: list[CourseProgress], now: datetime) -> _BatchState:
    """Everything the reminder decisions read, at a fixed number of queries whatever the
    number of records."""
    ids = [record.pk for record in records]
    deadlines = course_deadlines_for(records, now=now)
    completed = completed_collection_item_ids_by_course_progress(ids)
    unmet_item_ids = {
        deadline.collection_item_id
        for record in records
        for deadline in unmet_deadlines(
            deadlines[record.pk], completed.get(record.pk, set())
        )
        if deadline.collection_item_id is not None
    }
    items = ContentCollectionItem._base_manager.filter(
        pk__in=unmet_item_ids
    ).prefetch_related("child")
    return _BatchState(
        deadlines=deadlines,
        policies=get_deadline_policy().resolve_for(records),
        completed=completed,
        existing=set(
            DeadlineReminder._base_manager.filter(
                course_progress_id__in=ids
            ).values_list(
                "course_progress_id",
                "collection_item_id",
                "kind",
                "days_before",
                "due_at",
            )
        ),
        item_titles={
            item.pk: item.child.title for item in items if item.child is not None
        },
    )


def _with_reminder_relations(
    records: QuerySet[CourseProgress],
) -> QuerySet[CourseProgress]:
    """The relations the reminder and recount tasks read from every record."""
    return records.select_related(
        "site", "course", "learner__user", "learner__organisation"
    )


@task()
def remind_deadlines(site_id: int, course_progress_ids: list[str]) -> None:
    """Claim and raise the reminders the given records have earned at this moment."""
    now = timezone.now()
    site = Site.objects.get(pk=site_id)
    records = list(
        _with_reminder_relations(
            scanned_course_progress(site, [UUID(pk) for pk in course_progress_ids])
        )
    )
    state = _batch_state(records, now)
    cohort_registration_ids: set[UUID] = set()
    course_ids: set[UUID] = set()
    for record in records:
        try:
            educator_target = _remind_record(record, state, now)
        # Broad on purpose: whatever goes wrong with one learner's record must not
        # stop the reminders of the rest of the batch. Sentry carries it.
        except Exception as exc:
            sentry_sdk.capture_exception(exc)
        else:
            if educator_target is not None:
                if educator_target.cohort_registration_id is not None:
                    cohort_registration_ids.add(educator_target.cohort_registration_id)
                else:
                    course_ids.add(educator_target.course_id)
    # Enqueued after the batch so a registration or course with many learners in it gets
    # one recount, and on commit so the recount never runs ahead of the claims it counts.
    for cohort_registration_id in cohort_registration_ids:
        transaction.on_commit(
            partial(
                _enqueue_recount,
                site_id,
                cohort_registration_id=cohort_registration_id,
            )
        )
    for course_id in course_ids:
        transaction.on_commit(partial(_enqueue_recount, site_id, course_id=course_id))


def _enqueue_recount(
    site_id: int,
    *,
    cohort_registration_id: UUID | None = None,
    course_id: UUID | None = None,
) -> None:
    """Queue the educator recount unless one is already queued and not yet started, so the
    many batches of one sweep queue one recount per registration or course. A marker older
    than RECOUNT_MARKER_MAX_AGE is taken for a recount that was lost, and queues afresh."""
    now = timezone.now()
    # One transaction: an enqueue that raises leaves no marker to block the next one.
    with transaction.atomic():
        marker, created = PendingEducatorRecount._base_manager.get_or_create(
            site_id=site_id,
            cohort_registration_id=cohort_registration_id,
            course_id=course_id,
        )
        if not created:
            if now - marker.created_at < RECOUNT_MARKER_MAX_AGE:
                return
            marker.created_at = now
            marker.save(update_fields=["created_at"])
        if cohort_registration_id is not None:
            notify_educators_of_missed_deadlines.enqueue(
                site_id, cohort_registration_id=str(cohort_registration_id)
            )
        else:
            notify_educators_of_missed_deadlines.enqueue(
                site_id, course_id=str(course_id)
            )


def _live_unmet_deadlines(
    record: CourseProgress, state: _BatchState
) -> list[UnmetDeadline]:
    """The record's unmet deadlines, less those whose item's child row was deleted: a
    deleted child, like a retired one, has nothing left to remind about."""
    return [
        deadline
        for deadline in unmet_deadlines(
            state.deadlines[record.pk], state.completed.get(record.pk, set())
        )
        if deadline.collection_item_id is None
        or deadline.collection_item_id in state.item_titles
    ]


def _remind_record(
    record: CourseProgress, state: _BatchState, now: datetime
) -> _EducatorTarget | None:
    """Claim and raise this record's reminders. Returns what the educators who should hear
    of a newly missed deadline are counted under, or None when none should."""
    # A paused learner's clock is stopped: nothing about this record is approaching or missed.
    if state.deadlines[record.pk].pause is not None:
        return None
    claims = [
        claim
        for deadline in _live_unmet_deadlines(record, state)
        if (
            claim := reminder_for(
                deadline,
                state.policies[record.pk].reminder_days_before,
                now,
                state.deadlines[record.pk].zone,
            )
        )
        is not None
        and _key(record, claim) not in state.existing
    ]
    with transaction.atomic():
        inserted = [claim for claim in claims if _claim(record, claim)]
        _raise_learner_notifications(record, inserted, state, now)
        missed = [
            claim for claim in inserted if claim.kind == DeadlineReminderKind.MISSED
        ]
        for claim in missed:
            fire_webhook_event_on_commit(
                "deadline.missed", _missed_payload(record, claim), record.site
            )
    if missed and state.policies[record.pk].notify_educators:
        return _EducatorTarget(record.cohort_registration_id, record.course_id)
    return None


def _missed_payload(record: CourseProgress, claim: ReminderClaim) -> dict[str, object]:
    return {
        **course_webhook_payload(record),
        "target_kind": claim.target_kind,
        "collection_item_id": (
            str(claim.collection_item_id) if claim.collection_item_id else None
        ),
        "due_at": claim.due_at.isoformat(),
    }


def _claim(record: CourseProgress, claim: ReminderClaim) -> bool:
    """Insert the reminder row; False when another run inserted it first.

    A bulk insert cannot say which rows it won, so each row goes in alone, in a
    savepoint so a lost race leaves the rest of the record's transaction usable."""
    try:
        with transaction.atomic():
            DeadlineReminder._base_manager.create(
                # Set by hand: the sweep's tasks have no request to take the site from.
                site=record.site,
                course_progress=record,
                collection_item_id=claim.collection_item_id,
                kind=claim.kind,
                days_before=claim.days_before,
                due_at=claim.due_at,
            )
    except IntegrityError:
        return False
    return True


def _raise_learner_notifications(
    record: CourseProgress,
    inserted: list[ReminderClaim],
    state: _BatchState,
    now: datetime,
) -> None:
    """One notification per kind, per local date, for the items apart from the time limit.

    Grouping keeps a learner whose whole module fell due on one day from getting a
    notification per item."""
    zone = state.deadlines[record.pk].zone
    groups: dict[tuple[DeadlineReminderKind, date, bool], list[ReminderClaim]] = (
        defaultdict(list)
    )
    for claim in inserted:
        # The row is claimed either way, so switching the marker on later does not
        # announce deadlines that passed while it was off.
        if (
            claim.kind == DeadlineReminderKind.MISSED
            and not state.policies[record.pk].mark_overdue
        ):
            continue
        local_date = claim.due_at.astimezone(zone).date()
        groups[(claim.kind, local_date, claim.collection_item_id is None)].append(claim)
    for (kind, _local_date, time_limit), claims in groups.items():
        first = claims[0]
        summary = learner_summary(
            kind=kind,
            course_title=record.course.title,
            item_title=(
                state.item_titles[first.collection_item_id]
                if len(claims) == 1 and first.collection_item_id is not None
                else None
            ),
            count=len(claims),
            due_at=first.due_at,
            now=now,
            zone=zone,
            time_limit=time_limit,
        )
        raise_notification(
            user=record.learner.user,
            category=f"deadline.{kind}",
            target=record.course,
            site_id=record.site_id,
            data={"summary": summary},
        )


def _counted_records(
    records: list[CourseProgress], state: _BatchState, now: datetime
) -> list[CourseProgress]:
    """The records whose learner is unpaused, wants educators told and has a passed deadline
    still unmet."""
    return [
        record
        for record in records
        if state.deadlines[record.pk].pause is None
        and state.policies[record.pk].notify_educators
        and any(
            now > deadline.due_at for deadline in _live_unmet_deadlines(record, state)
        )
    ]


def _counted_in_chunks(
    records: QuerySet[CourseProgress], now: datetime
) -> list[CourseProgress]:
    """_counted_records over the scanned records, REMINDER_BATCH_SIZE at a time, so a large
    course or registration is never resolved in one piece."""
    counted: list[CourseProgress] = []
    ids = list(records.values_list("pk", flat=True))
    for chunk in batched(ids, REMINDER_BATCH_SIZE, strict=False):
        chunk_records = list(
            _with_reminder_relations(
                CourseProgress._base_manager.filter(pk__in=chunk).order_by("pk")
            )
        )
        counted += _counted_records(
            chunk_records, _batch_state(chunk_records, now), now
        )
    return counted


@task()
def notify_educators_of_missed_deadlines(
    site_id: int,
    cohort_registration_id: str | None = None,
    course_id: str | None = None,
) -> None:
    """Recount, from scratch, the learners who have missed a deadline and raise their
    educators' notification with that count: for a cohort registration, the rollup of the
    cohort's educators; for a course, the notification of each educator reaching its
    individually registered learners through an organisation or site grant.

    Recounted, not incremented: the rollup replaces the data of an unread row, and this
    task may run twice for the same registration."""
    now = timezone.now()
    site = Site.objects.get(pk=site_id)
    registration_pk = UUID(cohort_registration_id) if cohort_registration_id else None
    course_pk = UUID(course_id) if course_id else None
    # Cleared before counting, so a miss claimed while this runs queues a fresh recount.
    markers = PendingEducatorRecount._base_manager.filter(site=site)
    if registration_pk is not None:
        markers.filter(cohort_registration_id=registration_pk).delete()
        _notify_cohort_educators(site, registration_pk, now)
    elif course_pk is not None:
        markers.filter(course_id=course_pk).delete()
        _notify_course_educators(site, course_pk, now)


def _notify_cohort_educators(
    site: Site, cohort_registration_id: UUID, now: datetime
) -> None:
    # The registration may have been deleted since the task was enqueued.
    registration = (
        CohortCourseRegistration._base_manager.select_related(
            "cohort__organisation", "course"
        )
        .filter(pk=cohort_registration_id, site=site)
        .first()
    )
    if registration is None:
        return
    counted = _counted_in_chunks(
        scanned_course_progress(site, course_id=registration.course_id).filter(
            cohort_registration=registration
        ),
        now,
    )
    if not counted:
        return
    summary = educator_summary(
        len(counted), registration.course.title, registration.cohort.name
    )
    # A cohort grant reaches every member of the cohort alike, so any counted learner
    # gives the same educators.
    educators = educators_of(
        counted[0].learner,
        through_cohorts=Cohort._base_manager.filter(pk=registration.cohort_id).values(
            "pk"
        ),
        through_organisation_and_site=False,
    )
    for educator in educators:
        raise_notification(
            user=educator,
            category="deadline.learners_missed",
            target=registration,
            site_id=site.pk,
            data={"summary": summary},
        )


def _notify_course_educators(site: Site, course_id: UUID, now: datetime) -> None:
    # The course may have been deleted since the task was enqueued.
    course = Course._base_manager.filter(pk=course_id, site=site).first()
    if course is None:
        return
    counted = _counted_in_chunks(
        scanned_course_progress(site, course_id=course.pk).filter(
            learner_registration__isnull=False
        ),
        now,
    )
    by_organisation: dict[UUID, list[CourseProgress]] = defaultdict(list)
    for record in counted:
        by_organisation[record.learner.organisation_id].append(record)
    # Organisation and site grants depend only on the learner's organisation and site,
    # so one learner of an organisation gives all of that organisation's educators. A
    # site-grant educator appears under every organisation and so gets the total.
    totals: Counter[int] = Counter()
    # The course page sits in the course's organisation, so it is only a link for an
    # educator counted for one of that organisation's learners.
    course_organisation_ids = list(course.organisations.values_list("pk", flat=True))
    linked: set[int] = set()
    for organisation_id, organisation_records in by_organisation.items():
        educators = educators_of(
            organisation_records[0].learner,
            through_cohorts=Cohort._base_manager.none().values("pk"),
            through_organisation_and_site=True,
        )
        for educator_id in educators.values_list("pk", flat=True):
            totals[educator_id] += len(organisation_records)
            if organisation_id in course_organisation_ids:
                linked.add(educator_id)
    for educator in User._base_manager.filter(pk__in=totals):
        data = {"summary": educator_summary(totals[educator.pk], course.title)}
        if len(course_organisation_ids) == 1 and educator.pk not in linked:
            data[NO_LINK[0]] = NO_LINK[1]
        raise_notification(
            user=educator,
            category="deadline.learners_missed",
            target=course,
            site_id=site.pk,
            data=data,
        )

"""The reminder work the housekeeping sweep hands out in batches of records.

Everything here runs with no request, so each read goes through `_base_manager` with an
explicit site and every notification is given its `site_id`."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from typing import NamedTuple
from uuid import UUID

import sentry_sdk

from django.contrib.sites.models import Site
from django.db import IntegrityError, transaction
from django.tasks import task
from django.utils import timezone

from freedom_ls.comms.notify import raise_notification
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.deadlines.actions import course_webhook_payload
from freedom_ls.deadlines.loader import get_deadline_policy
from freedom_ls.deadlines.models import DeadlineReminder, DeadlineReminderKind
from freedom_ls.deadlines.policy import ResolvedDeadlinePolicy
from freedom_ls.deadlines.queries import scanned_course_progress
from freedom_ls.deadlines.reminders import (
    ReminderClaim,
    learner_summary,
    reminder_for,
    unmet_deadlines,
)
from freedom_ls.deadlines.resolver import CourseDeadlines, course_deadlines_for
from freedom_ls.learner_management.utils import fire_webhook_event_on_commit
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import (
    completed_collection_item_ids_by_course_progress,
)

# Records per remind_deadlines task, so one task stays well inside the worker's time limit.
REMINDER_BATCH_SIZE = 200

ReminderKey = tuple[UUID, UUID | None, str, int, datetime]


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


@task()
def remind_deadlines(site_id: int, course_progress_ids: list[str]) -> None:
    """Claim and raise the reminders the given records have earned at this moment."""
    now = timezone.now()
    site = Site.objects.get(pk=site_id)
    records = list(
        scanned_course_progress(
            site, [UUID(pk) for pk in course_progress_ids]
        ).select_related("site", "course", "learner__user", "learner__organisation")
    )
    state = _batch_state(records, now)
    for record in records:
        try:
            _remind_record(record, state, now)
        # Broad on purpose: whatever goes wrong with one learner's record must not
        # stop the reminders of the rest of the batch. Sentry carries it.
        except Exception as exc:
            sentry_sdk.capture_exception(exc)


def _remind_record(record: CourseProgress, state: _BatchState, now: datetime) -> None:
    # A paused learner's clock is stopped: nothing about this record is approaching or missed.
    if state.deadlines[record.pk].pause is not None:
        return
    claims = [
        claim
        for deadline in unmet_deadlines(
            state.deadlines[record.pk], state.completed.get(record.pk, set())
        )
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
        for claim in inserted:
            if claim.kind != DeadlineReminderKind.MISSED:
                continue
            fire_webhook_event_on_commit(
                "deadline.missed", _missed_payload(record, claim), record.site
            )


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

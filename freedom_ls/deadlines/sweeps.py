"""The sweep that raises deadline reminders, run by `fls_run_housekeeping`.

It only finds the records and enqueues the tasks that do the work; the cost of resolving
every deadline belongs to the tasks, in batches, not to housekeeping."""

from __future__ import annotations

from datetime import datetime
from itertools import batched
from typing import NamedTuple

import sentry_sdk

from django.contrib.sites.models import Site
from django.db import DatabaseError
from django.utils import timezone

from freedom_ls.deadlines.actions import announce_planned_resume
from freedom_ls.deadlines.models import CoursePause
from freedom_ls.deadlines.queries import scanned_course_progress
from freedom_ls.deadlines.tasks import REMINDER_BATCH_SIZE, remind_deadlines
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import earlier_run_expression


class DeadlineReminderSweep(NamedTuple):
    announced: int
    enqueued: int
    failed: int


def send_deadline_reminders(now: datetime | None = None) -> DeadlineReminderSweep:
    """Announce the planned resumes that are due, then enqueue the reminder tasks, for every site.

    Announcing comes first so a learner hears their course resumed before hearing a deadline
    passed.

    One site's database error is reported and counted, and the other sites still run."""
    now = now or timezone.now()
    announced = enqueued = failed = 0
    for site in Site.objects.order_by("pk"):
        try:
            # The earlier-run expression's OuterRefs name the course progress columns, so it
            # filters a CourseProgress subquery, not the pauses.
            pauses = (
                CoursePause.objects.due_for_announcement(now, site)
                .filter(course_progress__completed_time__isnull=True)
                .exclude(
                    course_progress__in=CourseProgress._base_manager.filter(
                        earlier_run_expression()
                    )
                )
                .select_related(
                    "course_progress__site",
                    "course_progress__course",
                    "course_progress__learner__user",
                )
            )
            for pause in pauses:
                if announce_planned_resume(pause, now=now):
                    announced += 1
            ids = [
                str(pk)
                for pk in scanned_course_progress(site).values_list("pk", flat=True)
            ]
            for chunk in batched(ids, REMINDER_BATCH_SIZE, strict=False):
                remind_deadlines.enqueue(site.pk, list(chunk))
                enqueued += 1
        except DatabaseError as exc:
            sentry_sdk.capture_exception(exc)
            failed += 1
    return DeadlineReminderSweep(announced, enqueued, failed)

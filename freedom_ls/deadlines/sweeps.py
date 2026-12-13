"""The sweep that raises deadline reminders, run by `fls_run_housekeeping`.

It only finds the records and enqueues the tasks that do the work; the cost of resolving
every deadline belongs to the tasks, in batches, not to housekeeping."""

from __future__ import annotations

from itertools import batched
from typing import NamedTuple

from django.contrib.sites.models import Site

from freedom_ls.deadlines.queries import scanned_course_progress
from freedom_ls.deadlines.tasks import REMINDER_BATCH_SIZE, remind_deadlines


class DeadlineReminderSweep(NamedTuple):
    announced: int
    enqueued: int
    failed: int


def send_deadline_reminders() -> DeadlineReminderSweep:
    """Enqueue the reminder tasks for every site."""
    announced = enqueued = failed = 0
    for site in Site.objects.order_by("pk"):
        ids = [
            str(pk) for pk in scanned_course_progress(site).values_list("pk", flat=True)
        ]
        for chunk in batched(ids, REMINDER_BATCH_SIZE, strict=False):
            remind_deadlines.enqueue(site.pk, list(chunk))
            enqueued += 1
    return DeadlineReminderSweep(announced, enqueued, failed)

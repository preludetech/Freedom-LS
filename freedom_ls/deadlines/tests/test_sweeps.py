from __future__ import annotations

from datetime import UTC, date, datetime
from unittest import mock

import pytest
import time_machine
from django_tasks_db.models import DBTaskResult

from django.db import DatabaseError

from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.deadlines import sweeps
from freedom_ls.deadlines.models import DeadlineReminder
from freedom_ls.deadlines.sweeps import DeadlineReminderSweep, send_deadline_reminders
from freedom_ls.deadlines.tests.helpers import webhook_events
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.site_context import drop_ambient_request, site_context

NOW = datetime(2026, 11, 10, 10, 0, tzinfo=UTC)


def _record_with_passed_deadline() -> CourseProgress:
    course = CourseFactory()
    course.items.create(child=TopicFactory(), order=0, due_date=date(2026, 11, 3))
    record: CourseProgress = CourseProgressFactory(course=course)
    return record


@pytest.mark.django_db
class TestSendDeadlineReminders:
    def test_the_default_backend_raises_the_reminder_inside_the_call(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record = _record_with_passed_deadline()

        with (
            time_machine.travel(NOW, tick=False),
            django_capture_on_commit_callbacks(execute=True),
        ):
            result = send_deadline_reminders()

        assert (
            result,
            list(Notification._base_manager.values_list("user_id", "category")),
        ) == (
            DeadlineReminderSweep(announced=0, enqueued=1, failed=0),
            [(record.learner.user_id, "deadline.missed")],
        )

    def test_a_database_backend_only_enqueues_the_task(
        self, mock_site_context, database_task_backend
    ):
        _record_with_passed_deadline()

        with time_machine.travel(NOW, tick=False):
            send_deadline_reminders()

        assert (
            DBTaskResult.objects.filter(task_path__endswith="remind_deadlines").count(),
            Notification._base_manager.count(),
        ) == (1, 0)


@pytest.mark.django_db
class TestSendDeadlineRemindersAcrossRecordsAndSites:
    def test_records_are_chunked_one_task_per_batch(
        self, mock_site_context, database_task_backend
    ):
        for _ in range(3):
            _record_with_passed_deadline()

        with (
            time_machine.travel(NOW, tick=False),
            mock.patch.object(sweeps, "REMINDER_BATCH_SIZE", 2),
        ):
            result = send_deadline_reminders()

        assert (
            result.enqueued,
            DBTaskResult.objects.filter(task_path__endswith="remind_deadlines").count(),
        ) == (2, 2)

    def test_one_sites_database_error_is_counted_and_the_other_site_still_runs(
        self, mock_site_context
    ):
        failing_site_id = mock_site_context.pk
        _record_with_passed_deadline()
        other_site = SiteFactory()
        with site_context(other_site):
            _record_with_passed_deadline()

        def fail_for_first_site(site_id: int, ids: list[str]) -> None:
            if site_id == failing_site_id:
                raise DatabaseError("task backend unavailable")

        with (
            time_machine.travel(NOW, tick=False),
            mock.patch.object(sweeps, "remind_deadlines") as task,
            mock.patch.object(sweeps, "sentry_sdk") as sentry,
        ):
            task.enqueue.side_effect = fail_for_first_site
            result = send_deadline_reminders()

        assert (
            result.failed,
            result.enqueued,
            [call.args[0] for call in task.enqueue.call_args_list],
            sentry.capture_exception.call_count,
        ) == (1, 1, [failing_site_id, other_site.pk], 1)

    def test_with_no_request_every_site_is_reminded_under_its_own_site(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        first_record = _record_with_passed_deadline()
        other_site = SiteFactory()
        with site_context(other_site):
            second_record = _record_with_passed_deadline()
        drop_ambient_request()

        with (
            time_machine.travel(NOW, tick=False),
            django_capture_on_commit_callbacks(execute=True),
        ):
            send_deadline_reminders()

        assert set(Notification._base_manager.values_list("user_id", "site_id")) == {
            (first_record.learner.user_id, first_record.site_id),
            (second_record.learner.user_id, second_record.site_id),
        }


@pytest.mark.django_db
class TestSweepRaisesOncePerMissedDeadline:
    def test_a_second_sweep_adds_no_notification_event_or_reminder(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        _record_with_passed_deadline()
        with time_machine.travel(NOW, tick=False):
            with django_capture_on_commit_callbacks(execute=True):
                send_deadline_reminders()
            after_first = (
                Notification._base_manager.count(),
                webhook_events().count(),
                DeadlineReminder._base_manager.count(),
            )

            with django_capture_on_commit_callbacks(execute=True):
                send_deadline_reminders()

        assert after_first == (1, 1, 1)
        assert (
            Notification._base_manager.count(),
            webhook_events().count(),
            DeadlineReminder._base_manager.count(),
        ) == after_first

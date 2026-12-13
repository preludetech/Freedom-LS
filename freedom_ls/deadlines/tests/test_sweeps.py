from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
import time_machine
from django_tasks_db.models import DBTaskResult

from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.deadlines.sweeps import DeadlineReminderSweep, send_deadline_reminders
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress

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

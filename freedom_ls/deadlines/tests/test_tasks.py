from __future__ import annotations

from datetime import UTC, date, datetime
from unittest import mock
from uuid import uuid4

import pytest
import time_machine

from django.db import connection
from django.test.utils import CaptureQueriesContext

from freedom_ls.base.webhook_event_types import WEBHOOK_EVENT_TYPE_SAMPLES
from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.deadlines import tasks
from freedom_ls.deadlines.factories import DeadlineReminderFactory
from freedom_ls.deadlines.models import DeadlineReminder, DeadlineReminderKind
from freedom_ls.deadlines.reminders import reminder_for, unmet_deadlines
from freedom_ls.deadlines.tasks import _remind_record, remind_deadlines
from freedom_ls.deadlines.tests.helpers import webhook_events
from freedom_ls.learner_progress.factories import (
    CourseProgressFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.tests.site_context import drop_ambient_request

NOW = datetime(2026, 11, 10, 10, 0, tzinfo=UTC)
PASSED = date(2026, 11, 3)


def _place(course: Course, topic: Topic, due: date | None) -> ContentCollectionItem:
    """Place the topic in the course with a fixed deadline."""
    item: ContentCollectionItem = course.items.create(
        child=topic, order=course.items.count(), due_date=due
    )
    return item


def _record_with_passed_deadlines(
    count: int = 1,
    due: date = PASSED,
    title: str = "Loops",
    course_title: str = "Python",
) -> tuple[CourseProgress, list[ContentCollectionItem]]:
    course = CourseFactory(title=course_title)
    items = [
        _place(course, TopicFactory(title=title if count == 1 else f"{title} {n}"), due)
        for n in range(count)
    ]
    record: CourseProgress = CourseProgressFactory(course=course)
    return record, items


def _run(record: CourseProgress, capture) -> None:
    with time_machine.travel(NOW, tick=False), capture(execute=True):
        remind_deadlines.call(record.site_id, [str(record.pk)])


def _summaries(record: CourseProgress) -> list[str]:
    return [
        notification.data["summary"]
        for notification in Notification._base_manager.filter(
            user=record.learner.user
        ).order_by("created_at")
    ]


@pytest.mark.django_db
class TestRemindDeadlinesMissed:
    def test_a_passed_deadline_inserts_one_reminder_row(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, [item] = _record_with_passed_deadlines()

        _run(record, django_capture_on_commit_callbacks)

        row = DeadlineReminder._base_manager.get()
        assert (
            row.course_progress_id,
            row.collection_item_id,
            row.kind,
            row.days_before,
        ) == (record.pk, item.pk, DeadlineReminderKind.MISSED, 0)

    def test_a_passed_deadline_notifies_the_learner_about_the_course(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, _ = _record_with_passed_deadlines()

        _run(record, django_capture_on_commit_callbacks)

        notification = Notification._base_manager.get()
        assert (
            notification.user_id,
            notification.category,
            notification.target,
            notification.data,
        ) == (
            record.learner.user_id,
            "deadline.missed",
            record.course,
            {"summary": "The deadline for Loops in Python passed on 3 Nov 2026."},
        )

    def test_the_row_and_notification_take_the_records_site_without_a_request(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, _ = _record_with_passed_deadlines()
        drop_ambient_request()

        _run(record, django_capture_on_commit_callbacks)

        assert (
            DeadlineReminder._base_manager.get().site_id,
            Notification._base_manager.get().site_id,
        ) == (record.site_id, record.site_id)

    def test_a_second_run_raises_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, _ = _record_with_passed_deadlines()
        _run(record, django_capture_on_commit_callbacks)

        _run(record, django_capture_on_commit_callbacks)

        assert (
            DeadlineReminder._base_manager.count(),
            Notification._base_manager.count(),
        ) == (1, 1)

    def test_a_reminder_already_claimed_raises_no_notification(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, [item] = _record_with_passed_deadlines()
        DeadlineReminderFactory(
            course_progress=record,
            collection_item=item,
            due_at=datetime(2026, 11, 3, 23, 59, 59, 999999, tzinfo=UTC),
        )

        _run(record, django_capture_on_commit_callbacks)

        assert Notification._base_manager.count() == 0

    def test_items_sharing_a_date_raise_one_notification_with_the_count(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, _ = _record_with_passed_deadlines(count=3)

        _run(record, django_capture_on_commit_callbacks)

        assert _summaries(record) == [
            "The deadline for 3 items in Python passed on 3 Nov 2026."
        ]

    def test_items_on_two_dates_raise_two_notifications(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory(title="Python")
        _place(course, TopicFactory(title="Loops"), date(2026, 11, 3))
        _place(course, TopicFactory(title="Sets"), date(2026, 11, 5))
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        assert sorted(_summaries(record)) == [
            "The deadline for Loops in Python passed on 3 Nov 2026.",
            "The deadline for Sets in Python passed on 5 Nov 2026.",
        ]

    def test_a_topic_placed_twice_has_a_deadline_for_each_placement(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory(title="Python")
        topic = TopicFactory(title="Loops")
        _place(course, topic, PASSED)
        _place(course, topic, PASSED)
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        assert DeadlineReminder._base_manager.count() == 2

    def test_a_completed_item_raises_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, [item] = _record_with_passed_deadlines()
        TopicProgressFactory(
            course_progress=record,
            topic=item.child,
            collection_item=item,
            complete_time=datetime(2026, 11, 1, tzinfo=UTC),
        )

        _run(record, django_capture_on_commit_callbacks)

        assert DeadlineReminder._base_manager.count() == 0

    def test_a_course_time_limit_that_has_passed_names_the_course(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory(title="Python", time_limit_days=7)
        with time_machine.travel(datetime(2026, 10, 20, tzinfo=UTC), tick=False):
            record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        assert _summaries(record) == [
            "Your time to finish Python ended on 27 Oct 2026."
        ]

    def test_the_selects_do_not_grow_with_the_number_of_records(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        def selects(record_count: int) -> int:
            records = [
                _record_with_passed_deadlines(
                    title=f"Topic {uuid4()}", course_title=f"Course {uuid4()}"
                )[0]
                for _ in range(record_count)
            ]
            ids = [str(record.pk) for record in records]
            with (
                time_machine.travel(NOW, tick=False),
                CaptureQueriesContext(connection) as queries,
                django_capture_on_commit_callbacks(execute=True),
            ):
                remind_deadlines.call(records[0].site_id, ids)
            # Dispatching a webhook event reads its endpoints once per event, which is
            # the webhook app's own cost and grows with the events fired.
            return sum(
                1
                for query in queries
                if query["sql"].lstrip().startswith("SELECT")
                and "webhooks_" not in query["sql"]
            )

        # The first run fills the content type and policy caches, which are not per record.
        selects(1)

        assert selects(20) == selects(1)


@pytest.mark.django_db
class TestRemindDeadlinesSurvivesFailures:
    def test_a_claim_lost_to_another_run_raises_no_notification(
        self, mock_site_context
    ):
        record, _ = _record_with_passed_deadlines()
        state = tasks._batch_state([record], NOW)
        [claim] = [
            claim
            for deadline in unmet_deadlines(state.deadlines[record.pk], set())
            if (claim := reminder_for(deadline, NOW)) is not None
        ]
        # Another run inserts the row after this batch read its state.
        DeadlineReminderFactory(
            course_progress=record,
            collection_item_id=claim.collection_item_id,
            kind=claim.kind,
            days_before=claim.days_before,
            due_at=claim.due_at,
        )

        _remind_record(record, state, NOW)

        assert (
            DeadlineReminder._base_manager.count(),
            Notification._base_manager.count(),
        ) == (1, 0)

    def test_a_record_that_raises_is_reported_and_the_next_record_is_reminded(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        failing, _ = _record_with_passed_deadlines(
            title="Broken topic", course_title="Broken"
        )
        healthy, _ = _record_with_passed_deadlines(
            title="Fine topic", course_title="Fine"
        )
        real_remind_record = tasks._remind_record

        # No record data makes the reminder raise, so the failure is injected at the
        # per-record step, the narrowest seam the batch loop calls.
        def fail_for_first(record, state, now):
            if record.pk == failing.pk:
                raise ValueError("bad record")
            real_remind_record(record, state, now)

        with (
            time_machine.travel(NOW, tick=False),
            django_capture_on_commit_callbacks(execute=True),
            mock.patch.object(tasks, "_remind_record", side_effect=fail_for_first),
            mock.patch.object(tasks, "sentry_sdk") as sentry,
        ):
            remind_deadlines.call(healthy.site_id, [str(failing.pk), str(healthy.pk)])

        assert (
            sentry.capture_exception.call_count,
            list(Notification._base_manager.values_list("user_id", flat=True)),
        ) == (1, [healthy.learner.user_id])


@pytest.mark.django_db
class TestRemindDeadlinesFiresMissedWebhook:
    def test_each_missed_item_fires_an_event_with_the_samples_keys(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, _ = _record_with_passed_deadlines(count=3)

        _run(record, django_capture_on_commit_callbacks)

        payloads = [
            event.payload
            for event in webhook_events().filter(event_type="deadline.missed")
        ]
        assert [set(payload) for payload in payloads] == [
            set(WEBHOOK_EVENT_TYPE_SAMPLES["deadline.missed"])
        ] * 3

    def test_an_item_event_names_the_item_and_its_due_instant(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, [item] = _record_with_passed_deadlines()

        _run(record, django_capture_on_commit_callbacks)

        payload = webhook_events().get(event_type="deadline.missed").payload
        assert (
            payload["target_kind"],
            payload["collection_item_id"],
            payload["course_progress_id"],
        ) == ("collection_item", str(item.pk), str(record.pk))

    def test_a_time_limit_event_has_no_collection_item(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory(time_limit_days=7)
        with time_machine.travel(datetime(2026, 10, 20, tzinfo=UTC), tick=False):
            record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        payload = webhook_events().get(event_type="deadline.missed").payload
        assert (payload["target_kind"], payload["collection_item_id"]) == (
            "time_limit",
            None,
        )

    def test_a_second_run_fires_nothing_more(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, _ = _record_with_passed_deadlines(count=2)
        _run(record, django_capture_on_commit_callbacks)

        _run(record, django_capture_on_commit_callbacks)

        assert webhook_events().count() == 2

    def test_the_event_takes_the_records_site_without_a_request(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, _ = _record_with_passed_deadlines()
        drop_ambient_request()

        _run(record, django_capture_on_commit_callbacks)

        assert webhook_events().get().site_id == record.site_id

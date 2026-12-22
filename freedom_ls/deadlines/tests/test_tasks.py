from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from unittest import mock
from uuid import uuid4

import pytest
import time_machine

from django.db import connection
from django.test.utils import CaptureQueriesContext

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.base.webhook_event_types import WEBHOOK_EVENT_TYPE_SAMPLES
from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.deadlines import tasks
from freedom_ls.deadlines.factories import (
    CourseDeadlineConfigFactory,
    CoursePauseFactory,
    DeadlineExtensionFactory,
    DeadlineReminderFactory,
    SiteDeadlineConfigFactory,
)
from freedom_ls.deadlines.models import (
    CourseDeadlineConfig,
    DeadlineExtension,
    DeadlineReminder,
    DeadlineReminderKind,
    ExtensionTarget,
)
from freedom_ls.deadlines.reminders import reminder_for, unmet_deadlines
from freedom_ls.deadlines.tasks import (
    _remind_record,
    notify_educators_of_missed_deadlines,
    remind_deadlines,
)
from freedom_ls.deadlines.tests.helpers import grant_object_role, webhook_events
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
)
from freedom_ls.learner_progress.factories import (
    CourseProgressFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.site_aware_models.factories import SiteTimeZoneConfigFactory
from freedom_ls.tests.site_context import drop_ambient_request

NOW = datetime(2026, 11, 10, 10, 0, tzinfo=UTC)
PASSED = date(2026, 11, 3)


def _place(
    course: Course, topic: Topic, due: date | None, due_time: time | None = None
) -> ContentCollectionItem:
    """Place the topic in the course with a fixed deadline."""
    item: ContentCollectionItem = course.items.create(
        child=topic, order=course.items.count(), due_date=due, due_time=due_time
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
            if (
                claim := reminder_for(
                    deadline,
                    state.policies[record.pk].reminder_days_before,
                    NOW,
                    state.deadlines[record.pk].zone,
                )
            )
            is not None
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


TODAY = date(2026, 11, 10)


@pytest.mark.django_db
class TestRemindDeadlinesDueToday:
    def test_a_deadline_today_and_one_passed_raise_one_notification_each(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory(title="Python")
        _place(course, TopicFactory(title="Loops"), PASSED)
        _place(course, TopicFactory(title="Sets"), TODAY)
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        notifications = Notification._base_manager.order_by("category")
        assert [
            (notification.category, notification.target, notification.data["summary"])
            for notification in notifications
        ] == [
            (
                "deadline.due_today",
                course,
                "The deadline for Sets in Python is today, 10 Nov 2026.",
            ),
            (
                "deadline.missed",
                course,
                "The deadline for Loops in Python passed on 3 Nov 2026.",
            ),
        ]

    def test_a_deadline_today_inserts_a_due_today_row(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory()
        item = _place(course, TopicFactory(), TODAY)
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        row = DeadlineReminder._base_manager.get()
        assert (row.collection_item_id, row.kind, row.days_before) == (
            item.pk,
            DeadlineReminderKind.DUE_TODAY,
            0,
        )

    def test_a_due_today_reminder_fires_no_missed_webhook_event(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory()
        _place(course, TopicFactory(), TODAY)
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        assert webhook_events().filter(event_type="deadline.missed").count() == 0

    def test_a_deadline_with_a_time_names_the_time(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory(title="Python")
        _place(course, TopicFactory(title="Loops"), TODAY, due_time=time(17, 0))
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        assert _summaries(record) == [
            "The deadline for Loops in Python is today, 10 Nov 2026, at 17:00 UTC."
        ]

    def test_a_time_limit_ending_today_raises_its_own_notification(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory(title="Python", time_limit_days=7)
        with time_machine.travel(datetime(2026, 11, 3, tzinfo=UTC), tick=False):
            record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        notification = Notification._base_manager.get()
        assert (
            notification.category,
            notification.target,
            notification.data["summary"],
        ) == (
            "deadline.due_today",
            course,
            "Your time to finish Python ends today, 10 Nov 2026.",
        )

    def test_today_is_the_date_in_the_sites_zone(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        SiteTimeZoneConfigFactory(time_zone="Pacific/Auckland")
        course = CourseFactory()
        _place(course, TopicFactory(), TODAY)
        record = CourseProgressFactory(course=course)

        # 20:00 UTC on 9 Nov is already 10 Nov in Auckland.
        with (
            time_machine.travel(datetime(2026, 11, 9, 20, 0, tzinfo=UTC), tick=False),
            django_capture_on_commit_callbacks(execute=True),
        ):
            remind_deadlines.call(record.site_id, [str(record.pk)])

        assert DeadlineReminder._base_manager.get().kind == (
            DeadlineReminderKind.DUE_TODAY
        )


@pytest.mark.django_db
class TestRemindDeadlinesWhateverTheConsequences:
    def test_an_item_whose_close_and_access_end_are_on_is_still_reminded(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        SiteDeadlineConfigFactory(close_items="on", end_course_access="on")
        record, _ = _record_with_passed_deadlines()

        _run(record, django_capture_on_commit_callbacks)

        assert _summaries(record) == [
            "The deadline for Loops in Python passed on 3 Nov 2026."
        ]

    def test_an_item_inside_its_grace_window_is_still_reminded(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        SiteDeadlineConfigFactory(close_items="on", grace_window=timedelta(days=30))
        record, _ = _record_with_passed_deadlines()

        _run(record, django_capture_on_commit_callbacks)

        assert DeadlineReminder._base_manager.count() == 1

    def test_an_extended_item_is_reminded_for_its_extended_date(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, [item] = _record_with_passed_deadlines()
        DeadlineExtensionFactory(
            course_progress=record,
            target_kind=ExtensionTarget.COLLECTION_ITEM,
            collection_item=item,
            days=2,
        )

        _run(record, django_capture_on_commit_callbacks)

        assert _summaries(record) == [
            "The deadline for Loops in Python passed on 5 Nov 2026."
        ]


def _approaching_in(days: int) -> date:
    return NOW.date() + timedelta(days=days)


@pytest.mark.django_db
class TestRemindDeadlinesApproaching:
    def test_a_deadline_seven_days_out_raises_an_approaching_notification(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory(title="Python")
        _place(course, TopicFactory(title="Loops"), _approaching_in(7))
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        notification = Notification._base_manager.get()
        assert (
            notification.category,
            notification.target,
            notification.data["summary"],
        ) == (
            "deadline.approaching",
            course,
            "The deadline for Loops in Python is 17 Nov 2026, in 7 days.",
        )

    def test_a_deadline_seven_days_out_inserts_a_row_for_the_seven_day_value(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory()
        _place(course, TopicFactory(), _approaching_in(7))
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        row = DeadlineReminder._base_manager.get()
        assert (row.kind, row.days_before) == (DeadlineReminderKind.APPROACHING, 7)

    def test_an_approaching_reminder_fires_no_missed_webhook_event(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory()
        _place(course, TopicFactory(), _approaching_in(7))
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        assert webhook_events().filter(event_type="deadline.missed").count() == 0

    def test_a_run_between_two_values_raises_nothing_more(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory()
        _place(course, TopicFactory(), _approaching_in(7))
        record = CourseProgressFactory(course=course)
        _run(record, django_capture_on_commit_callbacks)

        with (
            time_machine.travel(NOW + timedelta(days=3), tick=False),
            django_capture_on_commit_callbacks(execute=True),
        ):
            remind_deadlines.call(record.site_id, [str(record.pk)])

        assert DeadlineReminder._base_manager.count() == 1

    def test_a_deadline_ahead_today_and_passed_raise_one_notification_each(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory()
        _place(course, TopicFactory(), _approaching_in(7))
        _place(course, TopicFactory(), NOW.date())
        _place(course, TopicFactory(), PASSED)
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        assert sorted(
            Notification._base_manager.values_list("category", flat=True)
        ) == ["deadline.approaching", "deadline.due_today", "deadline.missed"]

    def test_a_course_layer_value_replaces_the_default(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory()
        CourseDeadlineConfigFactory(course=course, reminder_days_before=[3])
        _place(course, TopicFactory(), _approaching_in(7))
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        assert Notification._base_manager.count() == 0

    def test_an_extension_that_moves_the_date_reminds_again_for_the_new_date(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory()
        item = _place(course, TopicFactory(), _approaching_in(7))
        record = CourseProgressFactory(course=course)
        _run(record, django_capture_on_commit_callbacks)
        _extend(record, item, days=3)

        _run_later(record, 3, django_capture_on_commit_callbacks)

        assert (
            DeadlineReminder._base_manager.filter(
                kind=DeadlineReminderKind.APPROACHING
            ).count()
            == 2
        )

    def test_a_date_that_returns_to_an_earlier_value_stays_quiet(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory()
        item = _place(course, TopicFactory(), _approaching_in(7))
        record = CourseProgressFactory(course=course)
        _run(record, django_capture_on_commit_callbacks)
        extension = _extend(record, item, days=3)
        _run_later(record, 3, django_capture_on_commit_callbacks)
        extension.delete()

        _run_later(record, 3, django_capture_on_commit_callbacks)

        assert DeadlineReminder._base_manager.count() == 2


def _extend(
    record: CourseProgress, item: ContentCollectionItem, days: int
) -> DeadlineExtension:
    extension: DeadlineExtension = DeadlineExtensionFactory(
        course_progress=record,
        target_kind=ExtensionTarget.COLLECTION_ITEM,
        collection_item=item,
        days=days,
    )
    return extension


def _run_later(record: CourseProgress, days: int, capture) -> None:
    with (
        time_machine.travel(NOW + timedelta(days=days), tick=False),
        capture(execute=True),
    ):
        remind_deadlines.call(record.site_id, [str(record.pk)])


@pytest.mark.django_db
def test_a_pause_that_has_ended_reminds_again_for_the_shifted_date(
    mock_site_context, django_capture_on_commit_callbacks
) -> None:
    course = CourseFactory()
    _place(course, TopicFactory(), _approaching_in(7))
    record = CourseProgressFactory(course=course)
    _run(record, django_capture_on_commit_callbacks)
    CoursePauseFactory(
        course_progress=record,
        started_at=NOW - timedelta(hours=1),
        ended_at=NOW + timedelta(days=2) - timedelta(hours=1),
    )

    _run_later(record, 2, django_capture_on_commit_callbacks)

    assert (
        DeadlineReminder._base_manager.filter(
            kind=DeadlineReminderKind.APPROACHING
        ).count()
        == 2
    )


@pytest.mark.django_db
class TestRemindDeadlinesSkipsRecordsAndChildren:
    def test_a_paused_record_raises_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, _ = _record_with_passed_deadlines()
        CoursePauseFactory(course_progress=record)

        _run(record, django_capture_on_commit_callbacks)

        assert (
            DeadlineReminder._base_manager.count(),
            Notification._base_manager.count(),
            webhook_events().count(),
        ) == (0, 0, 0)

    def test_a_retired_child_raises_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = CourseFactory()
        topic = TopicFactory(retired_at=NOW - timedelta(days=1))
        _place(course, topic, PASSED)
        record = CourseProgressFactory(course=course)

        _run(record, django_capture_on_commit_callbacks)

        assert DeadlineReminder._base_manager.count() == 0

    def test_a_deleted_child_is_skipped_and_the_other_items_are_reminded(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record, [kept] = _record_with_passed_deadlines()
        gone = TopicFactory(title="Gone")
        _place(record.course, gone, PASSED - timedelta(days=1))
        Topic._base_manager.filter(pk=gone.pk).delete()

        _run(record, django_capture_on_commit_callbacks)

        assert (
            list(
                DeadlineReminder._base_manager.values_list(
                    "collection_item_id", flat=True
                )
            ),
            _summaries(record),
        ) == (
            [kept.pk],
            ["The deadline for Loops in Python passed on 3 Nov 2026."],
        )


@pytest.mark.django_db
class TestRemindDeadlinesWithMarkOverdueOff:
    def _record(self):
        course = CourseFactory()
        CourseDeadlineConfigFactory(course=course, mark_overdue="off")
        _place(course, TopicFactory(), PASSED)
        _place(course, TopicFactory(), NOW.date())
        _place(course, TopicFactory(), _approaching_in(7))
        return CourseProgressFactory(course=course)

    def test_no_missed_notification_is_raised_but_the_other_kinds_are(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record = self._record()

        _run(record, django_capture_on_commit_callbacks)

        assert sorted(
            Notification._base_manager.values_list("category", flat=True)
        ) == ["deadline.approaching", "deadline.due_today"]

    def test_the_missed_row_is_claimed_and_the_webhook_fires(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record = self._record()

        _run(record, django_capture_on_commit_callbacks)

        assert (
            DeadlineReminder._base_manager.filter(
                kind=DeadlineReminderKind.MISSED
            ).count(),
            webhook_events().filter(event_type="deadline.missed").count(),
        ) == (1, 1)

    def test_turning_it_on_afterwards_raises_nothing_for_the_claimed_row(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        record = self._record()
        _run(record, django_capture_on_commit_callbacks)
        CourseDeadlineConfig.objects.update(mark_overdue="on")

        _run(record, django_capture_on_commit_callbacks)

        assert "deadline.missed" not in Notification._base_manager.values_list(
            "category", flat=True
        )


def _cohort_record(
    registration: CohortCourseRegistration,
    learner: Learner | None = None,
) -> CourseProgress:
    """A record granted through the cohort registration, for a member of its cohort."""
    learner = learner or CohortMembershipFactory(cohort=registration.cohort).learner
    record: CourseProgress = CourseProgressFactory(
        learner=learner,
        course=registration.course,
        learner_registration=None,
        cohort_registration=registration,
    )
    return record


def _cohort_registration(
    notify: str = "on", title: str = "Python"
) -> CohortCourseRegistration:
    """A cohort registration on a course with a passed deadline; `notify` is the course's
    notify_educators setting."""
    course = CourseFactory(title=title)
    CourseDeadlineConfigFactory(course=course, notify_educators=notify)
    _place(course, TopicFactory(title="Loops"), PASSED)
    registration: CohortCourseRegistration = CohortCourseRegistrationFactory(
        course=course, cohort=CohortFactory(name="Cohort A")
    )
    return registration


def _educator(cohort: Cohort, role: str = "cohort_admin") -> User:
    user: User = UserFactory()
    grant_object_role(user, cohort, role)
    return user


def _educator_notifications(user: User) -> list[Notification]:
    return list(
        Notification._base_manager.filter(
            user=user, category="deadline.learners_missed"
        )
    )


def _run_for(records: list[CourseProgress], capture) -> None:
    with time_machine.travel(NOW, tick=False), capture(execute=True):
        remind_deadlines.call(records[0].site_id, [str(r.pk) for r in records])


@pytest.mark.django_db
@pytest.mark.parametrize("target", ["cohort_registration_id", "course_id"])
def test_a_recount_for_a_target_deleted_since_it_was_enqueued_raises_nothing(
    mock_site_context, target: str
) -> None:
    notify_educators_of_missed_deadlines.call(
        mock_site_context.pk, **{target: str(uuid4())}
    )

    assert Notification._base_manager.count() == 0


@pytest.mark.django_db
class TestNotifyEducatorsOfMissedDeadlines:
    def test_the_default_policy_enqueues_and_raises_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = _cohort_registration(notify="inherit")
        educator = _educator(registration.cohort)
        record = _cohort_record(registration)

        with mock.patch.object(
            tasks, "notify_educators_of_missed_deadlines"
        ) as educator_task:
            enqueue = educator_task.enqueue
            _run_for([record], django_capture_on_commit_callbacks)

        assert (enqueue.call_count, _educator_notifications(educator)) == (0, [])

    def test_an_educator_through_a_cohort_grant_gets_one_rollup_for_the_registration(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = _cohort_registration()
        educator = _educator(registration.cohort)
        record = _cohort_record(registration)

        _run_for([record], django_capture_on_commit_callbacks)

        [notification] = _educator_notifications(educator)
        assert (notification.target, notification.data, notification.read_at) == (
            registration,
            {"summary": "1 learner in Cohort A has missed a deadline in Python."},
            None,
        )

    def test_the_learner_is_not_notified_as_an_educator(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = _cohort_registration()
        _educator(registration.cohort)
        record = _cohort_record(registration)

        _run_for([record], django_capture_on_commit_callbacks)

        assert not Notification._base_manager.filter(
            user=record.learner.user, category="deadline.learners_missed"
        ).exists()

    def test_the_task_is_enqueued_once_for_a_registration_whatever_the_learner_count(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = _cohort_registration()
        records = [_cohort_record(registration) for _ in range(3)]

        with mock.patch.object(
            tasks, "notify_educators_of_missed_deadlines"
        ) as educator_task:
            enqueue = educator_task.enqueue
            _run_for(records, django_capture_on_commit_callbacks)

        enqueue.assert_called_once_with(
            records[0].site_id, cohort_registration_id=str(registration.pk)
        )

    def test_a_second_learner_updates_the_unread_row_to_a_count_of_two(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = _cohort_registration()
        educator = _educator(registration.cohort)
        first = _cohort_record(registration)
        second = _cohort_record(registration)
        _run_for([first], django_capture_on_commit_callbacks)

        _run_for([second], django_capture_on_commit_callbacks)

        [notification] = _educator_notifications(educator)
        assert notification.data == {
            "summary": "2 learners in Cohort A have missed a deadline in Python."
        }

    def test_a_learner_who_completed_drops_from_the_next_count(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = _cohort_registration()
        educator = _educator(registration.cohort)
        first = _cohort_record(registration)
        second = _cohort_record(registration)
        _run_for([first, second], django_capture_on_commit_callbacks)
        CourseProgress._base_manager.filter(pk=first.pk).update(completed_time=NOW)

        with (
            time_machine.travel(NOW, tick=False),
            django_capture_on_commit_callbacks(execute=True),
        ):
            tasks.notify_educators_of_missed_deadlines.call(
                first.site_id, cohort_registration_id=str(registration.pk)
            )

        [notification] = _educator_notifications(educator)
        assert notification.data == {
            "summary": "1 learner in Cohort A has missed a deadline in Python."
        }

    def test_a_paused_learner_is_not_counted(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = _cohort_registration()
        educator = _educator(registration.cohort)
        counted = _cohort_record(registration)
        paused = _cohort_record(registration)
        with time_machine.travel(NOW, tick=False):
            CoursePauseFactory(
                course_progress=paused, started_at=NOW - timedelta(hours=1)
            )

        _run_for([counted, paused], django_capture_on_commit_callbacks)

        [notification] = _educator_notifications(educator)
        assert notification.data["summary"].startswith("1 learner in")

    def test_an_educator_through_an_organisation_grant_gets_no_cohort_notification(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = _cohort_registration()
        organisation_educator = UserFactory()
        grant_object_role(
            organisation_educator,
            registration.cohort.organisation,
            "organisation_admin",
        )
        record = _cohort_record(registration)

        _run_for([record], django_capture_on_commit_callbacks)

        assert _educator_notifications(organisation_educator) == []

    def test_mark_overdue_off_still_notifies_the_educator(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = _cohort_registration()
        CourseDeadlineConfig.objects.filter(course=registration.course).update(
            mark_overdue="off"
        )
        educator = _educator(registration.cohort)
        record = _cohort_record(registration)

        _run_for([record], django_capture_on_commit_callbacks)

        assert len(_educator_notifications(educator)) == 1

    def test_a_count_of_zero_raises_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = _cohort_registration()
        educator = _educator(registration.cohort)

        with django_capture_on_commit_callbacks(execute=True):
            tasks.notify_educators_of_missed_deadlines.call(
                registration.site_id, cohort_registration_id=str(registration.pk)
            )

        assert _educator_notifications(educator) == []


def _course_with_passed_deadline(notify: str = "on", title: str = "Python") -> Course:
    course: Course = CourseFactory(title=title)
    CourseDeadlineConfigFactory(course=course, notify_educators=notify)
    _place(course, TopicFactory(title="Loops"), PASSED)
    return course


def _individual_record(course: Course, organisation: Organisation) -> CourseProgress:
    """A record granted through the learner's own registration, in `organisation`."""
    record: CourseProgress = CourseProgressFactory(
        course=course, learner=LearnerFactory(organisation=organisation)
    )
    return record


@pytest.mark.django_db
class TestNotifyEducatorsOfIndividuallyRegisteredLearners:
    def test_an_organisation_grant_educator_gets_a_course_notification(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = _course_with_passed_deadline()
        organisation = OrganisationFactory()
        educator = UserFactory()
        grant_object_role(educator, organisation, "organisation_admin")
        record = _individual_record(course, organisation)

        _run_for([record], django_capture_on_commit_callbacks)

        [notification] = _educator_notifications(educator)
        assert (notification.target, notification.data) == (
            course,
            {"summary": "1 learner has missed a deadline in Python."},
        )

    def test_a_site_grant_educator_gets_a_course_notification(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = _course_with_passed_deadline()
        educator = UserFactory()
        record = _individual_record(course, OrganisationFactory())
        grant_object_role(educator, record.site, "site_admin")

        _run_for([record], django_capture_on_commit_callbacks)

        assert len(_educator_notifications(educator)) == 1

    def test_each_organisations_educator_gets_their_own_count_and_the_site_educator_the_total(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = _course_with_passed_deadline()
        first, second = OrganisationFactory(), OrganisationFactory()
        first_educator, second_educator, site_educator = (
            UserFactory(),
            UserFactory(),
            UserFactory(),
        )
        grant_object_role(first_educator, first, "organisation_admin")
        grant_object_role(second_educator, second, "organisation_admin")
        records = [
            _individual_record(course, first),
            _individual_record(course, first),
            _individual_record(course, second),
        ]
        grant_object_role(site_educator, records[0].site, "site_admin")

        _run_for(records, django_capture_on_commit_callbacks)

        assert [
            _educator_notifications(user)[0].data["summary"]
            for user in (first_educator, second_educator, site_educator)
        ] == [
            "2 learners have missed a deadline in Python.",
            "1 learner has missed a deadline in Python.",
            "3 learners have missed a deadline in Python.",
        ]

    def test_an_educator_of_another_organisations_learner_gets_no_link(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = _course_with_passed_deadline()
        course.organisations.add(OrganisationFactory())
        learners_organisation = OrganisationFactory()
        educator = UserFactory()
        grant_object_role(educator, learners_organisation, "organisation_admin")
        record = _individual_record(course, learners_organisation)

        _run_for([record], django_capture_on_commit_callbacks)

        [notification] = _educator_notifications(educator)
        assert notification.url is None

    def test_an_educator_of_the_courses_organisations_learner_gets_the_course_page(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = _course_with_passed_deadline()
        organisation = OrganisationFactory()
        course.organisations.add(organisation)
        educator = UserFactory()
        grant_object_role(educator, organisation, "organisation_admin")
        record = _individual_record(course, organisation)

        _run_for([record], django_capture_on_commit_callbacks)

        [notification] = _educator_notifications(educator)
        assert notification.url is not None
        assert notification.url.endswith(f"/{organisation.slug}/courses/{course.pk}")

    def test_the_task_is_enqueued_once_for_a_course_whatever_the_learner_count(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = _course_with_passed_deadline()
        organisation = OrganisationFactory()
        records = [_individual_record(course, organisation) for _ in range(3)]

        with mock.patch.object(
            tasks, "notify_educators_of_missed_deadlines"
        ) as educator_task:
            enqueue = educator_task.enqueue
            _run_for(records, django_capture_on_commit_callbacks)

        enqueue.assert_called_once_with(records[0].site_id, course_id=str(course.pk))

    def test_a_second_batch_while_the_recount_is_queued_queues_no_other(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = _course_with_passed_deadline()
        organisation = OrganisationFactory()
        first, second = (_individual_record(course, organisation) for _ in range(2))

        with mock.patch.object(
            tasks, "notify_educators_of_missed_deadlines"
        ) as educator_task:
            _run_for([first], django_capture_on_commit_callbacks)
            _run_for([second], django_capture_on_commit_callbacks)

        educator_task.enqueue.assert_called_once_with(
            first.site_id, course_id=str(course.pk)
        )

    def test_a_batch_after_the_recount_started_queues_another(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = _course_with_passed_deadline()
        organisation = OrganisationFactory()
        first, second = (_individual_record(course, organisation) for _ in range(2))
        _run_for([first], django_capture_on_commit_callbacks)

        with mock.patch.object(
            tasks, "notify_educators_of_missed_deadlines"
        ) as educator_task:
            _run_for([second], django_capture_on_commit_callbacks)

        educator_task.enqueue.assert_called_once_with(
            first.site_id, course_id=str(course.pk)
        )

    def test_the_recount_counts_every_learner_across_several_chunks(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = _course_with_passed_deadline()
        organisation = OrganisationFactory()
        educator = UserFactory()
        grant_object_role(educator, organisation, "organisation_admin")
        records = [_individual_record(course, organisation) for _ in range(3)]

        with (
            mock.patch.object(tasks, "REMINDER_BATCH_SIZE", 2),
            mock.patch.object(
                tasks, "_batch_state", wraps=tasks._batch_state
            ) as batch_state,
            django_capture_on_commit_callbacks(execute=True),
            time_machine.travel(NOW, tick=False),
        ):
            tasks.notify_educators_of_missed_deadlines.call(
                records[0].site_id, course_id=str(course.pk)
            )

        assert [len(call.args[0]) for call in batch_state.call_args_list] == [2, 1]
        [notification] = _educator_notifications(educator)
        assert notification.data["summary"] == (
            "3 learners have missed a deadline in Python."
        )

    def test_a_cohort_learner_raises_no_course_notification(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = _cohort_registration()
        educator = UserFactory()
        grant_object_role(
            educator, registration.cohort.organisation, "organisation_admin"
        )
        record = _cohort_record(registration)

        _run_for([record], django_capture_on_commit_callbacks)

        assert [
            notification.target for notification in _educator_notifications(educator)
        ] == []

    def test_the_default_policy_raises_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        course = _course_with_passed_deadline(notify="inherit")
        organisation = OrganisationFactory()
        educator = UserFactory()
        grant_object_role(educator, organisation, "organisation_admin")
        record = _individual_record(course, organisation)

        _run_for([record], django_capture_on_commit_callbacks)

        assert _educator_notifications(educator) == []

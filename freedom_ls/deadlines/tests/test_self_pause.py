from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock, patch

import pytest
import time_machine
from pytest_django.fixtures import (
    DjangoAssertNumQueries,
    DjangoCaptureOnCommitCallbacks,
)

from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.deadlines.actions import (
    ALREADY_PAUSED_MESSAGE,
    COMPLETE_MESSAGE,
    RESTARTED_MESSAGE,
    DeadlineActionCode,
    DeadlineActionError,
    pause_course,
)
from freedom_ls.deadlines.factories import (
    CourseDeadlineConfigFactory,
    CoursePauseFactory,
    SiteDeadlineConfigFactory,
)
from freedom_ls.deadlines.models import AfterAccessEnded, CoursePause
from freedom_ls.deadlines.policy import ResolvedDeadlinePolicy
from freedom_ls.deadlines.self_pause import (
    ACCESS_ENDED_MESSAGE,
    NOT_ENABLED_MESSAGE,
    OPEN_TIMED_SITTING_MESSAGE,
    SELF_RESUME_REASON,
    self_pause_course,
    self_pause_decision,
    self_resume_course,
    used_up_message,
)
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.tests.helpers import (
    course_progress_record,
    earlier_run_record,
)
from freedom_ls.site_aware_models.factories import SiteTimeZoneConfigFactory
from freedom_ls.tests.site_context import drop_ambient_request

NOW = datetime(2026, 9, 1, 10, 0, tzinfo=UTC)
REGISTERED_AT = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)


def _policy(
    *,
    learners_may_pause: bool = True,
    max_pauses: int = 3,
    max_pause_days: int = 0,
    end_course_access: bool = False,
) -> ResolvedDeadlinePolicy:
    return ResolvedDeadlinePolicy(
        mark_overdue=False,
        close_items=False,
        end_course_access=end_course_access,
        notify_educators=False,
        grace_window=timedelta(0),
        after_access_ended=AfterAccessEnded.NOTHING,
        sources={},
        learners_may_pause=learners_may_pause,
        max_pauses=max_pauses,
        max_pause_days=max_pause_days,
    )


def _allow_pausing(max_pauses: int = 3) -> None:
    SiteDeadlineConfigFactory(learners_may_pause="on", max_pauses=max_pauses)


@pytest.fixture(autouse=True)
def webhook_dispatch() -> Iterator[list]:
    with patch("freedom_ls.webhooks.events.fire_webhook_event") as dispatch:
        yield dispatch


@pytest.mark.django_db
class TestDecisionNotEnabled:
    def test_learners_may_pause_off_is_not_enabled(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()

        decision = self_pause_decision(
            record, now=NOW, policy=_policy(learners_may_pause=False)
        )

        assert (decision.enabled, decision.may_pause, decision.refusal) == (
            False,
            False,
            str(NOT_ENABLED_MESSAGE),
        )

    def test_a_max_pauses_of_zero_is_not_enabled(self, mock_site_context: Site) -> None:
        record = CourseProgressFactory()

        decision = self_pause_decision(record, now=NOW, policy=_policy(max_pauses=0))

        assert (decision.enabled, decision.may_pause) == (False, False)

    def test_the_settings_defaults_are_not_enabled(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()

        decision = self_pause_decision(record, now=NOW)

        assert (decision.enabled, decision.may_pause) == (False, False)

    def test_a_not_enabled_decision_reads_no_pause_rows(
        self,
        mock_site_context: Site,
        django_assert_max_num_queries: DjangoAssertNumQueries,
    ) -> None:
        record = CourseProgressFactory()
        policy = _policy(learners_may_pause=False)

        with django_assert_max_num_queries(0):
            self_pause_decision(record, now=NOW, policy=policy)


@pytest.mark.django_db
class TestDecisionRefusals:
    def test_a_learner_under_the_limit_may_pause(self, mock_site_context: Site) -> None:
        record = CourseProgressFactory()

        decision = self_pause_decision(record, now=NOW, policy=_policy())

        assert (decision.enabled, decision.may_pause, decision.refusal) == (
            True,
            True,
            "",
        )

    def test_an_earlier_run_is_refused(self, mock_site_context: Site) -> None:
        record = earlier_run_record(cohort=False)

        decision = self_pause_decision(record, now=NOW, policy=_policy())

        assert decision.refusal == str(RESTARTED_MESSAGE)

    def test_a_complete_course_is_refused(self, mock_site_context: Site) -> None:
        record = CourseProgressFactory(completed_time=NOW - timedelta(days=1))

        decision = self_pause_decision(record, now=NOW, policy=_policy())

        assert decision.refusal == str(COMPLETE_MESSAGE)

    def test_a_paused_course_is_refused(self, mock_site_context: Site) -> None:
        record = CourseProgressFactory()
        CoursePauseFactory(course_progress=record, started_at=NOW - timedelta(days=1))

        decision = self_pause_decision(record, now=NOW, policy=_policy())

        assert decision.refusal == str(ALREADY_PAUSED_MESSAGE)

    def test_ended_access_is_refused(self, mock_site_context: Site) -> None:
        record = _ended_record()

        decision = self_pause_decision(
            record, now=NOW, policy=_policy(end_course_access=True)
        )

        assert decision.refusal == str(ACCESS_ENDED_MESSAGE)

    def test_used_up_pauses_are_refused_with_the_count(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        _ended_pause(record)
        _ended_pause(record)

        decision = self_pause_decision(record, now=NOW, policy=_policy(max_pauses=2))

        assert (decision.refusal_code, decision.refusal) == (
            DeadlineActionCode.PAUSES_USED_UP,
            used_up_message(2),
        )

    def test_the_only_pause_used_is_refused_as_used_up(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        _ended_pause(record)

        decision = self_pause_decision(record, now=NOW, policy=_policy(max_pauses=1))

        assert (decision.refusal_code, decision.refusal) == (
            DeadlineActionCode.PAUSES_USED_UP,
            used_up_message(1),
        )

    def test_a_restarted_and_paused_course_shows_the_restart_copy(
        self, mock_site_context: Site
    ) -> None:
        record = earlier_run_record(cohort=False)
        CoursePauseFactory(course_progress=record, started_at=NOW - timedelta(days=1))

        decision = self_pause_decision(record, now=NOW, policy=_policy())

        assert decision.refusal == str(RESTARTED_MESSAGE)

    def test_a_paused_course_at_the_limit_shows_the_paused_copy(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        CoursePauseFactory(course_progress=record, started_at=NOW - timedelta(days=1))

        decision = self_pause_decision(record, now=NOW, policy=_policy(max_pauses=1))

        assert decision.refusal == str(ALREADY_PAUSED_MESSAGE)
        assert decision.refused_by_count is False

    def test_ended_access_at_the_limit_shows_the_access_copy(
        self, mock_site_context: Site
    ) -> None:
        record = _ended_record()
        _ended_pause(record)

        decision = self_pause_decision(
            record, now=NOW, policy=_policy(end_course_access=True, max_pauses=1)
        )

        assert decision.refusal == str(ACCESS_ENDED_MESSAGE)

    def test_only_the_count_refusal_is_refused_by_count(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        _ended_pause(record)

        used_up = self_pause_decision(record, now=NOW, policy=_policy(max_pauses=1))
        free = self_pause_decision(record, now=NOW, policy=_policy(max_pauses=2))

        assert (used_up.refused_by_count, free.refused_by_count) == (True, False)

    @pytest.mark.parametrize(
        ("time_limit_minutes", "completed", "refused"),
        [(60, False, True), (None, False, False), (60, True, False)],
        ids=["open-timed", "open-untimed", "completed-timed"],
    )
    def test_only_an_open_timed_sitting_is_refused(
        self,
        mock_site_context: Site,
        time_limit_minutes: int | None,
        completed: bool,
        refused: bool,
    ) -> None:
        record = CourseProgressFactory()
        CourseFormAttemptFactory(
            course_progress=record,
            form__time_limit_minutes=time_limit_minutes,
            form_progress__start_time=NOW - timedelta(minutes=10),
            form_progress__completed_time=(
                NOW - timedelta(minutes=5) if completed else None
            ),
        )

        decision = self_pause_decision(record, now=NOW, policy=_policy())

        assert (decision.may_pause, decision.refusal) == (
            not refused,
            str(OPEN_TIMED_SITTING_MESSAGE) if refused else "",
        )

    def test_the_used_up_message_gives_the_count_above_one_pause(self) -> None:
        assert "4" in used_up_message(4)

    def test_the_used_up_message_gives_no_count_for_one_pause(self) -> None:
        assert not any(char.isdigit() for char in used_up_message(1))


@pytest.mark.django_db
class TestPausesUsed:
    def test_counts_staff_and_self_pauses_open_and_ended(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        _ended_pause(record)
        _ended_pause(record, started_by=record.learner.user)
        CoursePauseFactory(course_progress=record, started_at=NOW - timedelta(days=1))

        decision = self_pause_decision(record, now=NOW, policy=_policy())

        assert (decision.pauses_used, decision.pauses_left) == (3, 0)

    def test_pauses_left_stops_at_zero_when_staff_pauses_pass_the_limit(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        for _ in range(4):
            _ended_pause(record)

        decision = self_pause_decision(record, now=NOW, policy=_policy())

        assert (decision.pauses_used, decision.pauses_left) == (4, 0)

    def test_counts_a_pause_ended_by_its_planned_date_with_no_write(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        CoursePauseFactory(
            course_progress=record,
            started_at=NOW - timedelta(days=10),
            planned_resume_on=date(2026, 8, 25),
        )

        decision = self_pause_decision(record, now=NOW, policy=_policy())

        assert decision.pauses_used == 1
        assert decision.may_pause is True

    def test_does_not_count_a_pause_on_an_earlier_run(
        self, mock_site_context: Site
    ) -> None:
        earlier = earlier_run_record(cohort=False)
        _ended_pause(earlier)
        current = CourseProgress._base_manager.exclude(pk=earlier.pk).get(
            learner=earlier.learner, course=earlier.course
        )

        decision = self_pause_decision(current, now=NOW, policy=_policy())

        assert decision.pauses_used == 0

    def test_counts_with_no_site_in_context(self, mock_site_context: Site) -> None:
        record = CourseProgressFactory()
        _ended_pause(record)
        drop_ambient_request()

        decision = self_pause_decision(record, now=NOW, policy=_policy())

        assert decision.pauses_used == 1


@pytest.mark.django_db
class TestLatestResumeOn:
    def test_is_none_without_a_maximum_length(self, mock_site_context: Site) -> None:
        record = CourseProgressFactory()

        decision = self_pause_decision(record, now=NOW, policy=_policy())

        assert decision.latest_resume_on is None

    def test_is_none_when_the_maximum_length_is_zero(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()

        decision = self_pause_decision(
            record, now=NOW, policy=_policy(max_pause_days=0)
        )

        assert decision.latest_resume_on is None

    def test_is_local_today_plus_the_maximum_length(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()

        decision = self_pause_decision(
            record, now=NOW, policy=_policy(max_pause_days=30)
        )

        assert decision.latest_resume_on == date(2026, 10, 1)

    @time_machine.travel(datetime(2026, 9, 1, 23, 30, tzinfo=UTC), tick=False)
    def test_follows_the_site_zone_across_midnight_utc(
        self, mock_site_context: Site
    ) -> None:
        SiteTimeZoneConfigFactory(
            site=mock_site_context, time_zone="Africa/Johannesburg"
        )
        record = CourseProgressFactory()

        decision = self_pause_decision(record, policy=_policy(max_pause_days=30))

        assert decision.latest_resume_on == date(2026, 10, 2)


@pytest.mark.django_db
class TestAccessEnded:
    def test_a_learner_whose_access_ended_cannot_pause_but_staff_can(
        self, mock_site_context: Site
    ) -> None:
        record = _ended_record()
        _allow_pausing()

        with pytest.raises(DeadlineActionError) as caught:
            self_pause_course(record, reason="Holiday", now=NOW)
        assert caught.value.code == DeadlineActionCode.ACCESS_ENDED
        pause = pause_course(record, actor=UserFactory(), reason="Staff", now=NOW)

        assert pause.pk is not None


@pytest.mark.django_db
class TestSelfPauseCourse:
    def test_started_by_and_the_audit_actor_are_the_learner(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        _allow_pausing()

        pause = self_pause_course(record, reason="Holiday", now=NOW)

        entry = AuditLogEntry.objects.get(action="course.paused")
        assert (pause.started_by, entry.actor) == (
            record.learner.user,
            record.learner.user,
        )

    def test_fires_one_webhook_with_the_learner_as_actor(
        self,
        mock_site_context: Site,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
        webhook_dispatch: MagicMock,
    ) -> None:
        record = CourseProgressFactory()
        _allow_pausing()

        with django_capture_on_commit_callbacks(execute=True):
            self_pause_course(record, reason="Holiday", now=NOW)

        (call,) = [
            c for c in webhook_dispatch.call_args_list if c.args[0] == "course.paused"
        ]
        assert call.args[1]["actor_id"] == str(record.learner.user.pk)

    def test_raises_no_notification(self, mock_site_context: Site) -> None:
        record = CourseProgressFactory()
        _allow_pausing()

        self_pause_course(record, reason="Holiday", now=NOW)

        assert Notification.objects.count() == 0

    def test_a_refused_call_writes_nothing(
        self,
        mock_site_context: Site,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
        webhook_dispatch: MagicMock,
    ) -> None:
        record = CourseProgressFactory()

        with (
            django_capture_on_commit_callbacks(execute=True),
            pytest.raises(DeadlineActionError) as caught,
        ):
            self_pause_course(record, reason="Holiday", now=NOW)

        assert caught.value.code == DeadlineActionCode.NOT_ENABLED
        assert (
            CoursePause._base_manager.count(),
            AuditLogEntry.objects.count(),
            webhook_dispatch.call_count,
        ) == (0, 0, 0)

    def test_a_blank_reason_is_refused_by_the_pause_service(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        _allow_pausing()

        with pytest.raises(DeadlineActionError) as caught:
            self_pause_course(record, reason="  ", now=NOW)

        assert caught.value.code == DeadlineActionCode.REASON_MISSING
        assert CoursePause._base_manager.count() == 0

    def test_a_second_pause_over_the_limit_is_refused(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        _allow_pausing(max_pauses=1)
        _ended_pause(record)

        with pytest.raises(DeadlineActionError) as caught:
            self_pause_course(record, reason="Again", now=NOW)

        assert caught.value.code == DeadlineActionCode.PAUSES_USED_UP
        assert CoursePause._base_manager.count() == 1


@pytest.mark.django_db
class TestSelfPauseResumeDate:
    def test_a_blank_date_takes_the_latest_date_under_a_maximum(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        SiteDeadlineConfigFactory(
            learners_may_pause="on", max_pauses=3, max_pause_days=30
        )

        pause = self_pause_course(record, reason="Holiday", now=NOW)

        assert pause.planned_resume_on == date(2026, 10, 1)

    def test_a_blank_date_stays_null_without_a_maximum(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        _allow_pausing()

        pause = self_pause_course(record, reason="Holiday", now=NOW)

        assert pause.planned_resume_on is None

    def test_a_date_past_the_latest_is_refused_naming_the_latest_date(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        SiteDeadlineConfigFactory(
            learners_may_pause="on", max_pauses=3, max_pause_days=30
        )

        with pytest.raises(DeadlineActionError) as caught:
            self_pause_course(
                record,
                reason="Holiday",
                planned_resume_on=date(2026, 10, 2),
                now=NOW,
            )

        assert caught.value.code == DeadlineActionCode.RESUME_DATE_TOO_LATE
        assert "1 Oct 2026" in str(caught.value)
        assert CoursePause._base_manager.count() == 0

    def test_the_latest_date_itself_is_accepted(self, mock_site_context: Site) -> None:
        record = CourseProgressFactory()
        SiteDeadlineConfigFactory(
            learners_may_pause="on", max_pauses=3, max_pause_days=30
        )

        pause = self_pause_course(
            record, reason="Holiday", planned_resume_on=date(2026, 10, 1), now=NOW
        )

        assert pause.planned_resume_on == date(2026, 10, 1)

    def test_an_earlier_date_is_kept_under_a_maximum(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        SiteDeadlineConfigFactory(
            learners_may_pause="on", max_pauses=3, max_pause_days=30
        )

        pause = self_pause_course(
            record, reason="Holiday", planned_resume_on=date(2026, 9, 10), now=NOW
        )

        assert pause.planned_resume_on == date(2026, 9, 10)


def _ended_pause(record: CourseProgress, **fields: object) -> CoursePause:
    return cast(
        CoursePause,
        CoursePauseFactory(
            course_progress=record,
            started_at=NOW - timedelta(days=20),
            ended_at=NOW - timedelta(days=15),
            **fields,
        ),
    )


def _ended_record() -> CourseProgress:
    """A learner registered in March on a 30-day course whose policy ends access."""
    course = CourseFactory(time_limit_days=30)
    course.items.create(child=TopicFactory(), order=0)
    CourseDeadlineConfigFactory(course=course, end_course_access="on")
    return course_progress_record(course, UserFactory(), created_at=REGISTERED_AT)


@pytest.mark.django_db
class TestSelfResumeCourse:
    def test_ends_the_learners_own_pause_with_the_resume_reason(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        _allow_pausing()
        self_pause_course(record, reason="Holiday", now=NOW)

        pause = self_resume_course(record, now=NOW + timedelta(days=2))

        assert pause is not None
        assert (pause.ended_at, pause.ended_by, pause.ended_reason) == (
            NOW + timedelta(days=2),
            record.learner.user,
            SELF_RESUME_REASON,
        )

    def test_ends_a_pause_before_its_planned_resume_date(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()
        _allow_pausing()
        self_pause_course(
            record,
            reason="Holiday",
            planned_resume_on=date(2026, 10, 1),
            now=NOW,
        )

        pause = self_resume_course(record, now=NOW + timedelta(days=1))

        assert pause is not None
        assert pause.ended_at == NOW + timedelta(days=1)

    def test_raises_no_notification(self, mock_site_context: Site) -> None:
        record = CourseProgressFactory()
        _allow_pausing()
        self_pause_course(record, reason="Holiday", now=NOW)

        self_resume_course(record, now=NOW + timedelta(days=1))

        assert Notification.objects.count() == 0

    def test_refuses_a_pause_staff_started(self, mock_site_context: Site) -> None:
        record = CourseProgressFactory()
        CoursePauseFactory(
            course_progress=record,
            started_at=NOW,
            started_by=UserFactory(),
        )

        with pytest.raises(DeadlineActionError) as caught:
            self_resume_course(record, now=NOW + timedelta(days=1))

        assert caught.value.code == DeadlineActionCode.PAUSED_BY_EDUCATOR
        assert CoursePause._base_manager.get().ended_at is None

    def test_refuses_a_pause_with_no_starter(self, mock_site_context: Site) -> None:
        record = CourseProgressFactory()
        CoursePauseFactory(course_progress=record, started_at=NOW, started_by=None)

        with pytest.raises(DeadlineActionError) as caught:
            self_resume_course(record, now=NOW + timedelta(days=1))

        assert caught.value.code == DeadlineActionCode.PAUSED_BY_EDUCATOR
        assert CoursePause._base_manager.get().ended_at is None

    def test_returns_none_and_writes_nothing_with_no_open_pause(
        self, mock_site_context: Site
    ) -> None:
        record = CourseProgressFactory()

        pause = self_resume_course(record, now=NOW)

        assert pause is None
        assert AuditLogEntry.objects.count() == 0

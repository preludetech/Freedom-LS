from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from freedom_ls.deadlines.models import DeadlineReminderKind, ExtensionTarget
from freedom_ls.deadlines.reminders import (
    ReminderClaim,
    UnmetDeadline,
    educator_summary,
    learner_summary,
    reminder_for,
    unmet_deadlines,
)
from freedom_ls.deadlines.resolver import (
    NO_DEADLINE,
    CourseDeadlines,
    DeadlineSource,
    ResolvedDeadline,
)

ZONE = ZoneInfo("Africa/Johannesburg")
NOW = datetime(2026, 11, 4, 10, 0, tzinfo=UTC)
PASSED = datetime(2026, 11, 3, 23, 59, 59, tzinfo=ZONE)
END_OF_DAY = datetime(2026, 11, 3, tzinfo=ZONE).replace(
    hour=23, minute=59, second=59, microsecond=999999
)
END_OF_TODAY = END_OF_DAY + timedelta(days=1)


def _resolved(due_at: datetime | None) -> ResolvedDeadline:
    if due_at is None:
        return NO_DEADLINE
    return ResolvedDeadline(due_at=due_at, source=DeadlineSource.CONTENT)


def _deadlines(items: dict, time_limit: datetime | None = None) -> CourseDeadlines:
    return CourseDeadlines(
        items={key: _resolved(value) for key, value in items.items()},
        time_limit=_resolved(time_limit),
        zone=ZONE,
    )


class TestUnmetDeadlines:
    def test_a_completed_item_is_left_out(self):
        done, open_item = uuid4(), uuid4()
        deadlines = _deadlines({done: PASSED, open_item: PASSED})

        result = unmet_deadlines(deadlines, {done})

        assert result == [UnmetDeadline(open_item, PASSED)]

    def test_an_item_with_no_due_date_is_left_out(self):
        deadlines = _deadlines({uuid4(): None})

        assert unmet_deadlines(deadlines, set()) == []

    def test_the_time_limit_follows_the_items_with_no_item_id(self):
        item = uuid4()
        limit = PASSED + timedelta(days=1)
        deadlines = _deadlines({item: PASSED}, time_limit=limit)

        result = unmet_deadlines(deadlines, set())

        assert result == [UnmetDeadline(item, PASSED), UnmetDeadline(None, limit)]

    def test_no_time_limit_adds_nothing(self):
        assert unmet_deadlines(_deadlines({}), set()) == []


class TestReminderFor:
    def test_a_passed_deadline_is_missed(self):
        item = uuid4()

        claim = reminder_for(UnmetDeadline(item, PASSED), (), NOW, ZONE)

        assert claim == ReminderClaim(item, DeadlineReminderKind.MISSED, 0, PASSED)

    def test_a_deadline_still_ahead_on_a_later_day_gets_nothing(self):
        tomorrow = NOW + timedelta(days=1)

        assert reminder_for(UnmetDeadline(uuid4(), tomorrow), (), NOW, ZONE) is None

    @pytest.mark.parametrize(
        ("due_at", "kind"),
        [
            (datetime(2026, 11, 4, 12, 0, tzinfo=ZONE), DeadlineReminderKind.DUE_TODAY),
            (END_OF_TODAY, DeadlineReminderKind.DUE_TODAY),
            (datetime(2026, 11, 4, 11, 59, tzinfo=ZONE), DeadlineReminderKind.MISSED),
        ],
    )
    def test_a_deadline_on_todays_date_is_due_today_until_its_instant_passes(
        self, due_at, kind
    ):
        item = uuid4()
        noon = datetime(2026, 11, 4, 12, 0, tzinfo=ZONE)

        claim = reminder_for(UnmetDeadline(item, due_at), (), noon, ZONE)

        assert claim == ReminderClaim(item, kind, 0, due_at)

    def test_today_is_the_date_in_the_site_zone_not_the_server_zone(self):
        # 23:30 UTC on 3 Nov is already 4 Nov at UTC+2.
        now = datetime(2026, 11, 3, 23, 30, tzinfo=UTC)

        claim = reminder_for(UnmetDeadline(uuid4(), END_OF_TODAY), (), now, ZONE)

        assert claim is not None
        assert claim.kind == DeadlineReminderKind.DUE_TODAY

    def test_a_deadline_two_days_out_in_the_site_zone_gets_nothing(
        self,
    ):
        now = datetime(2026, 11, 3, 23, 30, tzinfo=UTC)
        due_at = datetime(2026, 11, 5, 23, 59, tzinfo=ZONE)

        assert reminder_for(UnmetDeadline(uuid4(), due_at), (), now, ZONE) is None


def _days_out(days: int) -> datetime:
    """The end of the local day `days` after NOW's local date."""
    return END_OF_TODAY + timedelta(days=days)


def _summary(**overrides) -> str:
    values = {
        "kind": DeadlineReminderKind.MISSED,
        "course_title": "Python",
        "item_title": "Loops",
        "count": 1,
        "due_at": END_OF_DAY,
        "now": NOW,
        "zone": ZONE,
        "time_limit": False,
    }
    return learner_summary(**{**values, **overrides})


class TestLearnerSummary:
    @pytest.mark.parametrize(
        ("kind", "overrides", "expected"),
        [
            (
                DeadlineReminderKind.MISSED,
                {},
                "The deadline for Loops in Python passed on 3 Nov 2026.",
            ),
            (
                DeadlineReminderKind.MISSED,
                {"item_title": None, "count": 3},
                "The deadline for 3 items in Python passed on 3 Nov 2026.",
            ),
            (
                DeadlineReminderKind.MISSED,
                {"item_title": None, "count": 1},
                "The deadline for 1 item in Python passed on 3 Nov 2026.",
            ),
            (
                DeadlineReminderKind.MISSED,
                {"item_title": None, "time_limit": True},
                "Your time to finish Python ended on 3 Nov 2026.",
            ),
            (
                DeadlineReminderKind.DUE_TODAY,
                {},
                "The deadline for Loops in Python is today, 3 Nov 2026.",
            ),
            (
                DeadlineReminderKind.DUE_TODAY,
                {"item_title": None, "count": 3},
                "3 items in Python have a deadline today, 3 Nov 2026.",
            ),
            (
                DeadlineReminderKind.DUE_TODAY,
                {"item_title": None, "count": 1},
                "1 item in Python has a deadline today, 3 Nov 2026.",
            ),
            (
                DeadlineReminderKind.DUE_TODAY,
                {"item_title": None, "time_limit": True},
                "Your time to finish Python ends today, 3 Nov 2026.",
            ),
        ],
    )
    def test_the_sentence_for_each_kind_and_shape(self, kind, overrides, expected):
        assert _summary(kind=kind, **overrides) == expected

    def test_a_missed_item_with_a_time_adds_it(self):
        due_at = datetime(2026, 11, 3, 17, 0, tzinfo=ZONE)

        summary = _summary(due_at=due_at)

        assert "3 Nov 2026" in summary
        assert "17:00 SAST" in summary

    def test_a_due_today_item_with_a_time_adds_it(self):
        due_at = datetime(2026, 11, 3, 17, 0, tzinfo=ZONE)

        summary = _summary(kind=DeadlineReminderKind.DUE_TODAY, due_at=due_at)

        assert "3 Nov 2026" in summary
        assert "17:00 SAST" in summary

    def test_the_time_and_date_are_read_in_the_site_zone(self):
        due_at = datetime(2026, 11, 3, 22, 30, tzinfo=UTC)

        summary = _summary(due_at=due_at)

        assert "4 Nov 2026" in summary
        assert "00:30 SAST" in summary

    def test_several_items_never_carry_a_time(self):
        due_at = datetime(2026, 11, 3, 17, 0, tzinfo=ZONE)

        summary = _summary(item_title=None, count=2, due_at=due_at)

        assert "17:00" not in summary

    @pytest.mark.parametrize(
        "kind", [DeadlineReminderKind.DUE_TODAY, DeadlineReminderKind.MISSED]
    )
    @pytest.mark.parametrize(
        "shape",
        [
            {},
            {"item_title": None, "count": 3},
            {"item_title": None, "time_limit": True},
        ],
    )
    def test_no_sentence_calls_a_deadline_due_or_overdue(self, kind, shape):
        summary = _summary(kind=kind, **shape).lower()

        assert " due " not in f" {summary} "
        assert "overdue" not in summary


class TestReminderForApproaching:
    def test_a_deadline_further_out_than_every_value_gets_nothing(self):
        due_at = _days_out(8)

        assert reminder_for(UnmetDeadline(uuid4(), due_at), (7, 1), NOW, ZONE) is None

    def test_three_days_out_gets_the_seven_day_claim(self):
        item = uuid4()
        due_at = _days_out(3)

        claim = reminder_for(UnmetDeadline(item, due_at), (7, 1), NOW, ZONE)

        assert claim == ReminderClaim(item, DeadlineReminderKind.APPROACHING, 7, due_at)

    def test_one_day_out_gets_the_one_day_claim(self):
        item = uuid4()
        due_at = _days_out(1)

        claim = reminder_for(UnmetDeadline(item, due_at), (7, 1), NOW, ZONE)

        assert claim == ReminderClaim(item, DeadlineReminderKind.APPROACHING, 1, due_at)

    def test_first_seen_five_days_out_gets_the_seven_day_claim(self):
        claim = reminder_for(UnmetDeadline(uuid4(), _days_out(5)), (1, 7), NOW, ZONE)

        assert claim is not None
        assert claim.days_before == 7

    def test_an_empty_list_gives_no_approaching_reminder(self):
        assert reminder_for(UnmetDeadline(uuid4(), _days_out(3)), (), NOW, ZONE) is None

    def test_an_empty_list_still_gives_due_today(self):
        claim = reminder_for(UnmetDeadline(uuid4(), END_OF_TODAY), (), NOW, ZONE)

        assert claim is not None
        assert claim.kind == DeadlineReminderKind.DUE_TODAY


class TestApproachingSummary:
    @pytest.mark.parametrize(
        ("overrides", "expected"),
        [
            (
                {},
                "The deadline for Loops in Python is 9 Nov 2026, in 5 days.",
            ),
            (
                {"item_title": None, "count": 3},
                "3 items in Python have a deadline on 9 Nov 2026, in 5 days.",
            ),
            (
                {"item_title": None, "count": 1},
                "1 item in Python has a deadline on 9 Nov 2026, in 5 days.",
            ),
            (
                {"item_title": None, "time_limit": True},
                "Your time to finish Python ends on 9 Nov 2026, in 5 days.",
            ),
        ],
    )
    def test_the_sentence_for_each_shape(self, overrides, expected):
        summary = _summary(
            kind=DeadlineReminderKind.APPROACHING, due_at=_days_out(5), **overrides
        )

        assert summary == expected

    @pytest.mark.parametrize(
        ("overrides", "expected"),
        [
            ({}, "The deadline for Loops in Python is tomorrow, 5 Nov 2026."),
            (
                {"item_title": None, "count": 3},
                "3 items in Python have a deadline tomorrow, 5 Nov 2026.",
            ),
            (
                {"item_title": None, "time_limit": True},
                "Your time to finish Python ends tomorrow, 5 Nov 2026.",
            ),
        ],
    )
    def test_one_day_out_reads_tomorrow(self, overrides, expected):
        summary = _summary(
            kind=DeadlineReminderKind.APPROACHING, due_at=_days_out(1), **overrides
        )

        assert summary == expected

    def test_an_item_with_a_time_names_the_time(self):
        due_at = datetime(2026, 11, 9, 17, 0, tzinfo=ZONE)

        summary = _summary(kind=DeadlineReminderKind.APPROACHING, due_at=due_at)

        assert "9 Nov 2026" in summary
        assert "17:00 SAST" in summary
        assert "5 days" in summary


class TestReminderClaimTargetKind:
    def test_a_claim_on_an_item_targets_the_collection_item(self):
        claim = ReminderClaim(uuid4(), DeadlineReminderKind.MISSED, 0, PASSED)

        assert claim.target_kind == ExtensionTarget.COLLECTION_ITEM

    def test_a_claim_on_the_time_limit_targets_the_time_limit(self):
        claim = ReminderClaim(None, DeadlineReminderKind.MISSED, 0, PASSED)

        assert claim.target_kind == ExtensionTarget.TIME_LIMIT


class TestEducatorSummary:
    def test_one_learner_reads_in_the_singular(self):
        summary = educator_summary(1, "Python", "Cohort A")

        assert "1 learner " in summary
        assert "Cohort A" in summary
        assert " has " in summary
        assert "Python" in summary

    def test_several_learners_read_in_the_plural(self):
        summary = educator_summary(3, "Python", "Cohort A")

        assert "3 learners" in summary
        assert "Cohort A" in summary
        assert " have " in summary
        assert "Python" in summary

    def test_one_learner_in_a_course_reads_in_the_singular(self):
        summary = educator_summary(1, "Python")

        assert "1 learner " in summary
        assert " has " in summary
        assert "Python" in summary

    def test_several_learners_in_a_course_read_in_the_plural(self):
        summary = educator_summary(3, "Python")

        assert "3 learners" in summary
        assert " have " in summary
        assert "Python" in summary

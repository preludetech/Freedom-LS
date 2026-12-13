from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from freedom_ls.deadlines.models import DeadlineReminderKind, ExtensionTarget
from freedom_ls.deadlines.reminders import (
    ReminderClaim,
    UnmetDeadline,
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

        claim = reminder_for(UnmetDeadline(item, PASSED), NOW)

        assert claim == ReminderClaim(item, DeadlineReminderKind.MISSED, 0, PASSED)

    def test_a_deadline_still_ahead_gets_nothing(self):
        ahead = NOW + timedelta(minutes=1)

        assert reminder_for(UnmetDeadline(uuid4(), ahead), NOW) is None


class TestLearnerSummaryMissed:
    def test_one_item_names_it_and_the_course(self):
        summary = learner_summary(
            course_title="Python",
            item_titles=["Loops"],
            local_date=date(2026, 11, 3),
            time_limit=False,
        )

        assert summary == "The deadline for Loops in Python passed on 3 Nov 2026."

    def test_several_items_are_counted(self):
        summary = learner_summary(
            course_title="Python",
            item_titles=["Loops", "Sets", "Maps"],
            local_date=date(2026, 11, 3),
            time_limit=False,
        )

        assert summary == "The deadline for 3 items in Python passed on 3 Nov 2026."

    def test_the_time_limit_says_the_time_to_finish_ended(self):
        summary = learner_summary(
            course_title="Python",
            item_titles=[],
            local_date=date(2026, 11, 3),
            time_limit=True,
        )

        assert summary == "Your time to finish Python ended on 3 Nov 2026."


class TestReminderClaimTargetKind:
    def test_a_claim_on_an_item_targets_the_collection_item(self):
        claim = ReminderClaim(uuid4(), DeadlineReminderKind.MISSED, 0, PASSED)

        assert claim.target_kind == ExtensionTarget.COLLECTION_ITEM

    def test_a_claim_on_the_time_limit_targets_the_time_limit(self):
        claim = ReminderClaim(None, DeadlineReminderKind.MISSED, 0, PASSED)

        assert claim.target_kind == ExtensionTarget.TIME_LIMIT

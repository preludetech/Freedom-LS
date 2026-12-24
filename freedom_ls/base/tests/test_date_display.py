from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import time_machine

from django.utils import timezone

from freedom_ls.base.date_display import (
    days_text,
    display_date,
    display_datetime,
    display_short_date,
    display_time,
    has_set_time,
    zoned_text,
)

JOHANNESBURG = ZoneInfo("Africa/Johannesburg")


def test_a_date_reads_day_short_month_year() -> None:
    assert display_date(date(2026, 11, 3)) == "3 Nov 2026"


def test_a_datetime_reads_date_then_24_hour_time_then_its_zone() -> None:
    instant = datetime(2026, 11, 3, 7, 37, tzinfo=JOHANNESBURG)

    with timezone.override(JOHANNESBURG):
        assert display_datetime(instant) == "3 Nov 2026, 07:37 SAST"


def test_a_datetime_is_shown_in_the_current_time_zone() -> None:
    instant = datetime(2026, 11, 3, 23, 30, tzinfo=ZoneInfo("UTC"))

    with timezone.override(JOHANNESBURG):
        assert display_date(instant) == "4 Nov 2026"
        assert display_time(instant) == "01:30"


@time_machine.travel(datetime(2026, 9, 1, 10, 0, tzinfo=ZoneInfo("UTC")), tick=False)
def test_a_short_date_this_year_reads_day_and_short_month() -> None:
    assert display_short_date(date(2026, 11, 18)) == "18 Nov"


@time_machine.travel(datetime(2026, 9, 1, 10, 0, tzinfo=ZoneInfo("UTC")), tick=False)
def test_a_short_date_in_another_year_keeps_the_year() -> None:
    assert display_short_date(date(2027, 11, 18)) == "18 Nov 2027"


def test_days_text_pluralises_by_count() -> None:
    assert (days_text(1), days_text(4)) == ("1 day", "4 days")


def test_zoned_text_names_the_zone() -> None:
    instant = datetime(2026, 3, 14, 17, 0, tzinfo=ZoneInfo("Africa/Johannesburg"))

    assert zoned_text(instant) == "14 Mar 2026, 17:00 SAST"


def test_zoned_text_writes_a_single_digit_day_without_a_zero() -> None:
    instant = datetime(2026, 3, 4, 17, 0, tzinfo=ZoneInfo("Africa/Johannesburg"))

    assert zoned_text(instant) == "4 Mar 2026, 17:00 SAST"


def _end_of_day(day: date) -> datetime:
    """An instant that stands for a date alone."""
    return datetime.combine(day, time.max, tzinfo=JOHANNESBURG)


def test_a_date_only_instant_has_no_set_time() -> None:
    assert has_set_time(_end_of_day(date(2026, 1, 1))) is False
    assert has_set_time(datetime(2026, 1, 1, 23, 59, tzinfo=JOHANNESBURG)) is True


@time_machine.travel(datetime(2026, 6, 1, tzinfo=UTC), tick=False)
def test_short_zoned_text_omits_the_year_in_the_current_year() -> None:
    assert zoned_text(_end_of_day(date(2026, 1, 1)), short=True) == "1 Jan"


@time_machine.travel(datetime(2026, 6, 1, tzinfo=UTC), tick=False)
def test_short_zoned_text_names_the_year_otherwise() -> None:
    assert zoned_text(_end_of_day(date(2020, 1, 1)), short=True) == "1 Jan 2020"


@time_machine.travel(datetime(2026, 12, 31, 23, 0, tzinfo=UTC), tick=False)
def test_short_zoned_text_judges_the_year_in_the_instants_own_zone() -> None:
    """It is already 1 Jan 2027 in Johannesburg, so a 2027 instant there is this year."""
    assert zoned_text(_end_of_day(date(2027, 1, 5)), short=True) == "5 Jan"


@time_machine.travel(datetime(2026, 3, 15, 8, tzinfo=UTC), tick=False)
def test_short_zoned_text_reads_today_on_the_instants_own_date() -> None:
    assert zoned_text(_end_of_day(date(2026, 3, 15)), short=True) == "Today"


@time_machine.travel(datetime(2026, 3, 15, 22, 30, tzinfo=UTC), tick=False)
def test_short_zoned_text_judges_today_in_the_instants_own_zone() -> None:
    """It is already 16 Mar in Johannesburg, so a 15 Mar instant there is not today."""
    assert zoned_text(_end_of_day(date(2026, 3, 15)), short=True) == "15 Mar"


@time_machine.travel(datetime(2026, 6, 1, tzinfo=UTC), tick=False)
def test_short_zoned_text_adds_a_set_time_with_the_zone() -> None:
    instant = datetime(2026, 1, 1, 9, 0, tzinfo=JOHANNESBURG)

    assert zoned_text(instant, short=True) == "1 Jan, 09:00 SAST"


@time_machine.travel(datetime(2026, 3, 15, 5, tzinfo=UTC), tick=False)
def test_short_zoned_text_due_today_at_a_set_time() -> None:
    instant = datetime(2026, 3, 15, 9, 0, tzinfo=JOHANNESBURG)

    assert zoned_text(instant, short=True) == "Today, 09:00 SAST"


def test_long_zoned_text_is_unchanged_by_the_short_option() -> None:
    instant = datetime(2026, 3, 15, 23, 59, tzinfo=ZoneInfo("Africa/Johannesburg"))

    assert zoned_text(instant) == "15 Mar 2026, 23:59 SAST"

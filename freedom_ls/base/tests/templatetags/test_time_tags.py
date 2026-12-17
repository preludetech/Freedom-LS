from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import pytest
import time_machine

from django.template import Context, Template

from freedom_ls.base.tests.templatetags.wait_duration_cases import WAIT_DURATION_CASES

JOHANNESBURG = ZoneInfo("Africa/Johannesburg")
DUE = datetime(2026, 3, 15, 23, 59, tzinfo=JOHANNESBURG)


def _render(**context: object) -> str:
    template = Template("{% load time_tags %}{% local_time due %}")
    return template.render(Context({"due": DUE, **context}))


def _render_with_format(format: str, due: datetime = DUE) -> str:
    template = Template("{% load time_tags %}{% local_time due format=format %}")
    return template.render(Context({"due": due, "format": format}))


def _end_of_day(day: date) -> datetime:
    """A deadline given as a date alone, as the resolver builds it."""
    return datetime.combine(day, time.max, tzinfo=JOHANNESBURG)


def test_the_datetime_attribute_is_the_utc_instant():
    assert 'datetime="2026-03-15T21:59:00+00:00"' in _render()


def test_an_end_of_day_instant_carries_whole_seconds():
    """A deadline without a time falls due at time.max; six fraction digits are outside
    the date-time format a browser is promised to parse."""
    end_of_day = datetime.combine(DUE.date(), time.max, tzinfo=JOHANNESBURG)

    rendered = Template("{% load time_tags %}{% local_time due %}").render(
        Context({"due": end_of_day})
    )

    assert 'datetime="2026-03-15T21:59:59+00:00"' in rendered


def test_the_text_names_the_site_zone():
    assert ">15 Mar 2026, 23:59 SAST</time>" in _render()


def test_the_element_is_the_local_time_component():
    assert 'x-data="localTime"' in _render()


def test_data_show_zone_follows_the_context_flag():
    assert 'data-show-zone="true"' in _render(show_time_zone_to_learners=True)
    assert 'data-show-zone="false"' in _render(show_time_zone_to_learners=False)
    assert 'data-show-zone="false"' in _render()


def test_the_utc_instant_is_independent_of_the_zone_the_value_arrives_in():
    in_utc = DUE.astimezone(UTC)
    template = Template("{% load time_tags %}{% local_time due %}")

    rendered = template.render(Context({"due": in_utc}))

    assert 'datetime="2026-03-15T21:59:00+00:00"' in rendered


@time_machine.travel(datetime(2026, 6, 1, tzinfo=UTC), tick=False)
def test_the_short_format_marks_the_element_and_keeps_the_instant():
    rendered = _render_with_format("short", _end_of_day(date(2026, 1, 1)))

    assert 'data-format="short"' in rendered
    assert "data-timed" not in rendered
    assert 'datetime="2026-01-01T21:59:59+00:00"' in rendered
    assert 'x-data="localTime"' in rendered
    assert ">1 Jan</time>" in rendered


@time_machine.travel(datetime(2026, 6, 1, tzinfo=UTC), tick=False)
def test_the_short_format_names_the_year_when_it_is_not_this_year():
    rendered = _render_with_format("short", _end_of_day(date(2020, 1, 1)))

    assert ">1 Jan 2020</time>" in rendered


@time_machine.travel(datetime(2026, 3, 15, 8, tzinfo=UTC), tick=False)
def test_a_short_instant_on_todays_date_reads_today_and_is_still_rewritten():
    """The browser re-judges "Today" in the viewer's zone, so the component stays on."""
    rendered = _render_with_format("short", _end_of_day(date(2026, 3, 15)))

    assert ">Today</time>" in rendered
    assert 'x-data="localTime"' in rendered
    assert 'datetime="2026-03-15T21:59:59+00:00"' in rendered


@time_machine.travel(datetime(2026, 6, 1, tzinfo=UTC), tick=False)
def test_a_short_instant_with_a_set_time_names_it_and_is_marked_timed():
    rendered = _render_with_format(
        "short", datetime(2026, 1, 1, 9, 0, tzinfo=JOHANNESBURG)
    )

    assert 'data-timed="true"' in rendered
    assert ">1 Jan, 09:00 SAST</time>" in rendered


@time_machine.travel(datetime(2026, 3, 15, 5, tzinfo=UTC), tick=False)
def test_a_short_instant_due_today_at_a_set_time_reads_today_and_the_time():
    rendered = _render_with_format(
        "short", datetime(2026, 3, 15, 9, 0, tzinfo=JOHANNESBURG)
    )

    assert ">Today, 09:00 SAST</time>" in rendered


def test_an_unknown_format_is_refused():
    with pytest.raises(ValueError, match="format"):
        _render_with_format("Short")


def test_the_default_format_has_no_format_attribute():
    assert "data-format" not in _render()


@pytest.mark.parametrize(("seconds", "expected"), WAIT_DURATION_CASES)
def test_wait_duration_reads_the_way_the_countdown_does(
    seconds: int, expected: str
) -> None:
    rendered = Template("{% load time_tags %}{{ seconds|wait_duration }}").render(
        Context({"seconds": seconds})
    )

    assert rendered == expected


def test_a_date_only_deadline_carries_its_site_zone_calendar_date():
    """A deadline given as a date alone reads as that date everywhere. The element
    carries the date for the browser to write as it is, and the server text has no
    time or zone."""
    rendered = _render_with_format("", _end_of_day(date(2027, 1, 6)))

    assert 'data-date="2027-01-06"' in rendered
    assert ">6 Jan 2027</time>" in rendered


@time_machine.travel(datetime(2026, 6, 1, tzinfo=UTC), tick=False)
def test_a_short_date_only_deadline_carries_its_calendar_date():
    rendered = _render_with_format("short", _end_of_day(date(2026, 12, 18)))

    assert 'data-date="2026-12-18"' in rendered
    assert ">18 Dec</time>" in rendered


def test_an_instant_with_a_set_time_carries_no_calendar_date():
    assert "data-date" not in _render()
    assert "data-date" not in _render_with_format("short")

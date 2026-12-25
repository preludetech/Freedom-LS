"""Tests for the <c-date /> and <c-datetime /> cotton components."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import lxml.html
from django_cotton.compiler_regex import CottonCompiler

from django.template import Context, Template
from django.utils import timezone

_cotton_compiler = CottonCompiler()
JOHANNESBURG = ZoneInfo("Africa/Johannesburg")


def _render(template_string: str, **context: object) -> str:
    with timezone.override(JOHANNESBURG):
        return Template(_cotton_compiler.process(template_string)).render(
            Context(context)
        )


def test_date_renders_the_display_format_in_a_time_element() -> None:
    result = _render('<c-date :value="when" />', when=date(2026, 11, 3))

    assert '<time datetime="2026-11-03">3 Nov 2026</time>' in result


def test_date_of_a_datetime_is_the_date_in_the_current_zone() -> None:
    instant = datetime(2026, 11, 3, 23, 30, tzinfo=ZoneInfo("UTC"))

    result = _render('<c-date :value="when" />', when=instant)

    assert ">4 Nov 2026</time>" in result


def test_only_the_date_of_a_datetime_is_rewritten_by_the_browser() -> None:
    instant = datetime(2026, 11, 3, 23, 30, tzinfo=ZoneInfo("UTC"))

    assert 'x-data="localTime"' in _render('<c-date :value="when" />', when=instant)
    assert "x-data" not in _render('<c-date :value="when" />', when=instant.date())


def test_date_leaves_no_space_before_following_punctuation() -> None:
    result = _render('<c-date :value="when" />.', when=date(2026, 11, 21))

    assert "21 Nov 2026</time>." in result


def test_date_without_a_value_renders_a_dash() -> None:
    assert _render('<c-date :value="when" />', when=None).strip() == "-"


def test_datetime_splits_date_and_time_into_two_elements() -> None:
    instant = datetime(2026, 11, 3, 7, 37, tzinfo=JOHANNESBURG)

    result = _render('<c-datetime :value="when" />', when=instant)

    [time] = lxml.html.fromstring(f"<div>{result}</div>").xpath(".//time")
    assert time.get("datetime") == "2026-11-03T07:37:00+02:00"
    [local_date] = time.xpath("./*[@data-local-date]")
    [local_time] = time.xpath("./*[@data-local-time]")
    assert (local_date.text, local_time.text) == ("3 Nov 2026,", "07:37 SAST")


def test_datetime_is_rewritten_into_the_viewers_zone_by_the_browser() -> None:
    instant = datetime(2026, 11, 3, 7, 37, tzinfo=JOHANNESBURG)

    assert 'x-data="localTime"' in _render('<c-datetime :value="when" />', when=instant)


def test_datetime_without_a_value_renders_a_dash() -> None:
    assert _render('<c-datetime :value="when" />', when=None).strip() == "-"

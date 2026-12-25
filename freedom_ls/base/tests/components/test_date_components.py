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


def test_date_renders_the_display_format_in_a_time_element_left_as_it_is() -> None:
    result = _render('<c-date :value="when" />.', when=date(2026, 11, 3))

    # The full stop follows the element with no space between.
    assert '<time datetime="2026-11-03">3 Nov 2026</time>.' in result
    assert "x-data" not in result


def test_date_of_a_datetime_is_in_the_current_zone_and_rewritten_by_the_browser() -> (
    None
):
    instant = datetime(2026, 11, 3, 23, 30, tzinfo=ZoneInfo("UTC"))

    result = _render('<c-date :value="when" />', when=instant)

    assert ">4 Nov 2026</time>" in result
    assert 'x-data="localTime"' in result


def test_date_without_a_value_renders_a_dash() -> None:
    assert _render('<c-date :value="when" />', when=None).strip() == "-"


def test_datetime_splits_date_and_time_and_is_rewritten_by_the_browser() -> None:
    instant = datetime(2026, 11, 3, 7, 37, tzinfo=JOHANNESBURG)

    result = _render('<c-datetime :value="when" />', when=instant)

    assert 'x-data="localTime"' in result
    [time] = lxml.html.fromstring(f"<div>{result}</div>").xpath(".//time")
    assert time.get("datetime") == "2026-11-03T07:37:00+02:00"
    [local_date] = time.xpath("./*[@data-local-date]")
    [local_time] = time.xpath("./*[@data-local-time]")
    assert (local_date.text, local_time.text) == ("3 Nov 2026,", "07:37 SAST")


def test_datetime_without_a_value_renders_a_dash() -> None:
    assert _render('<c-datetime :value="when" />', when=None).strip() == "-"

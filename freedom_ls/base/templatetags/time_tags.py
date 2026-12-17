from datetime import UTC, datetime
from typing import Literal

from django import template
from django.template import Context
from django.utils import formats
from django.utils.html import format_html, format_html_join
from django.utils.safestring import SafeString

from freedom_ls.base.date_display import DATE_DISPLAY_FORMAT
from freedom_ls.site_aware_models.time_zones import has_set_time, site_zone_text

register = template.Library()

FORMATS = ("", "short")


@register.filter
def wait_duration(seconds: int) -> str:
    """Seconds as the wait countdown shows them: "2 h 15 min" from an hour,
    "14 min 5 s" under an hour, "45 s" under a minute. Each number is joined to its
    unit with a no-break space so the line never wraps between them. The browser's
    countdown formats the same way, so the page reads the same with or without it."""
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}\u00a0h\u00a0{minutes}\u00a0min"
    if minutes:
        return f"{minutes}\u00a0min\u00a0{secs}\u00a0s"
    return f"{secs}\u00a0s"


@register.simple_tag(takes_context=True)
def local_time(
    context: Context, value: datetime, format: Literal["", "short"] = ""
) -> SafeString:
    """A <time> element the localTime Alpine component rewrites into the viewer's own zone.

    The server text is the site zone, labelled, so a page without JavaScript still says which
    zone it means. The datetime attribute carries the UTC instant the browser converts, to
    whole seconds: an end-of-day deadline falls at time.max, and six fraction digits are
    outside the date-time format a browser is promised to parse.

    "short" asks the browser for the day and month only, or "Today" when the instant falls on
    the viewer's own date, plus the time when the deadline has one (data-timed).

    A deadline set as a date alone is a calendar date, not a moment. Its element carries the
    site-zone date (data-date) and the text has no time or zone, so it reads as that date in
    every viewer zone instead of being converted."""
    if format not in FORMATS:
        raise ValueError(f"local_time format must be one of {FORMATS}, not {format!r}.")
    instant = value.astimezone(UTC).isoformat(timespec="seconds")
    show_zone = "true" if context.get("show_time_zone_to_learners") else "false"
    attrs: list[tuple[str, str]] = []
    date_only = not has_set_time(value)
    if date_only:
        attrs.append(("data-date", value.date().isoformat()))
    if format == "short":
        attrs.append(("data-format", "short"))
        if not date_only:
            attrs.append(("data-timed", "true"))
    return format_html(
        '<time datetime="{}" x-data="localTime" data-show-zone="{}"{}>{}</time>',
        instant,
        show_zone,
        format_html_join("", ' {}="{}"', attrs),
        formats.date_format(value, DATE_DISPLAY_FORMAT)
        if date_only and format != "short"
        else site_zone_text(value, short=format == "short"),
    )

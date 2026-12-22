import json
from datetime import date, datetime, timedelta

from django import template
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone
from django.utils.html import avoid_wrapping, format_html
from django.utils.safestring import SafeString, mark_safe
from django.utils.timesince import timesince
from django.utils.translation import ngettext

from freedom_ls.base.date_display import (
    display_date,
    display_datetime,
    display_short_date,
    display_time,
)

register = template.Library()

# The characters that could close a <script> element or open an HTML comment
# from inside a JSON string. Django's json_script escapes the same three, but
# its table (`django.utils.html._json_script_escapes`) is private.
_SCRIPT_JSON_ESCAPES = {
    ord("<"): "\\u003C",
    ord(">"): "\\u003E",
    ord("&"): "\\u0026",
}


@register.filter
def duration(value: object) -> str:
    """
    Template filter to render a timedelta as human-readable text, e.g. "1 hour".

    `timesince` floors to whole minutes, so it renders anything shorter than a
    minute as "0 minutes", which reads as though the wait is already over.
    Sub-minute values are spelled out in seconds here instead, formatted the
    way `timesince` formats its own units so the two read alike.

    The parameter is `object` rather than `timedelta` because a template can
    hand a filter anything; anything else renders as the empty string, the way
    a Django filter handed the wrong type does, rather than raising mid-render.

    Usage: {{ my_timedelta|duration }}
    """
    if not isinstance(value, timedelta):
        return ""

    seconds = int(value.total_seconds())
    if seconds < 60:
        return avoid_wrapping(
            ngettext("%(num)d second", "%(num)d seconds", seconds) % {"num": seconds}
        )

    now = timezone.now()
    return timesince(now, now + value)


@register.filter(is_safe=True)
def trim(value: str) -> str:
    """
    Strip leading and trailing whitespace from rendered markup, such as the
    newline a component file ends with, so text can sit flush against it.

    Usage: {% filter trim %}<c-datetime :value="when" />{% endfilter %}.
    """
    return str(value).strip()


@register.filter
def get_dict_item(dictionary, key):
    """
    Template filter to get an item from a dictionary by key.

    A template variable that was never added to the context resolves to the
    empty string, not `None`, so a template that has not been handed the dict
    at all must not crash the render either.

    Usage: {{ my_dict|get_dict_item:my_key }}
    """
    if not isinstance(dictionary, dict):
        return None
    return dictionary.get(key)


@register.filter(is_safe=True)
def json_ld_script(value: object, element_id: str) -> SafeString:
    """
    Serialise `value` as JSON-LD, wrapped in a <script type="application/ld+json"> tag.

    Structured data must use "application/ld+json" -- the type schema.org
    crawlers look for. `django.utils.html.json_script` renders the same
    payload as "application/json" instead, which is why this filter exists
    rather than reusing it directly.

    Usage: {{ my_dict|json_ld_script:"course-jsonld" }}
    """
    _payload = json.dumps(value, cls=DjangoJSONEncoder).translate(_SCRIPT_JSON_ESCAPES)
    _tag_template = '<script id="{}" type="application/ld+json">{}</script>'
    # The payload is escaped with the table above.
    return format_html(_tag_template, element_id, mark_safe(_payload))  # noqa: S308  # nosec B308 B703  # the JSON is escaped for a <script> context by _SCRIPT_JSON_ESCAPES


@register.filter
def inline_script_json(value: object) -> SafeString:
    """
    Template filter to render a value as JSON inside an inline <script>.

    json_script cannot be used for this: it wraps the JSON in a <script> element
    of its own, and the value here is an argument in the middle of a statement.

    Usage: gtag('event', 'name', {{ params|inline_script_json }});
    """
    # mark_safe is sound here: json.dumps quotes every string, and the three
    # characters that could leave the script context are escaped.
    return mark_safe(json.dumps(value).translate(_SCRIPT_JSON_ESCAPES))  # noqa: S308  # nosec B308 B703  # the JSON is escaped for a <script> context by _SCRIPT_JSON_ESCAPES  # nosemgrep: python.django.security.audit.avoid-mark-safe.avoid-mark-safe


@register.filter
def is_moment(value: object) -> bool:
    """Whether a value is a point in time, whose date depends on the zone it is read in,
    and not a calendar date.

    Usage: {% if value|is_moment %}
    """
    return isinstance(value, datetime) and timezone.is_aware(value)


@register.filter(name="display_date")
def display_date_filter(value: date | None) -> str:
    """
    A date as FLS writes one: "3 Nov 2026". Use <c-date> in markup; this filter is for
    the places a component cannot go, such as inside an attribute.

    Usage: aria-label="Generated {{ report.finished_at|display_date }}"
    """
    return display_date(value) if value else ""


@register.filter(name="display_short_date")
def display_short_date_filter(value: date | None) -> str:
    """
    A date as a day and month, "3 Nov", with the year when it is not this year. Use
    <c-date short> in markup; this filter is for the places a component cannot go.
    """
    return display_short_date(value) if value else ""


@register.filter(name="display_datetime")
def display_datetime_filter(value: datetime | None) -> str:
    """
    A date-time in the current time zone, with the zone named: "3 Nov 2026, 07:37 SAST".
    For a PDF, where no script runs; a page uses <c-datetime>.

    Usage: {{ attempt.disturbed_at|display_datetime }}
    """
    return display_datetime(value) if value else ""


@register.filter(name="display_time")
def display_time_filter(value: datetime | None) -> str:
    """The time part of a date-time, on a 24-hour clock: "07:37"."""
    return display_time(value) if value else ""

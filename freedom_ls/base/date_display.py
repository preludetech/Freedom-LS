"""The one way FLS writes a date and a time for a person to read: "3 Nov 2026" and
"3 Nov 2026, 07:37", on a 24-hour clock. Templates reach these through <c-date> and
<c-datetime>; Python formats through the functions below."""

from datetime import date, datetime, time

from django.utils import formats, timezone
from django.utils.translation import ngettext

DATE_DISPLAY_FORMAT = "j M Y"
SHORT_DATE_DISPLAY_FORMAT = "j M"
TIME_DISPLAY_FORMAT = "H:i"
DATETIME_DISPLAY_FORMAT = f"{DATE_DISPLAY_FORMAT}, {TIME_DISPLAY_FORMAT}"


def _in_current_zone(value: datetime) -> datetime:
    return timezone.localtime(value) if timezone.is_aware(value) else value


def display_date(value: date) -> str:
    """A date, or a datetime's date in the current time zone."""
    if isinstance(value, datetime):
        value = _in_current_zone(value)
    return formats.date_format(value, DATE_DISPLAY_FORMAT)


def display_short_date(value: date) -> str:
    """A date as a day and month, "3 Nov", keeping the year when it is not this year."""
    if value.year == timezone.localdate().year:
        return formats.date_format(value, SHORT_DATE_DISPLAY_FORMAT)
    return formats.date_format(value, DATE_DISPLAY_FORMAT)


def display_time(value: datetime) -> str:
    return formats.time_format(_in_current_zone(value), TIME_DISPLAY_FORMAT)


def display_datetime(value: datetime) -> str:
    """A date-time in the current time zone with the zone named, "3 Nov 2026, 07:37 SAST",
    for a file read away from the page that made it. A naive value names no zone."""
    local = _in_current_zone(value)
    text = formats.date_format(local, DATETIME_DISPLAY_FORMAT)
    return f"{text} {local.tzname()}" if timezone.is_aware(local) else text


def days_text(days: int) -> str:
    """A number of days, "1 day" or "4 days"."""
    return ngettext("%(count)d day", "%(count)d days", days) % {"count": days}


def has_set_time(instant: datetime) -> bool:
    """Whether an instant carries a time of its own. An instant that stands for a date alone
    sits at the last microsecond of its day, judged in the instant's own zone."""
    return instant.time() != time.max


def zoned_text(instant: datetime, *, short: bool = False) -> str:
    """An instant written in its own zone with the zone named, as the admin shows it and as
    the learner pages show it before the browser rewrites it.

    The short form is the day and abbreviated month, plus the year only when it is not this
    year, judged in the instant's own zone. An instant on today's date reads "Today" instead.
    An instant with a set time adds it, with the zone named, as the long form does."""
    if not short:
        return f"{formats.date_format(instant, DATETIME_DISPLAY_FORMAT)} {instant.tzname()}"
    now = timezone.now().astimezone(instant.tzinfo)
    if instant.date() == now.date():
        text = "Today"
    elif instant.year != now.year:
        text = formats.date_format(instant, DATE_DISPLAY_FORMAT)
    else:
        text = formats.date_format(instant, SHORT_DATE_DISPLAY_FORMAT)
    if has_set_time(instant):
        text += (
            f", {formats.time_format(instant, TIME_DISPLAY_FORMAT)} {instant.tzname()}"
        )
    return text

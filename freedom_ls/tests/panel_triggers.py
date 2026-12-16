"""Reading the URL a rendered dialog trigger opens, without the return URL it carries."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import lxml.html
from panel_framework.return_url import RETURN_URL_PARAM


def without_return_url(url: str) -> str:
    """`url` with the `next` parameter a dialog trigger appends removed, so a
    test can compare the action URL a page offers with the one it expects."""
    parts = urlsplit(url)
    query = [
        (name, value)
        for name, value in parse_qsl(parts.query, keep_blank_values=True)
        if name != RETURN_URL_PARAM
    ]
    return urlunsplit(parts._replace(query=urlencode(query)))


def trigger_url(trigger: lxml.html.HtmlElement) -> str:
    """The action URL a dialog trigger fetches, without its return URL; an
    empty string when the element fetches nothing."""
    return without_return_url(trigger.get("hx-get") or "")

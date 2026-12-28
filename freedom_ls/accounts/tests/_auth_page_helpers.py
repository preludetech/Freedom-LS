"""Shared HTML-scraping helpers for the accounts page tests."""

from __future__ import annotations

import re
from html import unescape
from urllib.parse import parse_qs, urlparse

import lxml.html

from django.urls import reverse


def _hrefs_to(html: str, url_name: str) -> list[str]:
    """Every href on the page that points at `url_name`."""
    target_path = reverse(url_name)
    hrefs = [unescape(h) for h in re.findall(r'href="([^"]*)"', html)]
    return [h for h in hrefs if urlparse(h).path == target_path]


def _header_html(html: str) -> str:
    """The `<header>…</header>` fragment of the page."""
    match = re.search(r"<header.*?</header>", html, re.DOTALL)
    assert match, "page has no <header> element"
    return match.group(0)


def _enclosing_div_html(html: str, marker_index: int) -> str:
    """The `<div>` that opens nearest before `marker_index`, with everything it nests."""
    start = html.rfind("<div", 0, marker_index)
    depth = 0
    index = start
    while True:
        next_open = html.find("<div", index + 1)
        next_close = html.find("</div>", index + 1)
        if next_close == -1:
            return ""
        if next_open != -1 and next_open < next_close:
            depth += 1
            index = next_open
            continue
        if depth == 0:
            return html[start : next_close + len("</div>")]
        depth -= 1
        index = next_close


def _login_errors_html(html: str) -> str:
    """The login page's error callout, with its action, or "" if absent. The
    signup offer under the form is not part of it."""
    marker = html.find('data-testid="login-errors"')
    if marker == -1:
        return ""
    return _enclosing_div_html(html, marker)


def _outermost_callouts(html: str) -> list[lxml.html.HtmlElement]:
    """Each callout the page is sent with a reason to show, once: the elements
    with a tone that sit inside no other such element.

    A callout under `x-show` waits for something to fail in the browser, as the
    header's panels do on every signed-in page, so it is left out."""
    toned = lxml.html.fromstring(html).cssselect("[data-tone]")
    return [
        element
        for element in toned
        if not any(
            outer.get("data-tone") or outer.get("x-show")
            for outer in element.iterancestors()
        )
    ]


def _toast_severities(html: str) -> list[str]:
    """The severity of each toast a response carries."""
    toasts = lxml.html.fromstring(f"<div>{html}</div>").cssselect(
        '[id^="toast-"][data-severity]'
    )
    return [toast.get("data-severity") for toast in toasts]


def _next_param(location: str) -> str | None:
    """Return the single `next` query-param value from a redirect Location, if any."""
    values = parse_qs(urlparse(location).query).get("next")
    return values[0] if values else None

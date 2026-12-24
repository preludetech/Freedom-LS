"""The text the localTime Alpine component writes, in the viewer's own zone."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from django_cotton.compiler_regex import CottonCompiler
from playwright.sync_api import Browser, Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site
from django.template import Context, Template

from freedom_ls.base.viewer_zone import VIEWER_ZONE_COOKIE

_TIME_ELEMENT = (
    '<time id="when" datetime="{instant}" x-data="localTime" '
    'data-show-zone="{show_zone}">server text</time>'
)


def _render(markup: str, context: dict[str, object]) -> str:
    return Template(CottonCompiler().process(markup)).render(Context(context))


def _append_holder(page: Page, holder_id: str, html: str) -> None:
    """Put `html` in a new element of the page, replacing any with the same id."""
    page.evaluate(
        """([holderId, html]) => {
            document.getElementById(holderId)?.remove();
            const holder = document.createElement("div");
            holder.id = holderId;
            holder.innerHTML = html;
            document.body.appendChild(holder);
        }""",
        [holder_id, html],
    )


def _check_the_project_format(page: Page) -> None:
    """The text reads "6 Nov 2026, 14:03" rather than the en-US browser's own
    "Nov 6, 2026, 02:03 PM", with the short zone name only when data-show-zone is
    "true".
    """
    for show_zone, expected in (
        ("false", "6 Nov 2026, 14:03"),
        ("true", "6 Nov 2026, 14:03 UTC"),
    ):
        _append_holder(
            page,
            "holder",
            _TIME_ELEMENT.format(
                instant="2026-11-06T14:03:00+00:00", show_zone=show_zone
            ),
        )
        expect(
            page.locator("#when"), f"localTime text with show-zone {show_zone}"
        ).to_have_text(expected)


def _check_a_date_only_deadline_is_not_shifted(page: Page) -> None:
    """A deadline set as a date alone reads as its own calendar date with no time,
    even for a viewer east of the site. A deadline with a set time converts.
    """
    for html, expected in (
        (
            '<time id="when" datetime="2099-12-18T23:59:59+00:00" x-data="localTime" '
            'data-show-zone="false" data-date="2099-12-18" data-format="short">x</time>',
            "18 Dec 2099",
        ),
        (
            '<time id="when" datetime="2027-01-06T23:59:59+00:00" x-data="localTime" '
            'data-show-zone="false" data-date="2027-01-06">x</time>',
            "6 Jan 2027",
        ),
        (
            '<time id="when" datetime="2027-01-06T09:00:00+00:00" x-data="localTime" '
            'data-show-zone="false">x</time>',
            "6 Jan 2027, 11:00",
        ),
    ):
        _append_holder(page, "holder", html)
        expect(page.locator("#when"), f"deadline reads {expected}").to_have_text(
            expected
        )


def _check_a_split_datetime_keeps_its_two_parts(page: Page) -> None:
    """<c-datetime> wraps between its date and its time, so the browser rewrites
    each part in place. 22:30 UTC on 1 March is 11:30 on 2 March in Auckland.
    """
    _append_holder(
        page,
        "split",
        _render(
            '<c-datetime :value="when" />',
            {"when": datetime(2026, 3, 1, 22, 30, tzinfo=UTC)},
        ),
    )
    expect(
        page.locator("#split [data-local-date]"), "date part of a split datetime"
    ).to_have_text("2 Mar 2026,")
    expect(
        page.locator("#split [data-local-time]"), "time part of a split datetime"
    ).to_have_text("11:30")


def _check_dates_read_in_the_viewers_zone(page: Page) -> None:
    """22:30 UTC on 1 March is 2 March in Auckland; a calendar date stays put."""
    moment = datetime(2020, 3, 1, 22, 30, tzinfo=UTC)
    _append_holder(
        page,
        "dates",
        _render(
            '<p id="moment"><c-date :value="moment" /></p>'
            '<p id="short"><c-date :value="moment" short /></p>'
            '<p id="calendar"><c-date :value="calendar" /></p>',
            {"moment": moment, "calendar": moment.date()},
        ),
    )
    expect(page.locator("#moment"), "date of a moment").to_have_text("2 Mar 2020")
    expect(page.locator("#short"), "short date of a moment").to_have_text("2 Mar 2020")
    expect(page.locator("#calendar"), "calendar date").to_have_text("1 Mar 2020")


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_times_read_in_the_viewers_zone_in_the_project_format(
    browser: Browser, live_server: LiveServer, live_server_site: Site
) -> None:
    with browser.new_context(locale="en-US", timezone_id="UTC") as context:
        page = context.new_page()
        page.goto(live_server.url)
        _check_the_project_format(page)

    with browser.new_context(
        locale="en-US", timezone_id="Africa/Johannesburg"
    ) as context:
        page = context.new_page()
        page.goto(live_server.url)
        _check_a_date_only_deadline_is_not_shifted(page)

    with browser.new_context(locale="en-NZ", timezone_id="Pacific/Auckland") as context:
        page = context.new_page()
        page.goto(live_server.url)
        _check_a_split_datetime_keeps_its_two_parts(page)
        _check_dates_read_in_the_viewers_zone(page)
        # The page tells the server the viewer's zone, for the text the server writes.
        cookies = {cookie["name"]: cookie["value"] for cookie in context.cookies()}
        assert cookies[VIEWER_ZONE_COOKIE] == "Pacific/Auckland", "viewer zone cookie"

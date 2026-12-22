"""E2E tests for the localTime Alpine component's text format."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from django_cotton.compiler_regex import CottonCompiler
from playwright.sync_api import Browser, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site
from django.template import Context, Template

from freedom_ls.base.viewer_zone import VIEWER_ZONE_COOKIE

_TIME_ELEMENT = (
    '<time id="when" datetime="{instant}" x-data="localTime" '
    'data-show-zone="{show_zone}">server text</time>'
)


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_local_time_uses_the_project_format_in_any_browser_locale(
    browser: Browser, live_server: LiveServer, live_server_site: Site
) -> None:
    """A localTime element reads "6 Nov 2026, 14:03" whatever the browser locale is.

    The component used to pass the browser's locale to Intl.DateTimeFormat, so an
    en-US browser showed "Nov 6, 2026, 02:03 PM". The zone is still the viewer's,
    and the short zone name is appended only when data-show-zone is "true".
    Each of en-US, de-DE and en-GB gets its own browser context.
    """
    for locale in ("en-US", "de-DE", "en-GB"):
        context = browser.new_context(locale=locale, timezone_id="UTC")
        page = context.new_page()
        try:
            page.goto(live_server.url)
            for show_zone, expected in (
                ("false", "6 Nov 2026, 14:03"),
                ("true", "6 Nov 2026, 14:03 UTC"),
            ):
                page.evaluate(
                    """([html]) => {
                        document.getElementById("when")?.remove();
                        const holder = document.createElement("div");
                        holder.innerHTML = html;
                        document.body.appendChild(holder.firstElementChild);
                    }""",
                    [
                        _TIME_ELEMENT.format(
                            instant="2026-11-06T14:03:00+00:00", show_zone=show_zone
                        )
                    ],
                )
                expect(
                    page.locator("#when"),
                    f"localTime text under {locale} with show-zone {show_zone}",
                ).to_have_text(expected)
        finally:
            context.close()


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_a_date_only_deadline_is_not_shifted_into_a_zone_east_of_the_site(
    browser: Browser, live_server: LiveServer, live_server_site: Site
) -> None:
    """A deadline set as a date alone reads as its own calendar date with no time.

    It used to be converted into the viewer's zone, so 18 Dec at the end of the day in
    UTC read "19 Dec, 01:59" for a viewer in Johannesburg. A deadline with a set time
    still converts.
    """
    context = browser.new_context(locale="en-US", timezone_id="Africa/Johannesburg")
    page = context.new_page()
    try:
        page.goto(live_server.url)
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
            page.evaluate(
                """([html]) => {
                    document.getElementById("when")?.remove();
                    const holder = document.createElement("div");
                    holder.innerHTML = html;
                    document.body.appendChild(holder.firstElementChild);
                }""",
                [html],
            )
            expect(page.locator("#when")).to_have_text(expected)
    finally:
        context.close()


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_a_datetime_split_for_wrapping_keeps_its_two_parts_in_the_viewers_zone(
    browser: Browser, live_server: LiveServer, live_server_site: Site
) -> None:
    """<c-datetime> wraps between its date and its time, so the browser rewrites each
    part in place. 22:30 UTC on 1 March is 11:30 on 2 March in Auckland."""
    html = Template(CottonCompiler().process('<c-datetime :value="when" />')).render(
        Context({"when": datetime(2026, 3, 1, 22, 30, tzinfo=UTC)})
    )
    context = browser.new_context(locale="en-NZ", timezone_id="Pacific/Auckland")
    page = context.new_page()
    try:
        page.goto(live_server.url)
        page.evaluate(
            """([html]) => {
                const holder = document.createElement("div");
                holder.id = "holder";
                holder.innerHTML = html;
                document.body.appendChild(holder);
            }""",
            [html],
        )
        expect(page.locator("#holder [data-local-date]")).to_have_text("2 Mar 2026,")
        expect(page.locator("#holder [data-local-time]")).to_have_text("11:30")
    finally:
        context.close()


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_the_date_of_a_moment_reads_in_the_viewers_zone_and_a_calendar_date_stays(
    browser: Browser, live_server: LiveServer, live_server_site: Site
) -> None:
    """22:30 UTC on 1 March is 2 March in Auckland. The page also tells the server the
    viewer's zone, for the text the server writes."""
    moment = datetime(2020, 3, 1, 22, 30, tzinfo=UTC)
    html = Template(
        CottonCompiler().process(
            '<p id="moment"><c-date :value="moment" /></p>'
            '<p id="short"><c-date :value="moment" short /></p>'
            '<p id="calendar"><c-date :value="calendar" /></p>'
        )
    ).render(Context({"moment": moment, "calendar": moment.date()}))
    context = browser.new_context(locale="en-NZ", timezone_id="Pacific/Auckland")
    page = context.new_page()
    try:
        page.goto(live_server.url)
        page.evaluate(
            """([html]) => {
                const holder = document.createElement("div");
                holder.innerHTML = html;
                document.body.appendChild(holder);
            }""",
            [html],
        )
        expect(page.locator("#moment")).to_have_text("2 Mar 2020")
        expect(page.locator("#short")).to_have_text("2 Mar 2020")
        expect(page.locator("#calendar")).to_have_text("1 Mar 2020")
        cookies = {cookie["name"]: cookie["value"] for cookie in context.cookies()}
        assert cookies[VIEWER_ZONE_COOKIE] == "Pacific/Auckland"
    finally:
        context.close()

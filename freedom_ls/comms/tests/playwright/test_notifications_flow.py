"""Browser flows for the notification bell and the notification centre.

The Django test client covers what the server renders: badge counts, panel and
list contents, filtering, paging, isolation and the focus markers it emits.
What only a browser shows is covered here: the Alpine bell opening and closing
by mouse and keyboard, the HTMX swaps, where keyboard focus really lands, the
URL and history behaviour, and the panel's layout on a phone.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Locator, Page, Route, expect

from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.comms.factories import (
    ConversationFactory,
    MessageFactory,
    NotificationFactory,
)
from freedom_ls.comms.models import Notification
from freedom_ls.conftest import reverse_url
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

PHONE_WIDTH = 375


def _bell(page: Page) -> Locator:
    # By id, not accessible name: once the panel has loaded, its close
    # button's name ("Close notifications") also contains "Notifications",
    # so a name-based lookup stops being unique.
    return page.locator("#notification-bell")


def _bell_label(page: Page) -> Locator:
    return page.locator("#notification-bell-label")


def _requests_to(page: Page, url_name: str) -> list[str]:
    """Every request the page issues to the named URL from now on."""
    path = reverse(url_name)
    seen: list[str] = []

    def record(request) -> None:
        if path in request.url:
            seen.append(request.url)

    page.on("request", record)
    return seen


def _centre_url(live_server) -> str:
    return reverse_url(live_server, "comms:notification_list")


def _row(page: Page, title: str) -> Locator:
    return page.locator("#notification-list li", has_text=title)


def _unread_marker(row: Locator) -> Locator:
    return row.get_by_text("Unread", exact=True)


def _focused_id(page: Page) -> str:
    return str(page.evaluate("document.activeElement.id"))


def test_notifications_flow(
    live_server,
    logged_in_page: Page,
    logged_in_user: User,
    mock_site_context,
    settings,
) -> None:
    settings.NOTIFICATION_BADGE_POLL_SECONDS = 1
    page = logged_in_page
    bell = _bell(page)
    panel_heading = page.get_by_role("heading", name="Notifications")
    NotificationFactory(user=logged_in_user, data__course_title="Registered Course")
    NotificationFactory(user=logged_in_user, data__course_title="Other Course")

    # The bell shows the badge; Enter on the focused bell opens the panel.
    page.goto(reverse_url(live_server, "conversations:inbox"))
    expect(_bell_label(page)).to_have_text("Notifications, 2 new")
    panel_requests = _requests_to(page, "comms:notification_panel")
    bell.focus()
    page.keyboard.press("Enter")
    expect(bell).to_have_attribute("aria-expanded", "true")
    expect(panel_heading).to_be_visible()
    expect(
        page.get_by_text("You've been registered for Registered Course")
    ).to_be_visible()

    # Opening zeroes the badge with one request.
    expect(_bell_label(page)).to_have_text("Notifications, none new")
    assert len(panel_requests) == 1

    # Escape closes the panel and returns focus to the bell.
    page.keyboard.press("Escape")
    expect(bell).to_have_attribute("aria-expanded", "false")
    assert _focused_id(page) == "notification-bell"

    # Mark all as read, from the keyboard, updates the panel and badge with one
    # request and moves focus to the panel heading.
    bell.click()
    expect(bell).to_have_attribute("aria-expanded", "true")
    mark_all = page.get_by_role("button", name="Mark all as read")
    expect(mark_all).to_be_enabled()
    mark_all_requests = _requests_to(page, "comms:notification_mark_all_read")
    mark_all.focus()
    page.keyboard.press("Enter")
    expect(mark_all).to_be_disabled()
    expect(page.locator("#notification-panel-heading")).to_be_focused()
    expect(
        page.locator("#notification-panel ul").get_by_text("Unread", exact=True)
    ).to_have_count(0)
    expect(_bell_label(page)).to_have_text("Notifications, none new")
    assert len(mark_all_requests) == 1
    page.keyboard.press("Escape")
    expect(bell).to_have_attribute("aria-expanded", "false")

    # A new notification refreshes the badge on the poll and keeps focus on the bell.
    bell.focus()
    NotificationFactory(user=logged_in_user, data__course_title="Gamma Course")
    expect(_bell_label(page)).to_have_text("Notifications, 1 new", timeout=5000)
    assert _focused_id(page) == "notification-bell"

    # The centre: the unread filter lists only unread rows.
    NotificationFactory(user=logged_in_user, data__course_title="Newest Course")
    page.goto(_centre_url(live_server))
    page.get_by_role("navigation", name="Filter").get_by_role(
        "link", name="Unread"
    ).click()
    expect(page).to_have_url(re.compile(r"[?&]filter=unread\b"))
    expect(_row(page, "Gamma Course")).to_be_visible()
    expect(page.get_by_text("Registered Course")).to_have_count(0)

    # Marking a row read in the unread view removes it and moves focus to the
    # next row's button.
    _row(page, "Newest Course").get_by_role("button", name="Mark read").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_text("Newest Course")).to_have_count(0)
    expect(
        _row(page, "Gamma Course").get_by_role("button", name="Mark read")
    ).to_be_focused()

    # Back in the full list, a row toggles read then unread.
    page.get_by_role("navigation", name="Filter").get_by_role(
        "link", name="All", exact=True
    ).click()
    expect(_row(page, "Newest Course")).to_be_visible()
    gamma_unread = _unread_marker(_row(page, "Gamma Course"))
    expect(gamma_unread).to_be_visible()
    _row(page, "Gamma Course").get_by_role("button", name="Mark read").click()
    expect(page).to_have_url(re.compile(r"/notifications/?$"))
    expect(gamma_unread).to_have_count(0)
    _row(page, "Gamma Course").get_by_role("button", name="Mark unread").click()
    expect(gamma_unread).to_be_visible()

    # Clicking a row outside the message text opens its target.
    gamma = Notification.objects.get(data__course_title="Gamma Course")
    _row(page, "Gamma Course").click(position={"x": 12, "y": 12})
    expect(page).to_have_url(re.compile(re.escape(live_server.url + gamma.url)))

    # Mark all as read clears every marker and moves keyboard focus to the banner.
    NotificationFactory.create_batch(2, user=logged_in_user)
    page.goto(_centre_url(live_server))
    expect(
        page.locator("#notification-list ul").get_by_text("Unread", exact=True).first
    ).to_be_visible()
    page.get_by_role("button", name="Mark all as read").focus()
    page.keyboard.press("Enter")
    banner = page.locator("#notification-list-up-to-date")
    expect(banner).to_be_focused()
    expect(
        page.locator("#notification-list ul").get_by_text("Unread", exact=True)
    ).to_have_count(0)

    # Pagination pushes the page into the URL and survives a reload.
    NotificationFactory.create_batch(19, user=logged_in_user)
    page.goto(_centre_url(live_server))
    expect(page.locator("#notification-list li")).to_have_count(20)
    page.get_by_role("link", name="2", exact=True).click()
    expect(page).to_have_url(re.compile(r"[?&]page=2\b"))
    expect(page.locator("#notification-list li")).to_have_count(5)
    page.reload()
    expect(page.locator("#notification-list li")).to_have_count(5)
    expect(page.get_by_text("Registered Course")).to_be_visible()

    # The unread filter survives a reload and Back restores the full list.
    page.get_by_role("navigation", name="Filter").get_by_role(
        "link", name="Unread"
    ).click()
    expect(page).to_have_url(re.compile(r"[?&]filter=unread\b"))
    page.reload()
    expect(page.get_by_text("Registered Course")).to_have_count(0)
    page.go_back()
    expect(page).to_have_url(re.compile(r"[?&]page=2\b"))
    expect(page.get_by_text("Registered Course")).to_be_visible()
    # The whole page came back, not just the list fragment.
    expect(page.get_by_role("heading", name="Notifications", level=1)).to_be_visible()

    # Layout: the open panel is a full-width sheet on a phone.
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        page.goto(reverse_url(live_server, "conversations:inbox"))
        bell.click()
        panel = page.locator("#notification-panel")
        # The content hides while it loads, so the rows show the load is over.
        expect(panel.locator("ul")).to_be_visible()
        assert_no_horizontal_overflow(page)
        if viewport["width"] == PHONE_WIDTH:
            box = panel.bounding_box()
            assert box is not None
            assert box["width"] == pytest.approx(PHONE_WIDTH, abs=1)
            expect(
                page.get_by_role("button", name="Close notifications")
            ).to_be_visible()


def _check_a_header_panel_shows_its_loading_indicator(
    page: Page, button_id: str, panel_url_name: str, rows: Locator
) -> None:
    """The open panel showed nothing while loading: the indicator sat at opacity 0."""
    held: list[Route] = []
    panel_url = f"**{reverse(panel_url_name)}*"
    # Hold the response until the assertions have run.
    page.route(panel_url, lambda route: held.append(route))

    page.locator(button_id).click()

    indicator = page.locator("[popover]:popover-open .htmx-indicator")
    expect(indicator, f"{button_id}: no loading text").to_have_text(
        re.compile("Loading")
    )
    expect(indicator, f"{button_id}: loading indicator not visible").to_have_css(
        "opacity", "1"
    )
    held[0].continue_()
    expect(rows, f"{button_id}: rows never loaded").to_be_visible()
    page.unroute(panel_url)
    page.keyboard.press("Escape")
    expect(
        page.locator(button_id), f"{button_id}: Escape did not close the panel"
    ).to_have_attribute("aria-expanded", "false")
    expect(rows, f"{button_id}: panel still shown after Escape").to_be_hidden()


def _check_the_panels_open_one_at_a_time(page: Page) -> None:
    bell = _bell(page)
    messages_button = page.locator("#messages-button")
    messages_panel = page.locator("#messages-panel")

    # Opening the panel loads the newest conversations with an excerpt.
    messages_button.click()
    expect(messages_button, "messages panel did not open").to_have_attribute(
        "aria-expanded", "true"
    )
    expect(
        messages_panel.get_by_text("Kai Ngata"), "messages panel: no sender"
    ).to_be_visible()
    expect(
        messages_panel.get_by_text("Welcome to the course"),
        "messages panel: no excerpt",
    ).to_be_visible()

    # Opening the bell closes the messages panel.
    bell.click()
    expect(bell, "bell did not open").to_have_attribute("aria-expanded", "true")
    expect(
        messages_button, "opening the bell left the messages button expanded"
    ).to_have_attribute("aria-expanded", "false")
    expect(
        messages_panel, "opening the bell left the messages panel shown"
    ).to_be_hidden()

    # Opening the messages panel again closes the bell.
    messages_button.click()
    expect(messages_button, "messages panel did not reopen").to_have_attribute(
        "aria-expanded", "true"
    )
    expect(bell, "opening messages left the bell expanded").to_have_attribute(
        "aria-expanded", "false"
    )
    expect(messages_panel, "messages panel not shown").to_be_visible()

    # Escape closes the panel and returns focus to the button.
    page.keyboard.press("Escape")
    expect(messages_button, "Escape left the messages panel open").to_have_attribute(
        "aria-expanded", "false"
    )
    assert _focused_id(page) == "messages-button", (
        "Escape did not return focus to the messages button"
    )


def _check_a_failed_reopen_recovers_with_try_again(
    page: Page,
    page_errors: list[Exception],
    button_id: str,
    panel_id: str,
    url_name: str,
    failed_testid: str,
) -> None:
    """The caller has already loaded this panel once."""
    button = page.locator(button_id)
    list_ = page.locator(f"{panel_id} ul")
    panel_url = f"**{reverse(url_name)}*"
    # The last load's rows are still there, so wait for this open's own request.
    with page.expect_response(panel_url):
        button.click()
    expect(list_, f"{button_id}: rows not shown").to_be_visible()
    button.click()
    page.route(panel_url, lambda route: route.fulfill(status=500))

    button.click()

    error = page.get_by_test_id(failed_testid)
    expect(
        error.get_by_role("alert"), f"{button_id}: failed reopen showed no error"
    ).to_be_visible()
    expect(list_, "failed reopen: stale rows shown").to_be_hidden()

    page.unroute(panel_url)
    error.get_by_role("button", name="Try again").click()

    expect(list_, "Try again: rows not shown").to_be_visible()
    expect(error, "Try again: error still shown").to_be_hidden()
    assert page_errors == [], "failed reopen: the page raised an error"
    assert page.locator(panel_id).evaluate(
        "el => el.closest('[popover]').matches(':popover-open')"
    ), "Try again: popover closed"
    page.keyboard.press("Escape")
    expect(button, f"{button_id}: Escape left the panel open").to_have_attribute(
        "aria-expanded", "false"
    )


def _check_the_messages_panel_fits_every_viewport(page: Page, url: str) -> None:
    """The open panel fills a phone and its close button works.

    The page is loaded at each width, so the rows seen are the ones this open
    fetched and not a previous open's, still shown until its request hides them.
    """
    messages_button = page.locator("#messages-button")
    messages_panel = page.locator("#messages-panel")
    for viewport in QA_VIEWPORTS:
        width = viewport["width"]
        page.set_viewport_size(viewport)
        page.goto(url)
        messages_button.click()
        # Wait for the rows: the content hides while they load.
        expect(
            messages_panel.get_by_text("Kai Ngata"),
            f"messages panel at {width}px: no rows",
        ).to_be_visible()
        assert_no_horizontal_overflow(page)
        if width == PHONE_WIDTH:
            box = messages_panel.bounding_box()
            assert box is not None, f"messages panel at {width}px: no box"
            assert box["width"] == pytest.approx(PHONE_WIDTH, abs=1), (
                f"messages panel at {width}px is not full width"
            )
            page.get_by_role("button", name="Close messages").click()
        else:
            page.keyboard.press("Escape")
        expect(
            messages_button, f"messages panel at {width}px did not close"
        ).to_have_attribute("aria-expanded", "false")
        expect(
            messages_panel, f"messages panel at {width}px still shown"
        ).to_be_hidden()


def _check_the_bell_panel_fits_a_short_screen(page: Page, url: str) -> None:
    page.set_viewport_size({"width": 844, "height": 390})
    # A fresh load, so the panel is measured with the rows this open fetched.
    page.goto(url)

    _bell(page).click()
    see_all = page.get_by_role("link", name="See all", exact=True)
    expect(see_all, "short screen: no See all link").to_be_attached()

    # The panel is placed again on the tick after its rows show.
    page.wait_for_function(
        "document.getElementById('notification-panel').parentElement"
        ".getBoundingClientRect().bottom <= window.innerHeight"
    )
    see_all.scroll_into_view_if_needed()
    expect(see_all, "short screen: See all out of view").to_be_in_viewport()
    page.keyboard.press("Escape")


def _check_the_bell_works_without_popover_support(page: Page, url: str) -> None:
    """``page`` is a new one: an init script stays on its page."""
    page.add_init_script(
        "delete HTMLElement.prototype.popover;"
        "delete HTMLElement.prototype.showPopover;"
        "delete HTMLElement.prototype.hidePopover;"
    )
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url)
    bell = _bell(page)
    panel = page.locator("#notification-panel").locator("xpath=..")

    bell.click()
    expect(bell, "no popover support: bell did not open").to_have_attribute(
        "aria-expanded", "true"
    )
    expect(panel, "no popover support: panel not marked open").to_have_attribute(
        "data-popover-open", ""
    )

    bell.click()
    expect(bell, "no popover support: bell did not close").to_have_attribute(
        "aria-expanded", "false"
    )
    expect(panel, "no popover support: panel left open").not_to_have_attribute(
        "data-popover-open", ""
    )
    assert errors == [], "no popover support: the page raised an error"


def test_a_learner_uses_the_header_panels(
    live_server, logged_in_page: Page, logged_in_user: User, mock_site_context
) -> None:
    kai = UserFactory(first_name="Kai", last_name="Ngata")
    MessageFactory(
        conversation=ConversationFactory(between=(logged_in_user, kai)),
        sender=kai,
        body="Welcome to the course",
    )
    NotificationFactory(user=logged_in_user, data__course_title="First Course")
    NotificationFactory.create_batch(7, user=logged_in_user)
    page = logged_in_page
    page_errors: list[Exception] = []
    page.on("pageerror", lambda error: page_errors.append(error))
    inbox_url = reverse_url(live_server, "conversations:inbox")
    page.goto(inbox_url)

    # First: each indicator shows on a panel's first load.
    _check_a_header_panel_shows_its_loading_indicator(
        page,
        "#messages-button",
        "conversations:recent",
        page.locator("#messages-panel").get_by_text("Kai Ngata"),
    )
    _check_a_header_panel_shows_its_loading_indicator(
        page,
        "#notification-bell",
        "comms:notification_panel",
        page.locator("#notification-panel ul"),
    )
    _check_the_panels_open_one_at_a_time(page)
    for button_id, panel_id, url_name, failed_testid in (
        (
            "#messages-button",
            "#messages-panel",
            "conversations:recent",
            "messages-load-failed",
        ),
        (
            "#notification-bell",
            "#notification-panel",
            "comms:notification_panel",
            "notifications-load-failed",
        ),
    ):
        _check_a_failed_reopen_recovers_with_try_again(
            page, page_errors, button_id, panel_id, url_name, failed_testid
        )
    _check_the_messages_panel_fits_every_viewport(page, inbox_url)
    _check_the_bell_panel_fits_a_short_screen(page, inbox_url)
    _check_the_bell_works_without_popover_support(page.context.new_page(), inbox_url)

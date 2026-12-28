"""Browser flows for direct messaging: reading, starting and writing messages.

The Django test client covers what the server renders. What only a browser
shows is covered here: navigation between the list and a thread, the poll, the
composer's script, scroll position and the layout at each viewport.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import cast

import pytest
from playwright.sync_api import Locator, Page, Route, expect
from pytest_django.fixtures import SettingsWrapper
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site
from django.db.models import QuerySet

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.comms.factories import ConversationFactory, MessageFactory
from freedom_ls.comms.messaging_policy import (
    MessagingDecision,
    MessagingPolicy,
    MessagingRefusal,
)
from freedom_ls.comms.models import Conversation, Message
from freedom_ls.conftest import reverse_url
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_csrf_failure_keeps_the_form,
    assert_csrf_refusal_recovers,
    assert_no_horizontal_overflow,
    spoil_csrf_token,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

PHONE = {"width": 375, "height": 812}
DESKTOP = {"width": 1280, "height": 800}


class OpenPolicy(MessagingPolicy):
    """Lets everyone on the site message everyone else."""

    def can_start(
        self, *, sender: User, recipient: User, site: Site
    ) -> MessagingDecision:
        return MessagingDecision.allow()

    def can_reply(
        self, *, sender: User, recipient: User, site: Site, conversation: Conversation
    ) -> MessagingDecision:
        return MessagingDecision.allow()

    def recipients_for(self, *, sender: User, site: Site) -> QuerySet[User]:
        return User.objects.filter(site=site).exclude(pk=sender.pk)


class ChippedPolicy(OpenPolicy):
    """Everyone is staff, in four cohorts, one with a long name."""

    def is_messaging_staff(self, *, user: User, site: Site) -> bool:
        return True

    def visible_cohort_names(
        self, *, viewer: User, other: User, site: Site
    ) -> list[str]:
        return [
            "Health and Safety Representatives, Northern Depots and Warehouses",
            "Intake B",
            "Intake C",
            "Intake D",
        ]


class ClosedPolicy(OpenPolicy):
    """Refuses every reply."""

    def can_reply(
        self, *, sender: User, recipient: User, site: Site, conversation: Conversation
    ) -> MessagingDecision:
        return MessagingDecision.refuse(MessagingRefusal.CLOSED_BY_CONFIGURATION)


def _check_reading_a_conversation_on_a_phone(
    live_server: LiveServer, page: Page, conversation: Conversation, user: User
) -> None:
    page.goto(reverse_url(live_server, "conversations:inbox"))
    row = page.get_by_role("link", name="Kai Ngata")
    expect(row, "inbox: no row for Kai").to_be_visible()
    expect(
        row.get_by_text("Unread", exact=True), "inbox: row not unread"
    ).to_be_visible()

    # Opening it shows the message and a back link; the list pane is hidden.
    row.click()
    expect(
        page.locator("#thread-log").get_by_text("Welcome to the course"),
        "thread: message not shown",
    ).to_be_visible()
    back = page.get_by_role("link", name="Back to messages")
    expect(back, "thread: no back link").to_be_visible()

    # Back returns to the inbox, where the row is now read.
    back.click()
    expect(
        page.get_by_role("heading", name="Messages"), "back link: not on the inbox"
    ).to_be_visible()
    expect(
        page.get_by_role("link", name="Kai Ngata").get_by_text("Unread", exact=True),
        "back link: row still unread",
    ).to_have_count(0)

    # The thread pane is hidden while the list shows, and browser back from
    # a thread returns to the list.
    expect(
        page.get_by_text("Select a conversation to read it."),
        "inbox: thread pane shown on a phone",
    ).to_be_hidden()
    page.get_by_role("link", name="Kai Ngata").click()
    expect(
        page.locator("#thread-log").get_by_text("Welcome to the course"),
        "reopened thread: no message",
    ).to_be_visible()
    expect(
        page.get_by_role("link", name="Kai Ngata"), "thread: list pane still shown"
    ).to_have_count(0)
    page.go_back()
    expect(
        page.get_by_role("heading", name="Messages"), "browser back: not on the inbox"
    ).to_be_visible()
    expect(
        page.get_by_role("link", name="Kai Ngata"), "browser back: row not shown"
    ).to_be_visible()

    # A link inside the viewer's own bubble is not painted in the bubble's colour.
    MessageFactory(
        conversation=conversation,
        sender=user,
        body="See https://example.com/a for details",
    )
    page.goto(reverse_url(live_server, "conversations:thread", args=[conversation.pk]))
    own_link = page.locator("li[data-own] a[href='https://example.com/a']")
    expect(own_link, "own bubble: link not shown").to_be_visible()
    link_colour, bubble_colour = own_link.evaluate(
        "el => [getComputedStyle(el).color,"
        " getComputedStyle(el.parentElement).backgroundColor]"
    )
    assert link_colour != bubble_colour, "own bubble: link painted in bubble colour"


def _check_a_polled_reply_is_appended_beside_the_draft(
    page: Page, conversation: Conversation, sender: User
) -> None:
    """The caller is on the conversation's thread page."""
    page.set_viewport_size(DESKTOP)
    box = page.get_by_label("Message to Kai Ngata")

    # A message arrives while a reply is half typed.
    box.fill("Half a reply")
    MessageFactory(
        conversation=conversation, sender=sender, body="Did you see the new topic?"
    )

    # The poll appends it and leaves the draft alone.
    expect(
        page.locator("#thread-log").get_by_text("Did you see the new topic?"),
        "poll: reply not appended",
    ).to_be_visible()
    expect(box, "poll: draft lost").to_have_value("Half a reply")

    # The announcement names the sender and the count, never the text.
    status = page.locator("#thread-status")
    expect(status, "poll: wrong announcement").to_have_text(
        "1 new message from Kai Ngata"
    )
    assert "Did you see" not in (status.text_content() or ""), (
        "poll: announcement holds the message text"
    )
    box.fill("")


def _check_the_keyboard_shows_the_other_cohorts(page: Page) -> None:
    """The caller is on a thread page under ChippedPolicy."""
    button = page.locator("button[data-more-count='2']")
    hidden = page.get_by_test_id("cohort-chip").filter(has_text="Intake C")
    expect(hidden, "header: third cohort shown at once").to_be_hidden()

    button.focus()
    page.keyboard.press("Enter")

    expect(hidden, "header: third cohort not shown").to_be_visible()
    expect(hidden, "header: focus not on the first new chip").to_be_focused()
    expect(
        page.get_by_test_id("cohort-chip").filter(has_text="Intake D")
    ).to_be_visible()
    expect(button, "header: button still shown").to_be_hidden()


def _check_the_inbox_and_thread_fit_every_viewport(
    live_server: LiveServer, page: Page
) -> None:
    for viewport in QA_VIEWPORTS:
        width = viewport["width"]
        page.set_viewport_size(viewport)
        page.goto(reverse_url(live_server, "conversations:inbox"))
        assert_no_horizontal_overflow(page)
        page.get_by_role("link", name="Kai Ngata").first.click()
        expect(
            page.locator("#thread-log").get_by_text("Welcome to the course"),
            f"layout at {width}px: thread did not open",
        ).to_be_visible()
        assert_no_horizontal_overflow(page)


def test_a_learner_reads_a_conversation_on_a_phone_and_receives_a_reply(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
    mock_site_context: Site,
    settings: SettingsWrapper,
) -> None:
    settings.MESSAGING_ENABLED = True
    settings.MESSAGING_POLICY = f"{__name__}.ChippedPolicy"
    settings.MESSAGE_THREAD_POLL_SECONDS = 1
    page = logged_in_page
    page.set_viewport_size(PHONE)
    kai = UserFactory(first_name="Kai", last_name="Ngata")
    conversation = cast(
        "Conversation", ConversationFactory(between=(logged_in_user, kai))
    )
    MessageFactory(conversation=conversation, sender=kai, body="Welcome to the course")

    _check_reading_a_conversation_on_a_phone(
        live_server, page, conversation, logged_in_user
    )
    _check_a_polled_reply_is_appended_beside_the_draft(page, conversation, kai)
    _check_the_keyboard_shows_the_other_cohorts(page)
    _check_the_inbox_and_thread_fit_every_viewport(live_server, page)


def _new_message_dialog(page: Page) -> Locator:
    return page.get_by_role("dialog", name="New message")


def _new_message_button(page: Page) -> Locator:
    return page.get_by_label("Conversations").get_by_role("link", name="New message")


def _check_the_messages_panel_leads_to_the_open_dialog(
    live_server: LiveServer, page: Page
) -> None:
    page.set_viewport_size(PHONE)
    page.goto(reverse_url(live_server, "conversations:inbox"))
    page.locator("#messages-button").click()
    page.locator("#messages-panel").get_by_role("link", name="New message").click()

    dialog = _new_message_dialog(page)
    expect(dialog, "panel link: dialog not open").to_be_visible()
    expect(page).to_have_url(reverse_url(live_server, "conversations:start"))
    field = dialog.get_by_label("To")
    expect(field, "panel link: field not focused").to_be_focused()
    # A bottom sheet: the full width, against the bottom edge.
    page.wait_for_function(
        "() => { const box = document.querySelector('#app-modal')"
        ".getBoundingClientRect();"
        " return Math.abs(box.bottom - window.innerHeight) < 1"
        " && Math.abs(box.width - window.innerWidth) < 1; }"
    )

    page.keyboard.press("Escape")
    expect(dialog, "Esc: dialog still open").to_be_hidden()
    expect(_new_message_button(page), "Esc: focus not on the button").to_be_focused()

    # The header takes input again, and nothing else of the page stays inert.
    expect(
        page.locator("[data-shell-navigation][inert], [data-server-inert][inert]"),
        "Esc: part of the page still inert",
    ).to_have_count(0)
    page.locator("#messages-button").click()
    panel = page.locator("#messages-panel")
    expect(panel, "Esc: header button does nothing").to_be_visible()
    page.keyboard.press("Escape")
    expect(panel, "Esc: messages panel still open").to_be_hidden()


def _check_a_first_message_from_the_dialog_on_a_phone(page: Page) -> None:
    """The caller is on the messages page with the dialog closed."""
    # The page behind the closed dialog takes input again.
    _new_message_button(page).click()
    dialog = _new_message_dialog(page)
    expect(dialog.get_by_label("To"), "button: field not focused").to_be_focused()

    dialog.get_by_label("To").fill("kai")
    expect(
        dialog.get_by_role("link", name="Ana Smith"), "search: Ana still listed"
    ).to_have_count(0)
    dialog.get_by_role("link", name="Kai Ngata").click()

    expect(dialog, "selection: dialog still open").to_be_hidden()
    expect(
        page.get_by_label("Conversations"), "selection on a phone: list shown"
    ).to_be_hidden()
    expect(page.get_by_test_id("thread-no-messages")).to_be_visible()
    page.get_by_label("Message to Kai Ngata").fill("Hello Kai")
    page.get_by_role("button", name="Send").click()
    expect(
        page.locator("#thread-log").get_by_text("Hello Kai"), "phone send: not shown"
    ).to_be_visible()


def _check_closing_the_dialog_leaves_the_conversation(page: Page) -> None:
    """The caller is on a conversation's page."""
    page.set_viewport_size(DESKTOP)
    url = page.url
    button = _new_message_button(page)
    dialog = _new_message_dialog(page)

    button.click()
    expect(dialog.get_by_label("To"), "dialog: field not focused").to_be_focused()
    dialog.get_by_label("To").fill("ana")
    page.keyboard.press("Escape")
    expect(dialog, "Esc in a filled field: dialog still open").to_be_hidden()
    expect(button, "Esc: focus not on the button").to_be_focused()
    expect(page.locator("#thread-log").get_by_text("Hello Kai")).to_be_visible()
    assert page.url == url, "the dialog changed the address"

    button.click()
    dialog.get_by_label("To").fill("ana")
    page.mouse.click(10, DESKTOP["height"] - 10)
    expect(dialog, "outside click: dialog still open").to_be_hidden()


def _check_failed_requests_say_why_in_place(
    live_server: LiveServer, page: Page
) -> None:
    """The caller is on the messages page with the dialog closed."""
    # A marker that survives only while the document is not reloaded.
    page.evaluate("window.sameDocument = true")
    button = _new_message_button(page)
    dialog = _new_message_dialog(page)
    search = "**/messages/new/search/**"
    button.click()
    field = dialog.get_by_label("To")
    error = dialog.get_by_test_id("request-error").filter(visible=True)

    failures: list[tuple[str, str, Callable[[Route], None]]] = [
        ("ann", "server", lambda route: route.fulfill(status=500)),
        ("anna", "missing", lambda route: route.fulfill(status=404)),
        ("annab", "connection", lambda route: route.abort()),
    ]
    for term, variant, answer in failures:
        page.route(search, answer)
        field.fill(term)
        expect(error, f"search {variant}: no line").to_have_attribute(
            "data-variant", variant
        )
        page.unroute(search)

    field.fill("ana")
    expect(
        dialog.get_by_role("link", name="Ana Smith"), "search: no results again"
    ).to_be_visible()
    expect(error, "search: line stayed").to_have_count(0)
    page.keyboard.press("Escape")

    start = reverse_url(live_server, "conversations:start")
    page.route(start, lambda route: route.fulfill(status=404))
    button.click()
    expect(
        page.get_by_label("Conversations")
        .get_by_test_id("request-error")
        .filter(visible=True),
        "button: no line",
    ).to_have_attribute("data-variant", "missing")
    page.unroute(start)
    assert page.evaluate("window.sameDocument === true"), "a failure reloaded the page"


def _check_selecting_a_person_opens_an_empty_conversation(page: Page) -> None:
    """The caller is on the messages page with the dialog closed."""
    _new_message_button(page).click()
    expect(
        page.get_by_label("Conversations")
        .get_by_test_id("request-error")
        .filter(visible=True),
        "button: line stayed",
    ).to_have_count(0)
    dialog = _new_message_dialog(page)
    dialog.get_by_label("To").fill("ana")
    # The results carry the term once the search has answered.
    expect(
        dialog.get_by_role("link", name="Kai Ngata"), "search: Kai still listed"
    ).to_have_count(0)
    dialog.get_by_role("link", name="Ana Smith").click()

    expect(page, "selection: search in the address").to_have_url(
        re.compile(r"/messages/new/\?recipient=\d+$")
    )
    row = page.get_by_label("Conversations").get_by_role("link", name="Ana Smith")
    expect(row, "selection: row not selected").to_have_attribute("aria-current", "true")
    send = page.get_by_role("button", name="Send")
    expect(send, "selection: composer not shown").to_be_visible()
    send_bottom = send.evaluate("el => el.getBoundingClientRect().bottom")
    assert send_bottom <= DESKTOP["height"], "selection: composer below the fold"

    # "New message" reopens the search as it was typed.
    _new_message_button(page).click()
    expect(dialog.get_by_label("To"), "reopened: term lost").to_have_value("ana")
    dialog.get_by_role("link", name="Ana Smith").click()


def _check_their_first_message_lands_beside_the_draft(
    page: Page, user: User, other: User
) -> None:
    """The caller is on the page of a person with no conversation yet."""
    box = page.get_by_label("Message to Ana Smith")
    box.click()
    box.press_sequentially("Hello Ana")

    conversation = ConversationFactory(between=(user, other))
    MessageFactory(conversation=conversation, sender=other, body="Are you there?")

    log = page.locator("#thread-log")
    expect(
        log.get_by_text("Are you there?"), "first message: not shown"
    ).to_be_visible()
    expect(page.get_by_test_id("thread-no-messages")).to_be_hidden()
    expect(box, "first message: draft lost").to_have_value("Hello Ana")
    expect(box, "first message: focus lost").to_be_focused()
    row = page.get_by_label("Conversations").get_by_role("link", name="Ana Smith")
    expect(row, "first message: row shown twice or not at all").to_have_count(1)
    expect(row, "first message: row not selected").to_have_attribute(
        "aria-current", "true"
    )

    page.get_by_role("button", name="Send").click()
    page.wait_for_url(f"**/messages/{conversation.pk}/")
    expect(log.get_by_text("Are you there?"), "sent: theirs missing").to_be_visible()
    expect(log.get_by_text("Hello Ana"), "sent: own missing").to_be_visible()

    # Once the message is sent, "New message" starts from an empty search.
    _new_message_button(page).click()
    expect(
        _new_message_dialog(page).get_by_label("To"), "sent: old search kept"
    ).to_have_value("")
    page.keyboard.press("Escape")


def test_a_learner_starts_new_messages_from_the_dialog(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
    mock_site_context: Site,
    settings: SettingsWrapper,
) -> None:
    settings.MESSAGING_ENABLED = True
    settings.MESSAGING_POLICY = f"{__name__}.OpenPolicy"
    settings.MESSAGE_THREAD_POLL_SECONDS = 1
    page = logged_in_page
    UserFactory(first_name="Kai", last_name="Ngata")
    ana = UserFactory(first_name="Ana", last_name="Smith")
    bo = UserFactory(first_name="Bo", last_name="Reed")

    _check_the_messages_panel_leads_to_the_open_dialog(live_server, page)
    _check_a_first_message_from_the_dialog_on_a_phone(page)
    _check_closing_the_dialog_leaves_the_conversation(page)
    _check_failed_requests_say_why_in_place(live_server, page)
    _check_selecting_a_person_opens_an_empty_conversation(page)
    _check_their_first_message_lands_beside_the_draft(page, logged_in_user, ana)
    start = reverse_url(live_server, "conversations:start")
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        page.goto(start)
        expect(_new_message_dialog(page)).to_be_visible()
        assert_no_horizontal_overflow(page)
        page.goto(f"{start}?recipient={bo.pk}")
        expect(page.get_by_test_id("thread-no-messages")).to_be_visible()
        assert_no_horizontal_overflow(page)


def _open_thread(
    live_server: LiveServer, page: Page, user: User, settings: SettingsWrapper
) -> Conversation:
    settings.MESSAGING_ENABLED = True
    settings.MESSAGING_POLICY = f"{__name__}.OpenPolicy"
    kai = UserFactory(first_name="Kai", last_name="Ngata")
    conversation = cast("Conversation", ConversationFactory(between=(user, kai)))
    MessageFactory(conversation=conversation, sender=kai, body="Welcome to the course")
    page.goto(
        reverse_url(live_server, "conversations:thread", kwargs={"pk": conversation.pk})
    )
    expect(
        page.locator("#thread-log").get_by_text("Welcome to the course")
    ).to_be_visible()
    return conversation


def _sent_bodies(conversation: Conversation) -> list[str]:
    return list(
        Message.objects.filter(conversation=conversation)
        .exclude(body="Welcome to the course")
        .order_by("created_at")
        .values_list("body", flat=True)
    )


def _answer_with(status: int) -> Callable[[Route], None]:
    return lambda route: route.fulfill(status=status)


def test_thread_composer_flow(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
    mock_site_context: Site,
    settings: SettingsWrapper,
) -> None:
    """The composer on a thread page: a double click posts once and returns
    focus to the box, Send is disabled while a request is in flight, Ctrl+Enter
    sends, the character counter shows only near the limit, a network failure
    offers a Retry that sends once with the same client key, an out-of-date
    form token is retried once and sends, a CSRF refusal a retry cannot fix
    keeps the draft, and a refused send keeps the draft and shows the reason."""
    page = logged_in_page
    conversation = _open_thread(live_server, page, logged_in_user, settings)
    box = page.get_by_label("Message to Kai Ngata")
    send = page.get_by_role("button", name="Send")
    sent: list[str] = []

    # A double click on Send posts once and focus returns to the box.
    box.fill("Only once")
    send.dblclick()
    expect(page.locator("#thread-log").get_by_text("Only once")).to_have_count(1)
    expect(box, "focus did not return to the box after sending").to_be_focused()
    sent.append("Only once")
    assert _sent_bodies(conversation) == sent, "double click did not post exactly once"

    # The Send button stays disabled for the whole request. It used to stay
    # enabled because the form, not the button, issues the request.
    held: list[Route] = []
    page.route("**/messages/*/send/", lambda route: held.append(route))
    box.fill("Slow send")
    with page.expect_request("**/messages/*/send/"):
        send.click()
    expect(send, "Send enabled while the request was in flight").to_be_disabled()
    held[0].continue_()
    expect(page.locator("#thread-log").get_by_text("Slow send")).to_have_count(1)
    expect(send).to_be_enabled()
    page.unroute("**/messages/*/send/")
    sent.append("Slow send")
    assert _sent_bodies(conversation) == sent, "slow send did not post exactly once"

    # Ctrl+Enter sends, and the hint says so.
    expect(page.get_by_text("Ctrl+Enter to send")).to_be_visible()
    box.fill("From the keyboard")
    box.press("Control+Enter")
    expect(page.locator("#thread-log").get_by_text("From the keyboard")).to_be_visible()
    sent.append("From the keyboard")
    assert _sent_bodies(conversation) == sent, "Ctrl+Enter did not send the message"

    # The counter is hidden at 1799 characters and shows 150 left at 1850.
    counter = page.locator("#composer [aria-live=polite]")
    box.fill("a" * 1799)
    expect(counter, "counter shown at 1799 characters").to_be_hidden()
    box.fill("a" * 1850)
    expect(counter).to_have_text("150 characters left")
    box.fill("")

    # A network failure offers Retry, which sends once with the same key.
    key = page.locator("#composer input[name=client_key]").input_value()
    page.route("**/messages/*/send/", lambda route: route.abort())
    box.fill("Flaky network")
    send.click()
    failed = page.get_by_test_id("composer-failed")
    expect(failed.get_by_role("alert")).to_be_visible()
    assert _sent_bodies(conversation) == sent, "aborted request still stored a message"

    page.unroute("**/messages/*/send/")
    failed.get_by_role("button", name="Retry").click()
    expect(page.locator("#thread-log").get_by_text("Flaky network")).to_have_count(1)
    expect(failed).to_be_hidden()
    sent.append("Flaky network")
    assert _sent_bodies(conversation) == sent, "Retry did not send exactly once"
    assert page.locator("#composer input[name=client_key]").input_value() != key, (
        "client key was not rotated after the retry"
    )

    # A server error and a 404 for a send say why, and leave the page as it is:
    # a reload would lose the typed message. The send after them shows the
    # document is still the same.
    page.evaluate("window.sameDocument = true")
    error = page.locator("#composer").get_by_test_id("request-error")
    box.fill("Kept through a 404")
    for status, variant in ((500, "server"), (404, "missing")):
        page.route("**/messages/*/send/", _answer_with(status))
        send.click()
        expect(error.filter(visible=True), f"{status} send: no line").to_have_attribute(
            "data-variant", variant
        )
        page.unroute("**/messages/*/send/")
    expect(send).to_be_enabled()
    expect(box, "404 send: typed message lost").to_have_value("Kept through a 404")
    send.click()
    expect(error.filter(visible=True), "next send: line stayed").to_have_count(0)
    expect(page.locator("#thread-log").get_by_text("Kept through a 404")).to_have_count(
        1
    )
    assert page.evaluate("window.sameDocument === true"), "404 send reloaded the page"
    sent.append("Kept through a 404")
    assert _sent_bodies(conversation) == sent, "send after a 404 did not post once"

    # An out-of-date token is fixed by one retry with a fresh one, and the
    # message is sent once.
    box.fill("Sent through a stale token")
    assert_csrf_refusal_recovers(page, send, "**/messages/*/send/")
    expect(
        page.locator("#thread-log").get_by_text("Sent through a stale token")
    ).to_have_count(1)
    sent.append("Sent through a stale token")
    assert _sent_bodies(conversation) == sent, "the retry did not send exactly once"

    # A CSRF refusal puts one callout in front of the composer and keeps the draft.
    # Before the policy refusal, which leaves a different alert on the page.
    box.fill("Draft through a refusal")
    assert_csrf_failure_keeps_the_form(
        page, page.locator("#composer"), box, send, "**/messages/*/send/"
    )
    assert _sent_bodies(conversation) == sent, "refused CSRF check stored a message"
    # The cleared CSRF cookie comes back with a fresh load.
    page.reload()

    # A refused send keeps the draft and shows the reason. Last, because it
    # switches the policy to one that refuses every reply.
    settings.MESSAGING_POLICY = f"{__name__}.ClosedPolicy"
    box.fill("Still my draft")
    send.click()
    expect(page.locator("#composer").get_by_role("alert")).to_be_visible()
    expect(box, "refused send cleared the draft").to_have_value("Still my draft")
    assert _sent_bodies(conversation) == sent, "refused send stored a message"

    # A lost connection after a refusal leaves only the line about the connection.
    page.route("**/messages/*/send/", lambda route: route.abort())
    send.click()
    expect(failed, "lost connection after a refusal: no line").to_be_visible()
    expect(
        page.get_by_test_id("composer-alert"), "the refusal line stayed"
    ).to_be_hidden()
    expect(page.locator("#composer").get_by_role("alert")).to_have_count(1)
    page.unroute("**/messages/*/send/")


OFFSET_IN_LOG = (
    "el => el.getBoundingClientRect().top"
    " - document.querySelector('#thread-log').getBoundingClientRect().top"
)


COMPOSER_VIEWPORTS = [
    {"width": 1920, "height": 1080},
    DESKTOP,
    {"width": 768, "height": 1024},
    PHONE,
]


def _check_loading_earlier_messages_keeps_the_readers_place(page: Page) -> None:
    log = page.locator("#thread-log")
    load_earlier = page.get_by_role("button", name="Load earlier messages")
    reading = page.locator("#thread-log").get_by_text("Entry 36", exact=True)
    expect(reading, "load earlier: Entry 36 not shown").to_be_visible()

    # Prepending older messages with the log scrolled to the top used to leave
    # scrollTop at 0, jumping the reader to the oldest message. The log scrolls
    # by the height of the prepended entries, so the entry the reader was
    # looking at has not moved.
    log.evaluate("el => { el.scrollTop = 0; }")
    top_before = reading.evaluate(OFFSET_IN_LOG)
    load_earlier.click()
    expect(
        page.locator("#thread-log").get_by_text("Entry 06", exact=True),
        "load earlier: no first page",
    ).to_be_attached()
    page.wait_for_function("() => document.querySelector('#thread-log').scrollTop > 0")
    top_after = reading.evaluate(OFFSET_IN_LOG)
    assert abs(top_after - top_before) < 2, (
        "first load-earlier moved the entry the reader was looking at"
    )

    # Loading the final page removed the control above the log, which grew the
    # log and moved the entry the reader was looking at upward.
    reading = page.locator("#thread-log").get_by_text("Entry 06", exact=True)
    log.evaluate("el => { el.scrollTop = 0; }")
    top_before = reading.evaluate("el => el.getBoundingClientRect().top")
    load_earlier.click()
    expect(
        page.locator("#thread-log").get_by_text("Entry 01", exact=True),
        "load earlier: no last page",
    ).to_be_attached()
    expect(load_earlier, "load-earlier control left after the last page").to_have_count(
        0
    )
    page.wait_for_function("() => document.querySelector('#thread-log').scrollTop > 0")
    top_after = reading.evaluate("el => el.getBoundingClientRect().top")
    assert abs(top_after - top_before) < 2, "final load-earlier page shifted the view"


def _check_the_csrf_callout_keeps_the_log_at_the_bottom(
    page: Page, thread_url: str
) -> None:
    """The callout for a refusal a retry cannot fix takes height from the
    thread log, which used to slide the newest messages out of view. A log that
    was scrolled to its bottom stays there.
    """
    page.goto(thread_url)
    expect(
        page.locator("#thread-log").get_by_text("Entry 65", exact=True),
        "CSRF callout: thread not loaded",
    ).to_be_visible()
    log = page.locator("#thread-log")
    log.evaluate("el => { el.scrollTop = el.scrollHeight; }")

    page.route("**/messages/*/send/", spoil_csrf_token)
    page.get_by_role("textbox").fill("Draft through a refusal")
    page.get_by_role("button", name="Send").click()
    expect(
        page.locator("[data-htmx-csrf-failure]"), "CSRF callout: not shown once"
    ).to_have_count(1)

    gap = log.evaluate("el => el.scrollHeight - el.clientHeight - el.scrollTop")
    assert gap < 2, "the callout pushed the newest messages out of view"
    page.unroute("**/messages/*/send/")
    page.get_by_role("textbox").fill("")


def _check_a_failed_send_keeps_the_readers_place(page: Page) -> None:
    """The line saying a send failed takes height from the thread log. A reader at
    the end stays there, and one who has scrolled up is not moved.

    The caller is on the long thread's page.
    """
    log = page.locator("#thread-log")
    failure = page.get_by_test_id("composer-failed")
    log.evaluate("el => { el.scrollTop = el.scrollHeight; }")
    height_before = log.evaluate("el => el.clientHeight")

    page.route("**/messages/*/send/", lambda route: route.abort())
    page.get_by_role("textbox").fill("Never arrives")
    page.get_by_role("button", name="Send").click()
    expect(failure.get_by_role("alert"), "failed send: no line").to_be_visible()
    assert log.evaluate("el => el.clientHeight") < height_before, (
        "failed send: the line took no height from the log"
    )
    page.wait_for_function(
        "() => { const el = document.querySelector('#thread-log');"
        " return el.scrollHeight - el.clientHeight - el.scrollTop < 2; }"
    )

    # The next request takes the line away, and its failure brings it back.
    page.unroute("**/messages/*/send/")
    held: list[Route] = []
    page.route("**/messages/*/send/", lambda route: held.append(route))
    with page.expect_request("**/messages/*/send/"):
        page.get_by_role("button", name="Send").click()
    expect(failure, "next send: line stayed").to_be_hidden()
    log.evaluate("el => { el.scrollTop = 200; }")
    held[0].abort()
    expect(failure, "second failed send: no line").to_be_visible()
    # Two frames: anything that follows the log's new height has run by then.
    page.evaluate(
        "() => new Promise(done =>"
        " requestAnimationFrame(() => requestAnimationFrame(done)))"
    )
    assert log.evaluate("el => el.scrollTop") == 200, (
        "failed send: moved a reader who had scrolled up"
    )
    page.unroute("**/messages/*/send/")
    page.get_by_role("textbox").fill("")


def _check_the_composer_stays_in_the_viewport(page: Page, thread_url: str) -> None:
    """The site footer and page spacing were once stacked on top of a
    viewport-tall pane, so the document scrolled and pushed the composer below
    the fold.
    """
    for viewport in COMPOSER_VIEWPORTS:
        width = viewport["width"]
        page.set_viewport_size(viewport)
        page.goto(thread_url)
        expect(
            page.locator("#thread-log").get_by_text("Entry 65", exact=True),
            f"composer at {width}px: thread not loaded",
        ).to_be_visible()
        send = page.get_by_role("button", name="Send")
        expect(send, f"Send not visible at {width}px").to_be_visible()
        hint_bottom = page.get_by_text("Ctrl+Enter").first.evaluate(
            "el => el.getBoundingClientRect().bottom"
        )
        send_bottom = send.evaluate("el => el.getBoundingClientRect().bottom")
        scroll_height = page.evaluate("document.documentElement.scrollHeight")
        assert max(hint_bottom, send_bottom) <= viewport["height"], (
            f"composer below the fold at {width}px"
        )
        assert scroll_height <= viewport["height"], (
            f"document taller than the viewport at {width}px"
        )


def test_a_long_thread_loads_earlier_messages_and_keeps_the_composer_in_view(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
    mock_site_context: Site,
    settings: SettingsWrapper,
) -> None:
    settings.MESSAGING_ENABLED = True
    settings.MESSAGING_POLICY = f"{__name__}.OpenPolicy"
    page = logged_in_page
    page.set_viewport_size(DESKTOP)
    kai = UserFactory(first_name="Kai", last_name="Ngata")
    conversation = ConversationFactory(between=(logged_in_user, kai))
    for number in range(1, 66):
        MessageFactory(
            conversation=conversation, sender=kai, body=f"Entry {number:02d}"
        )
    thread_url = reverse_url(
        live_server, "conversations:thread", kwargs={"pk": conversation.pk}
    )
    page.goto(thread_url)

    _check_loading_earlier_messages_keeps_the_readers_place(page)
    _check_a_failed_send_keeps_the_readers_place(page)
    _check_the_csrf_callout_keeps_the_log_at_the_bottom(page, thread_url)
    _check_the_composer_stays_in_the_viewport(page, thread_url)

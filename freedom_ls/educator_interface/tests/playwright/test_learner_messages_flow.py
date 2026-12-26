"""The educator's journey through a learner's Messages tab: reading colleagues'
conversations in place, and what a row does when its conversation cannot load."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Locator, Page, Route, expect
from pytest_django.fixtures import SettingsWrapper
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.comms.factories import ConversationFactory, MessageFactory
from freedom_ls.comms.models import Conversation
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory

from ..helpers import _viewed_entries
from .helpers import interface_url, named_failures

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_PAGE_SIZE = 20
_LONG = 30


class _Row:
    """One educator's row on the oversight list."""

    def __init__(self, page: Page, conversation: Conversation) -> None:
        self.region: Locator = page.locator(
            f"#other-educator-conversation-{conversation.pk}"
        )
        self.button: Locator = page.locator(
            f"button[aria-controls='other-educator-conversation-{conversation.pk}']"
        )
        item = page.locator("[data-panel='others'] li").filter(has=self.button)
        self.error: Locator = item.get_by_test_id("other-conversation-error")
        self.log: Locator = self.region.get_by_role("log")
        self.entries: Locator = self.log.locator("li[id^='msg-']")
        self.load_earlier: Locator = self.region.locator("[data-thread-older] button")
        self.url = re.compile(rf"view_conversation\?conversation={conversation.pk}")

    def expect_open(self) -> None:
        expect(self.button).to_have_attribute("aria-expanded", "true")
        expect(self.log).to_be_visible()
        expect(self.error).to_be_hidden()

    def expect_failed(self) -> None:
        expect(self.error).to_be_visible()
        expect(self.button).to_have_attribute("aria-expanded", "false")
        expect(self.button).not_to_have_attribute("aria-busy", "true")
        expect(self.region).to_be_empty()


def _check_two_conversations_open_together(
    page: Page, long_row: _Row, short_row: _Row
) -> None:
    long_row.button.click()
    long_row.expect_open()
    short_row.button.click()
    short_row.expect_open()
    long_row.expect_open()
    expect(long_row.entries).to_have_count(_PAGE_SIZE)
    expect(short_row.entries).to_have_count(1)


def _check_earlier_messages_fill_their_own_log(long_row: _Row, short_row: _Row) -> None:
    long_row.load_earlier.click()
    expect(long_row.entries).to_have_count(_LONG)
    expect(short_row.entries).to_have_count(1)


def _check_the_long_conversation_scrolls_inside_its_region(
    page: Page, long_row: _Row
) -> None:
    screen = page.viewport_size
    assert screen is not None
    box = long_row.region.bounding_box()
    assert box is not None
    assert box["height"] <= screen["height"] * 0.65 + 1, "the region is too tall"
    assert long_row.log.evaluate("el => el.scrollHeight > el.clientHeight"), (
        "the messages do not scroll"
    )


def _check_closing_discards_and_reopening_fetches_again(
    page: Page, long_row: _Row
) -> None:
    long_row.button.click()
    expect(long_row.button).to_have_attribute("aria-expanded", "false")
    expect(long_row.region).to_be_empty()

    held: list[Route] = []
    page.route(long_row.url, lambda route: held.append(route))
    long_row.button.click()
    expect(long_row.button).to_have_attribute("aria-busy", "true")
    expect(long_row.button).to_have_attribute("aria-disabled", "true")
    held[0].continue_()
    page.unroute(long_row.url)
    long_row.expect_open()
    expect(long_row.button).not_to_have_attribute("aria-busy", "true")
    expect(long_row.entries).to_have_count(_PAGE_SIZE)


def _check_a_failed_load_leaves_the_row_closed(page: Page, row: _Row) -> None:
    row.button.click()
    expect(row.region).to_be_empty()

    page.route(
        row.url,
        lambda route: route.fulfill(
            status=404,
            content_type="text/html",
            body="<div data-htmx-swap-error>Unavailable</div>",
        ),
    )
    with named_failures("a refusal"):
        row.button.click()
        row.expect_failed()
        expect(page.locator("#app-modal")).to_be_hidden()
    page.unroute(row.url)

    page.route(row.url, lambda route: route.abort())
    with named_failures("a network error"):
        row.button.click()
        row.expect_failed()
        expect(page.locator("#app-modal")).to_be_hidden()
    page.unroute(row.url)

    row.button.click()
    row.expect_open()


def _check_a_refused_send_keeps_the_draft(page: Page) -> None:
    """The educator has no conversation with the learner yet."""
    composer = page.locator("#composer")
    draft = composer.locator("#message-body")
    send_url = re.compile(re.escape(composer.get_attribute("hx-post") or "") + "$")
    # A marker that survives only while the document is not reloaded.
    page.evaluate("window.sameDocument = true")
    page.route(send_url, lambda route: route.fulfill(status=404))
    draft.fill("Kept through a refusal")

    composer.get_by_role("button", name="Send").click()

    expect(
        composer.get_by_test_id("request-error").filter(visible=True)
    ).to_have_attribute("data-variant", "missing")
    expect(draft).to_have_value("Kept through a refusal")
    assert page.evaluate("window.sameDocument === true"), "the page reloaded"
    page.unroute(send_url)


def test_an_admin_reads_colleagues_conversations_in_place(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: User,
    settings: SettingsWrapper,
) -> None:
    settings.MESSAGING_ENABLED = True
    settings.MESSAGE_PAGE_SIZE = _PAGE_SIZE
    page = educator_logged_in_page
    organisation = OrganisationFactory()
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    learner = LearnerFactory(organisation=organisation)
    conversations = []
    for message_count in (_LONG, 1):
        colleague = UserFactory(staff=True)
        assign_role(grantor, colleague, "organisation_admin", organisation)
        conversation = ConversationFactory(between=(colleague, learner.user))
        MessageFactory.create_batch(
            message_count, conversation=conversation, sender=colleague
        )
        conversations.append(conversation)

    page.goto(
        interface_url(
            live_server, organisation.slug, f"learners/{learner.pk}/__tabs/messages"
        )
    )
    long_row, short_row = (_Row(page, conversation) for conversation in conversations)

    with named_failures("opening two"):
        _check_two_conversations_open_together(page, long_row, short_row)
    with named_failures("loading earlier messages"):
        _check_earlier_messages_fill_their_own_log(long_row, short_row)
    with named_failures("scrolling"):
        _check_the_long_conversation_scrolls_inside_its_region(page, long_row)
    with named_failures("closing and reopening"):
        _check_closing_discards_and_reopening_fetches_again(page, long_row)
    with named_failures("failing to load"):
        _check_a_failed_load_leaves_the_row_closed(page, short_row)
    with named_failures("a refused send"):
        _check_a_refused_send_keeps_the_draft(page)

    # Two first opens, the reopening and the retry that succeeded.
    assert len(_viewed_entries()) == 4

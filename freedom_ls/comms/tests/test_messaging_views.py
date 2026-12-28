"""The thread page and the send endpoint."""

from __future__ import annotations

import json
import uuid
from datetime import timedelta
from typing import cast
from urllib.parse import quote

import pytest
from lxml import html

from django.conf import settings as django_settings
from django.db import connection
from django.db.models import Q
from django.template.loader import render_to_string
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.comms.factories import ConversationFactory, MessageFactory
from freedom_ls.comms.messaging import (
    NAME_NOT_GIVEN,
    THIS_PERSON,
    decode_cursor,
    encode_cursor,
    inbox_for,
    mark_conversation_read,
    refusal_alert_copy,
)
from freedom_ls.comms.messaging_policy import (
    MessagingDecision,
    MessagingPolicy,
    MessagingRefusal,
)
from freedom_ls.comms.messaging_views import (
    older_page_response,
    read_only_thread_context,
)
from freedom_ls.comms.models import Conversation, ConversationParticipant, Message
from freedom_ls.site_aware_models.models import _thread_locals
from freedom_ls.tests.factories import SiteFactory


class AllowPolicy(MessagingPolicy):
    def can_start(self, *, sender, recipient, site):
        return MessagingDecision.allow()

    def can_reply(self, *, sender, recipient, site, conversation):
        return MessagingDecision.allow()

    def recipients_for(self, *, sender, site):
        return User.objects.exclude(pk=sender.pk)


class ClosedPolicy(MessagingPolicy):
    def can_start(self, *, sender, recipient, site):
        return MessagingDecision.refuse(MessagingRefusal.CLOSED_BY_CONFIGURATION)

    def can_reply(self, *, sender, recipient, site, conversation):
        return MessagingDecision.refuse(MessagingRefusal.CLOSED_BY_CONFIGURATION)

    def recipients_for(self, *, sender, site):
        return User.objects.none()


class OnlyPolicy(AllowPolicy):
    """Allows messaging one chosen user: the class attribute ``only_pk``."""

    only_pk: int | None = None

    def can_start(self, *, sender, recipient, site):
        if recipient.pk != self.only_pk:
            return MessagingDecision.refuse(MessagingRefusal.NO_RELATIONSHIP)
        return MessagingDecision.allow()

    def recipients_for(self, *, sender, site):
        return User.objects.filter(pk=self.only_pk)


class OfferedButRefusedPolicy(AllowPolicy):
    """Offers everyone in the picker, then refuses the send itself."""

    def can_start(self, *, sender, recipient, site):
        return MessagingDecision.refuse(MessagingRefusal.CLOSED_BY_CONFIGURATION)


class StaffSenderPolicy(AllowPolicy):
    """Calls only a user whose first name is Staff messaging staff, and hides
    the email of anyone whose last name is Peer."""

    def is_messaging_staff(self, *, user, site):
        return user.first_name == "Staff"

    def email_condition(self, *, sender, site):
        return ~Q(last_name="Peer")


class ChosenEmailStaffPolicy(StaffSenderPolicy):
    """A staff sender who sees the email of the users in ``covered_pks``."""

    covered_pks: list[int] = []

    def email_condition(self, *, sender, site):
        return Q(pk__in=self.covered_pks)


class StaffOnlyPolicy(StaffSenderPolicy, OnlyPolicy):
    """A staff sender who may message the one chosen user."""


class FourCohortStaffPolicy(AllowPolicy):
    """Calls everyone staff and puts them in four cohorts."""

    def is_messaging_staff(self, *, user, site):
        return True

    def visible_cohort_names(self, *, viewer, other, site):
        return ["Alpha", "Bravo", "Charlie", "Delta"]


class TwoCohortPolicy(AllowPolicy):
    def visible_cohort_names(self, *, viewer, other, site):
        return ["Alpha", "Bravo"]


@pytest.fixture
def allow_policy(settings) -> None:
    settings.MESSAGING_POLICY = f"{__name__}.AllowPolicy"


@pytest.fixture
def closed_policy(settings) -> None:
    settings.MESSAGING_POLICY = f"{__name__}.ClosedPolicy"


@pytest.fixture
def offered_but_refused_policy(settings) -> None:
    settings.MESSAGING_POLICY = f"{__name__}.OfferedButRefusedPolicy"


@pytest.fixture
def no_relationship_policy(settings) -> None:
    settings.MESSAGING_POLICY = f"{__name__}.NoRelationshipReplyPolicy"


def name_of(user: User) -> str:
    return str(user.first_name or user.display_name)


def thread_url(conversation) -> str:
    return reverse("conversations:thread", kwargs={"pk": conversation.pk})


def send_url(conversation) -> str:
    return reverse("conversations:send", kwargs={"pk": conversation.pk})


@pytest.fixture
def pair(mock_site_context):
    user = UserFactory()
    other = UserFactory(first_name="Robin", last_name="Other")
    return user, other, ConversationFactory(between=(user, other))


HTMX = {"HTTP_HX_REQUEST": "true"}


@pytest.mark.django_db
class TestThreadAccess:
    def test_a_non_participant_gets_404(self, pair, logged_in_client) -> None:
        _, _, conversation = pair

        response = logged_in_client(UserFactory()).get(thread_url(conversation))

        assert response.status_code == 404

    def test_another_sites_conversation_gets_404(
        self, mock_site_context, logged_in_client
    ) -> None:
        user, other = UserFactory(), UserFactory()
        other_site = SiteFactory()
        saved = _thread_locals.request
        saved._cached_site = other_site
        conversation = ConversationFactory(between=(user, other), site=other_site)
        saved._cached_site = mock_site_context

        response = logged_in_client(user).get(thread_url(conversation))

        assert response.status_code == 404

    def test_thread_is_404_when_messaging_is_off(
        self, pair, logged_in_client, settings
    ) -> None:
        user, _, conversation = pair
        settings.MESSAGING_ENABLED = False

        response = logged_in_client(user).get(thread_url(conversation))

        assert response.status_code == 404

    def test_send_is_404_for_a_non_participant(self, pair, logged_in_client) -> None:
        _, _, conversation = pair

        response = logged_in_client(UserFactory()).post(
            send_url(conversation),
            {"body": "Hi", "client_key": str(uuid.uuid4())},
        )

        assert response.status_code == 404

    def test_send_is_404_when_messaging_is_off(
        self, pair, logged_in_client, settings
    ) -> None:
        user, _, conversation = pair
        settings.MESSAGING_ENABLED = False

        response = logged_in_client(user).post(
            send_url(conversation), {"body": "Hi", "client_key": str(uuid.uuid4())}
        )

        assert response.status_code == 404


@pytest.mark.django_db
class TestThreadPage:
    @pytest.mark.usefixtures("allow_policy")
    def test_an_open_thread_shows_the_log_composer_and_page_chrome(
        self, pair, logged_in_client, settings
    ) -> None:
        settings.MESSAGE_THREAD_POLL_SECONDS = 5
        user, other, conversation = pair
        other.first_name, other.last_name = "Kai", "Ngata"
        other.save()
        MessageFactory(conversation=conversation, sender=other, body="Earlier words")
        newest = MessageFactory(
            conversation=conversation, sender=other, body="Welcome aboard"
        )

        response = logged_in_client(user).get(thread_url(conversation))

        content = response.content.decode()
        tree = html.fromstring(content)
        poll_address = reverse(
            "conversations:thread_poll", kwargs={"pk": conversation.pk}
        )
        assert response.status_code == 200
        assert last_read_at(conversation, user) == newest.created_at

        log = tree.get_element_by_id("thread-log")
        assert log.get("role") == "log"
        assert log.get("aria-label") == "Messages with Kai Ngata"
        assert "Earlier words" in log.text_content()
        assert "Welcome aboard" in log.text_content()
        assert not older_control(tree).xpath(".//button")

        # Only a pane marked embedded drops its header and takes its container's
        # padding; a thread on its own page does neither.
        (pane,) = tree.xpath("//section[@x-data='conversationThread']")
        assert pane.xpath("./header//h1")
        assert "data-inset" not in log.attrib
        assert "data-inset" not in tree.get_element_by_id("composer").attrib

        (composer,) = tree.xpath("//form[@id='composer']")
        button = composer.xpath(".//button[@type='submit']")[0]
        label = tree.xpath("//label[@for='message-body']")[0]
        failed = composer.xpath(".//*[@x-show='failed']")[0]
        assert not tree.cssselect("[data-testid='thread-closed-note']")
        assert "Kai" in label.text_content()
        assert button.get("aria-label") == "Send"
        assert composer.get("hx-disabled-elt") == "find button[type=submit]"
        assert composer.get("hx-sync") == "#thread-log:replace"
        assert composer.get("hx-include") == "#thread-cursor"
        assert composer.get("data-max-length") == "2000"
        assert composer.get("data-counter-from") == "1800"
        assert composer.xpath(".//*[@aria-live='polite'][@x-show='showCounter']")
        assert failed.get("role") == "alert"
        assert failed.xpath(".//button[@*[name()='x-on:click']='retry']")
        assert tree.xpath("//input[@id='composer-draft']")[0].get("value") == "0"

        cursor_input = tree.xpath("//input[@id='thread-cursor']")[0]
        assert cursor_input.get("value") == encode_cursor(newest)
        assert cursor_input.get("name") == "after"
        poller = tree.xpath("//div[@x-data='refreshTimer'][.//span[@x-ref='target']]")[
            0
        ]
        assert poller.get("data-poll-seconds") == "5"
        target = poller.xpath(".//span[@x-ref='target']")[0]
        assert target.get("hx-get") == poll_address
        assert target.get("hx-target") == "#thread-log"
        assert target.get("hx-swap") == "beforeend"
        assert target.get("hx-sync") == "#thread-log:drop"
        assert target.get("hx-include") == (
            "#thread-cursor, #composer-state, #composer-draft"
        )
        assert tree.xpath("//*[@id='thread-status'][@role='status']")

        assert tree.xpath(f"//header/a[@href='{inbox_url()}'][@aria-label]")
        assert len(tree.xpath(f"//aside//a[@href='{start_url()}']")) == 1
        listing = tree.xpath("//*[@id='conversation-list']")[0]
        assert listing.xpath(".//*[@aria-current='true']")
        current = tree.xpath("//input[@id='inbox-current']")[0]
        assert current.get("name") == "current"
        assert current.get("value") == str(conversation.pk)
        assert "#inbox-current" in listing.get("hx-include")

    @pytest.mark.parametrize(
        ("body", "absent"),
        [
            ("<script>alert(1)</script>", "<script>alert(1)"),
            ('<img src=x onerror="boom()">', "<img src=x"),
        ],
    )
    def test_html_in_a_body_is_escaped(
        self, pair, logged_in_client, body, absent
    ) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other, body=body)

        content = logged_in_client(user).get(thread_url(conversation)).content.decode()

        assert absent not in content

    def test_a_javascript_url_is_not_linked(self, pair, logged_in_client) -> None:
        user, other, conversation = pair
        MessageFactory(
            conversation=conversation, sender=other, body="javascript:alert(1)"
        )

        response = logged_in_client(user).get(thread_url(conversation))

        entry = html.fromstring(response.content).get_element_by_id(
            f"msg-{Message.objects.get().pk}"
        )
        assert entry.xpath(".//a") == []

    def test_a_web_address_is_linked_with_nofollow(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        MessageFactory(
            conversation=conversation,
            sender=other,
            body="see https://example.com/a?b=1&c=2",
        )

        response = logged_in_client(user).get(thread_url(conversation))

        link = html.fromstring(response.content).xpath("//ol[@id='thread-log']//a")[0]
        assert link.get("href") == "https://example.com/a?b=1&c=2"
        assert link.get("rel") == "nofollow"

    def test_an_email_address_becomes_a_mailto_link(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        MessageFactory(
            conversation=conversation, sender=other, body="mail kai@example.com"
        )

        response = logged_in_client(user).get(thread_url(conversation))

        link = html.fromstring(response.content).xpath("//ol[@id='thread-log']//a")[0]
        assert link.get("href") == "mailto:kai@example.com"

    def test_newlines_become_line_breaks(self, pair, logged_in_client) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other, body="one\ntwo")

        response = logged_in_client(user).get(thread_url(conversation))

        assert (
            len(html.fromstring(response.content).xpath("//ol[@id='thread-log']//br"))
            == 1
        )

    @pytest.mark.parametrize("body", ["{{ 7*7 }}", "{% load static %}"])
    def test_template_syntax_in_a_body_renders_literally(
        self, pair, logged_in_client, body
    ) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other, body=body)

        content = logged_in_client(user).get(thread_url(conversation)).content.decode()

        assert body in content


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestSend:
    def test_a_send_without_a_cursor_returns_the_new_entry_and_thread_signals(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other)
        old_key = str(uuid.uuid4())

        response = logged_in_client(user).post(
            send_url(conversation), {"body": "Hello", "client_key": old_key}, **HTMX
        )

        tree = poll_tree(response)
        sent = Message.objects.get(sender=user)
        assert response.status_code == 200
        assert [li.get("id") for li in tree.xpath("//li")] == [f"msg-{sent.pk}"]
        assert tree.xpath(f"//li[@id='msg-{sent.pk}'][@data-own]")
        composer = tree.xpath("//form[@id='composer']")[0]
        assert composer.get("hx-swap-oob") == "outerHTML:#composer"
        new_key = composer.xpath(".//input[@name='client_key']")[0].get("value")
        assert new_key != old_key
        cursor_input = tree.xpath("//input[@id='thread-cursor']")[0]
        assert cursor_input.get("hx-swap-oob") == "outerHTML"
        assert cursor_input.get("value") == encode_cursor(sent)
        assert json.loads(response["HX-Trigger"]) == {"conversationChanged": {}}

    def test_a_plain_post_redirects_to_the_thread(self, pair, logged_in_client) -> None:
        user, _, conversation = pair

        response = logged_in_client(user).post(
            send_url(conversation), {"body": "Hello", "client_key": str(uuid.uuid4())}
        )

        assert response.status_code == 302
        assert response["Location"] == thread_url(conversation)

    def test_a_bad_client_key_is_400_and_stores_nothing(
        self, pair, logged_in_client
    ) -> None:
        user, _, conversation = pair
        data = {"body": "Hello", "client_key": "not-a-uuid"}  # pragma: allowlist secret

        response = logged_in_client(user).post(send_url(conversation), data, **HTMX)

        assert response.status_code == 400
        assert Message.objects.count() == 0

    def test_a_blank_body_returns_422_with_the_drafted_composer_retargeted(
        self, pair, logged_in_client
    ) -> None:
        user, _, conversation = pair
        key = str(uuid.uuid4())

        response = logged_in_client(user).post(
            send_url(conversation), {"body": "  ", "client_key": key}, **HTMX
        )

        composer = poll_tree(response).xpath("//form[@id='composer']")[0]
        assert response.status_code == 422
        assert response["HX-Retarget"] == "#composer"
        assert response["HX-Reswap"] == "outerHTML"
        assert composer.xpath(".//input[@id='composer-draft']")[0].get("value") == "1"
        assert (
            composer.xpath(".//input[@id='composer-state']")[0].get("value") == "open"
        )
        assert Message.objects.count() == 0

    def test_a_double_post_stores_one_message(self, pair, logged_in_client) -> None:
        user, _, conversation = pair
        client = logged_in_client(user)
        data = {"body": "Hello", "client_key": str(uuid.uuid4())}

        client.post(send_url(conversation), data, **HTMX)
        client.post(send_url(conversation), data, **HTMX)

        assert Message.objects.count() == 1


@pytest.mark.django_db
@pytest.mark.usefixtures("closed_policy")
class TestSendRefused:
    def test_a_refusal_returns_422_with_the_alert_draft_and_same_key(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        key = str(uuid.uuid4())

        response = logged_in_client(user).post(
            send_url(conversation), {"body": "Draft text", "client_key": key}, **HTMX
        )

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        composer = tree.xpath("//form[@id='composer']")[0]
        (alert,) = composer.xpath(".//*[@role='alert'][not(@x-show)]")
        assert response.status_code == 422
        assert response["HX-Retarget"] == "#composer"
        assert response["HX-Reswap"] == "outerHTML"
        assert composer.xpath(".//textarea")[0].text == "Draft text"
        assert composer.xpath(".//input[@name='client_key']")[0].get("value") == key
        assert name_of(other) in alert.text_content()
        assert not tree.xpath("//li")
        assert Message.objects.count() == 0

    def test_a_refused_send_without_javascript_keeps_the_form_draft_and_alert(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair

        response = logged_in_client(user).post(
            send_url(conversation),
            {"body": "Draft text", "client_key": str(uuid.uuid4())},
        )

        tree = html.fromstring(response.content)
        (composer,) = tree.cssselect("#composer")
        (alert,) = composer.xpath(".//*[@role='alert'][not(@x-show)]")
        assert response.status_code == 422
        assert composer.xpath(".//textarea")[0].text == "Draft text"
        assert name_of(other) in alert.text_content()
        assert not tree.cssselect("[data-testid='thread-closed-note']")


def inbox_url() -> str:
    return reverse("conversations:inbox")


def last_read_at(conversation, user):
    return ConversationParticipant.objects.get(
        conversation=conversation, user=user
    ).last_read_at


@pytest.mark.django_db
class TestInbox:
    def test_it_lists_the_users_conversations_newest_first(
        self, mock_site_context, logged_in_client
    ) -> None:
        user = UserFactory()
        older_other = UserFactory(first_name="Older", last_name="Person")
        newer_other = UserFactory(first_name="Newer", last_name="Person")
        MessageFactory(conversation=ConversationFactory(between=(user, older_other)))
        MessageFactory(conversation=ConversationFactory(between=(user, newer_other)))

        content = logged_in_client(user).get(inbox_url()).content.decode()

        assert content.index("Newer Person") < content.index("Older Person")

    def test_an_empty_inbox_omits_other_peoples_conversations_and_offers_to_start(
        self, mock_site_context, logged_in_client, allow_policy
    ) -> None:
        user, a, b = UserFactory(), UserFactory(), UserFactory()
        MessageFactory(
            conversation=ConversationFactory(between=(a, b)), body="Not for you"
        )

        response = logged_in_client(user).get(inbox_url())

        tree = html.fromstring(response.content)
        (empty,) = tree.cssselect("[data-testid='messages-inbox-empty']")
        assert not tree.cssselect("#conversation-list li")
        assert tree.xpath("//aside//h1")
        assert empty.get("data-variant") == "can-start"
        assert tree.xpath(f"//a[@href='{start_url()}']")

    def test_an_unread_row_keeps_its_marker_until_read_with_no_thread_selected(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        settings.MESSAGE_INBOX_POLL_SECONDS = 7
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        message = MessageFactory(conversation=conversation, sender=other)
        client = logged_in_client(user)

        unread = html.fromstring(client.get(inbox_url()).content)

        assert last_read_at(conversation, user) is None
        assert unread.cssselect("#conversation-list a[data-unread]")
        assert unread.cssselect("[data-testid='messages-thread-placeholder']")
        assert not unread.xpath("//*[@id='thread-log']")
        assert not unread.xpath("//*[@id='composer']")
        assert not unread.xpath("//*[@x-data='conversationThread']")
        assert not unread.xpath("//*[@aria-current]")
        poller = unread.xpath("//div[@x-data='refreshTimer']")[0]
        assert poller.get("data-poll-seconds") == "7"
        listing = poller.xpath(".//*[@id='conversation-list']")[0]
        assert listing.get("x-ref") == "target"
        assert listing.get("hx-get") == reverse("conversations:inbox_poll")
        assert "conversationChanged from:body" in listing.get("hx-trigger")
        assert listing.get("hx-target") == "this"
        assert listing.get("hx-swap") == "outerHTML"
        assert "#inbox-state" in listing.get("hx-include")
        state = unread.xpath("//input[@id='inbox-state']")[0]
        assert state.get("value") == inbox_state(client)
        assert state.get("name") == "state"

        mark_conversation_read(
            user=user, conversation=conversation, up_to=message.created_at
        )
        read = html.fromstring(client.get(inbox_url()).content)

        assert not read.cssselect("#conversation-list a[data-unread]")

    def test_a_row_holds_the_start_of_the_newest_message(
        self, mock_site_context, logged_in_client
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        MessageFactory(conversation=conversation, body="older words")
        MessageFactory(conversation=conversation, body="newest words")
        silent = ConversationFactory(between=(user, UserFactory()))

        response = logged_in_client(user).get(inbox_url())

        tree = html.fromstring(response.content)
        excerpts = {
            link.get("href"): [
                line.text_content().strip()
                for line in link.cssselect("[data-testid='last-message']")
            ]
            for link in tree.cssselect("#conversation-list a")
        }
        assert excerpts == {
            thread_url(conversation): ["newest words"],
            thread_url(silent): [],
        }

    def test_the_placeholder_follows_whether_there_are_conversations(
        self, mock_site_context, logged_in_client, allow_policy
    ) -> None:
        user = UserFactory()
        empty = logged_in_client(user).get(inbox_url()).content
        ConversationFactory(between=(user, UserFactory()))
        listed = logged_in_client(user).get(inbox_url()).content

        selector = "[data-testid='messages-thread-placeholder']"
        (before,) = html.fromstring(empty).cssselect(selector)
        (after,) = html.fromstring(listed).cssselect(selector)
        assert before.get("data-variant") == "no-conversations"
        assert after.get("data-variant") == "has-conversations"

    def test_it_is_404_when_messaging_is_off(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_ENABLED = False

        response = logged_in_client(UserFactory()).get(inbox_url())

        assert response.status_code == 404

    def test_an_anonymous_request_redirects_to_login_with_next_set_to_the_thread(
        self, client, pair
    ) -> None:
        _, _, conversation = pair

        response = client.get(thread_url(conversation))

        assert response.status_code == 302
        assert response["Location"] == (
            f"{django_settings.LOGIN_URL}?next={quote(thread_url(conversation))}"
        )

    def test_the_fragment_has_no_page_wrapper(
        self, mock_site_context, logged_in_client
    ) -> None:
        user = UserFactory()
        response = logged_in_client(user).get(inbox_url(), **HTMX)

        content = response.content.decode()
        assert 'id="conversation-list"' in content
        assert "<html" not in content

    def test_a_history_restore_gets_the_full_page(
        self, mock_site_context, logged_in_client
    ) -> None:
        response = logged_in_client(UserFactory()).get(
            inbox_url(), **HTMX, HTTP_HX_HISTORY_RESTORE_REQUEST="true"
        )

        assert "<html" in response.content.decode()

    @pytest.mark.usefixtures("allow_policy")
    def test_the_query_count_does_not_grow_with_the_rows(
        self, mock_site_context, logged_in_client, django_assert_max_num_queries
    ) -> None:
        user = UserFactory()
        for _ in range(8):
            MessageFactory(
                conversation=ConversationFactory(between=(user, UserFactory()))
            )
        client = logged_in_client(user)
        client.get(inbox_url())

        with django_assert_max_num_queries(15) as small:
            client.get(inbox_url())
        for _ in range(8):
            MessageFactory(
                conversation=ConversationFactory(between=(user, UserFactory()))
            )
        with django_assert_max_num_queries(len(small.captured_queries)):
            client.get(inbox_url())


@pytest.mark.django_db
class TestThreadMarksRead:
    def test_an_empty_thread_leaves_the_marker_alone(
        self, pair, logged_in_client
    ) -> None:
        user, _, conversation = pair

        logged_in_client(user).get(thread_url(conversation))

        assert last_read_at(conversation, user) is None

    def test_opening_an_unread_thread_asks_the_page_to_refresh_its_counts(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other)
        client = logged_in_client(user)

        first = html.fromstring(client.get(thread_url(conversation)).content)
        again = html.fromstring(client.get(thread_url(conversation)).content)

        assert first.xpath("//section[@data-just-read]")
        assert not again.xpath("//section[@data-just-read]")

    def test_a_message_landing_after_the_page_loaded_stays_unread(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other)
        logged_in_client(user).get(thread_url(conversation))

        MessageFactory(conversation=conversation, sender=other)

        assert inbox_for(user).get(pk=conversation.pk).is_unread is True


def unread_badge_url() -> str:
    return reverse("conversations:unread_badge")


@pytest.mark.django_db
class TestUnreadBadge:
    def test_it_shows_the_unread_count(self, pair, logged_in_client) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other)

        content = (
            logged_in_client(user).get(unread_badge_url(), **HTMX).content.decode()
        )

        assert "Messages, 1 unread" in content

    def test_it_says_none_unread_when_everything_is_read(
        self, pair, logged_in_client
    ) -> None:
        user, _, _ = pair

        content = (
            logged_in_client(user).get(unread_badge_url(), **HTMX).content.decode()
        )

        assert "Messages, none unread" in content
        assert "hidden" in content

    def test_it_caps_the_displayed_count(
        self, mock_site_context, logged_in_client
    ) -> None:
        user = UserFactory()
        for _ in range(100):
            other = UserFactory()
            MessageFactory(
                conversation=ConversationFactory(between=(user, other)), sender=other
            )

        content = (
            logged_in_client(user).get(unread_badge_url(), **HTMX).content.decode()
        )

        assert "99+" in content

    def test_it_is_404_when_messaging_is_off(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_ENABLED = False

        response = logged_in_client(UserFactory()).get(unread_badge_url(), **HTMX)

        assert response.status_code == 404


def recent_url() -> str:
    return reverse("conversations:recent")


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestRecentConversations:
    def test_it_lists_at_most_five_newest_first(
        self, mock_site_context, logged_in_client
    ) -> None:
        user = UserFactory()
        now = timezone.now()
        conversations = []
        for index in range(6):
            other = UserFactory()
            conversation = ConversationFactory(between=(user, other))
            message = MessageFactory(conversation=conversation, sender=other)
            Message.objects.filter(pk=message.pk).update(
                created_at=now - timedelta(minutes=10 - index)
            )
            Conversation.objects.filter(pk=conversation.pk).update(
                last_message_at=now - timedelta(minutes=10 - index)
            )
            conversations.append(conversation)

        response = logged_in_client(user).get(recent_url(), **HTMX)

        hrefs = [
            a.get("href") for a in html.fromstring(response.content).xpath("//li/a")
        ]
        assert hrefs == [thread_url(c) for c in reversed(conversations[1:])]

    def test_it_lists_only_the_viewers_conversation_with_its_unread_excerpt(
        self, pair, logged_in_client
    ) -> None:
        user, other, mine = pair
        MessageFactory(conversation=mine, sender=other, body="Earlier words")
        MessageFactory(conversation=mine, sender=other, body="Latest words")
        ConversationFactory(between=(UserFactory(), UserFactory()))

        response = logged_in_client(user).get(recent_url(), **HTMX)

        tree = html.fromstring(response.content)
        (row,) = tree.xpath("//li")
        (excerpt,) = tree.cssselect("[data-testid='messages-panel-excerpt']")
        prefix = row.xpath(".//span[contains(@class, 'sr-only')]")[0]
        assert [a.get("href") for a in tree.xpath("//li/a")] == [thread_url(mine)]
        assert row.xpath("./a[@data-unread]")
        assert prefix.text_content().strip() == "Unread."
        assert excerpt.text_content() == "Latest words"

    def test_a_read_row_has_no_unread_marker(self, pair, logged_in_client) -> None:
        user, other, conversation = pair
        message = MessageFactory(conversation=conversation, sender=other)
        mark_conversation_read(
            user=user, conversation=conversation, up_to=message.created_at
        )

        response = logged_in_client(user).get(recent_url(), **HTMX)

        (link,) = html.fromstring(response.content).xpath("//li/a")
        assert "data-unread" not in link.attrib

    def test_a_conversation_with_no_message_has_no_excerpt(
        self, pair, logged_in_client
    ) -> None:
        user, _, _ = pair

        tree = html.fromstring(logged_in_client(user).get(recent_url(), **HTMX).content)

        assert tree.xpath("//li")
        assert not tree.cssselect("[data-testid='messages-panel-excerpt']")

    def test_the_empty_state_offers_one_new_message_link_when_there_are_recipients(
        self, mock_site_context, logged_in_client
    ) -> None:
        UserFactory()

        content = (
            logged_in_client(UserFactory()).get(recent_url(), **HTMX).content.decode()
        )

        tree = html.fromstring(content)
        assert tree.cssselect("[data-testid='messages-panel-empty']")
        assert content.count(f'href="{start_url()}"') == 1

    @pytest.mark.usefixtures("closed_policy")
    def test_the_empty_state_has_no_new_message_without_recipients(
        self, mock_site_context, logged_in_client
    ) -> None:
        content = (
            logged_in_client(UserFactory()).get(recent_url(), **HTMX).content.decode()
        )

        tree = html.fromstring(content)
        assert tree.cssselect("[data-testid='messages-panel-empty']")
        assert start_url() not in content
        assert reverse("conversations:inbox") in content

    def test_it_is_404_when_messaging_is_off(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_ENABLED = False

        response = logged_in_client(UserFactory()).get(recent_url(), **HTMX)

        assert response.status_code == 404

    def test_the_query_count_does_not_grow_with_the_rows(
        self, mock_site_context, logged_in_client
    ) -> None:
        user = UserFactory()
        for _ in range(5):
            other = UserFactory()
            MessageFactory(
                conversation=ConversationFactory(between=(user, other)), sender=other
            )
        client = logged_in_client(user)
        client.get(recent_url(), **HTMX)

        with CaptureQueriesContext(connection) as five:
            client.get(recent_url(), **HTMX)
        other = UserFactory()
        extra = ConversationFactory(between=(user, other))
        MessageFactory(conversation=extra, sender=other)
        with CaptureQueriesContext(connection) as six:
            client.get(recent_url(), **HTMX)

        assert len(six) == len(five)


def start_url() -> str:
    return reverse("conversations:start")


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestStartPage:
    def test_without_a_recipient_it_is_the_messages_page_with_the_dialog_open(
        self, mock_site_context, logged_in_client
    ) -> None:
        user, other = UserFactory(), UserFactory(first_name="Kai")
        conversation = ConversationFactory(between=(user, other))

        response = logged_in_client(user).get(start_url())

        tree = html.fromstring(response.content)
        assert response.status_code == 200
        (row,) = tree.cssselect("#conversation-list a")
        assert row.get("href") == thread_url(conversation)
        assert row.get("aria-current") is None
        (dialog,) = tree.cssselect("dialog#app-modal[data-server-open]")
        assert dialog.cssselect("#recipient-q")
        assert dialog.cssselect("#recipient-results")
        assert not tree.xpath("//form[@id='composer']")
        assert tree.cssselect("[data-server-inert][inert] #conversation-list")
        # Without JavaScript the close controls lead back to the messages page,
        # and Enter in the search field submits this form.
        closers = dialog.cssselect("#app-modal-body a[aria-label='Close']")
        assert [a.get("href") for a in closers] == [inbox_url()]
        cancels = dialog.cssselect("[data-modal-footer] a")
        assert [a.get("href") for a in cancels] == [inbox_url()]
        (noscript_form,) = tree.xpath("//noscript/form[@id='recipient-search']")
        assert noscript_form.get("action") == start_url()

    def test_a_term_fills_the_field_and_narrows_the_results(
        self, mock_site_context, logged_in_client
    ) -> None:
        kai = UserFactory(first_name="Kai", last_name="Ngata")
        UserFactory(first_name="Ana", last_name="Smith")

        response = logged_in_client(UserFactory()).get(start_url(), {"q": "kai"})

        tree = html.fromstring(response.content)
        assert tree.get_element_by_id("recipient-q").get("value") == "kai"
        links = tree.cssselect("#recipient-results a")
        assert [a.get("href") for a in links] == [f"{start_url()}?recipient={kai.pk}"]

    def test_an_htmx_request_gets_the_dialog_alone(
        self, mock_site_context, logged_in_client
    ) -> None:
        UserFactory(first_name="Kai", last_name="Ngata")

        response = logged_in_client(UserFactory()).get(start_url(), **HTMX)

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        assert "<html" not in response.content.decode()
        assert not tree.cssselect("form")
        assert not tree.cssselect("dialog")
        assert tree.cssselect("#app-modal-title")
        (field,) = tree.cssselect("#recipient-q")
        assert field.get("hx-get") == search_url()
        assert field.get("hx-target") == "#recipient-results"
        assert field.get("hx-select") == "#recipient-results"
        assert field.get("hx-sync") == "this:replace"
        assert "delay:300ms" in field.get("hx-trigger")
        assert field.get("form") == "recipient-search"
        assert field.get("x-on:keydown.escape.prevent") == "requestClose"
        assert field.get("autofocus") is not None
        assert tree.xpath(".//label[@for='recipient-q']")
        # The close controls are buttons, which leave the page as it is.
        assert not tree.xpath(f".//a[@href='{inbox_url()}']")

    def test_a_history_restore_gets_the_whole_page(
        self, mock_site_context, logged_in_client
    ) -> None:
        response = logged_in_client(UserFactory()).get(
            start_url(), HTTP_HX_HISTORY_RESTORE_REQUEST="true", **HTMX
        )

        tree = html.fromstring(response.content)
        assert tree.cssselect("dialog#app-modal[data-server-open] #recipient-q")

    def test_choosing_someone_with_a_conversation_redirects_to_it(
        self, mock_site_context, logged_in_client
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))

        response = logged_in_client(user).get(start_url(), {"recipient": other.pk})

        assert response.status_code == 302
        assert response["Location"] == thread_url(conversation)

    def test_an_htmx_request_for_someone_with_a_conversation_loads_the_thread(
        self, mock_site_context, logged_in_client
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))

        response = logged_in_client(user).get(
            start_url(), {"recipient": other.pk}, **HTMX
        )

        assert response.status_code == 204
        assert response["HX-Redirect"] == thread_url(conversation)

    def test_a_recipient_outside_the_recipients_is_404(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        user, other, stranger = UserFactory(), UserFactory(), UserFactory()
        OnlyPolicy.only_pk = other.pk
        settings.MESSAGING_POLICY = f"{__name__}.OnlyPolicy"

        response = logged_in_client(user).get(start_url(), {"recipient": stranger.pk})

        assert response.status_code == 404

    def test_a_non_numeric_recipient_is_404(
        self, mock_site_context, logged_in_client
    ) -> None:
        response = logged_in_client(UserFactory()).get(start_url(), {"recipient": "x"})

        assert response.status_code == 404

    def test_the_page_is_404_when_messaging_is_off(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_ENABLED = False

        response = logged_in_client(UserFactory()).get(start_url())

        assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestStartSend:
    def post(self, client, other, **extra):
        data = {
            "recipient": other.pk,
            "body": "Hello there",
            "client_key": str(uuid.uuid4()),
        }
        return client.post(start_url(), data, **extra)

    def test_an_htmx_post_creates_the_conversation_and_answers_hx_redirect(
        self, mock_site_context, logged_in_client
    ) -> None:
        user, other = UserFactory(), UserFactory()

        response = self.post(logged_in_client(user), other, **HTMX)

        message = Message.objects.get()
        assert response.status_code == 204
        assert response["HX-Redirect"] == thread_url(message.conversation)
        assert message.sender == user
        assert message.body == "Hello there"

    def test_a_plain_post_redirects_to_the_thread(
        self, mock_site_context, logged_in_client
    ) -> None:
        user, other = UserFactory(), UserFactory()

        response = self.post(logged_in_client(user), other)

        assert response.status_code == 302
        assert response["Location"] == thread_url(Message.objects.get().conversation)

    def test_a_second_post_for_the_pair_reuses_the_conversation(
        self, mock_site_context, logged_in_client
    ) -> None:
        user, other = UserFactory(), UserFactory()
        client = logged_in_client(user)

        self.post(client, other, **HTMX)
        self.post(client, other, **HTMX)

        assert Conversation.objects.count() == 1
        assert Message.objects.count() == 2

    def test_a_bad_client_key_is_400_and_stores_nothing(
        self, mock_site_context, logged_in_client
    ) -> None:
        other = UserFactory()
        data = {
            "recipient": other.pk,
            "body": "Hi",
            "client_key": "nope",  # pragma: allowlist secret
        }

        response = logged_in_client(UserFactory()).post(start_url(), data, **HTMX)

        assert response.status_code == 400
        assert Message.objects.count() == 0

    def test_a_blank_body_returns_422_with_the_composer(
        self, mock_site_context, logged_in_client
    ) -> None:
        user, other = UserFactory(), UserFactory()
        data = {"recipient": other.pk, "body": " ", "client_key": str(uuid.uuid4())}

        response = logged_in_client(user).post(start_url(), data, **HTMX)

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        assert response.status_code == 422
        assert response["HX-Retarget"] == "#composer"
        assert response["HX-Reswap"] == "outerHTML"
        composer = tree.xpath("//form[@id='composer']")[0]
        assert composer.get("action") == start_url()
        assert composer.xpath(".//input[@name='recipient']")[0].get("value") == str(
            other.pk
        )
        assert composer.xpath(".//*[@role='alert'][not(@x-show)]")
        assert Conversation.objects.count() == 0

    def test_a_plain_post_to_an_unknown_recipient_is_404(
        self, mock_site_context, logged_in_client
    ) -> None:
        data = {"recipient": 999999, "body": "Hi", "client_key": str(uuid.uuid4())}

        response = logged_in_client(UserFactory()).post(start_url(), data)

        assert response.status_code == 404

    def test_a_post_is_404_when_messaging_is_off(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_ENABLED = False

        response = self.post(logged_in_client(UserFactory()), UserFactory(), **HTMX)

        assert response.status_code == 404


@pytest.mark.django_db
class TestStartRefused:
    def test_can_start_is_asked_again_and_a_refusal_returns_422_with_the_draft(
        self, mock_site_context, logged_in_client, offered_but_refused_policy
    ) -> None:
        user, other = UserFactory(), UserFactory()
        key = str(uuid.uuid4())
        data = {"recipient": other.pk, "body": "My draft", "client_key": key}

        response = logged_in_client(user).post(start_url(), data, **HTMX)

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        composer = tree.xpath("//form[@id='composer']")[0]
        assert response.status_code == 422
        assert response["HX-Retarget"] == "#composer"
        assert composer.xpath(".//textarea")[0].text == "My draft"
        assert composer.xpath(".//input[@name='client_key']")[0].get("value") == key
        assert composer.xpath(".//*[@role='alert'][not(@x-show)]")
        assert Message.objects.count() == 0

    def test_a_stranger_is_refused_exactly_like_a_user_who_does_not_exist(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        user, other = UserFactory(), UserFactory()
        stranger = UserFactory(first_name="Sam", last_name="Stranger")
        OnlyPolicy.only_pk = other.pk
        settings.MESSAGING_POLICY = f"{__name__}.OnlyPolicy"
        client = logged_in_client(user)

        def post(pk: int):
            data = {"recipient": pk, "body": "Hi", "client_key": str(uuid.uuid4())}
            return client.post(start_url(), data, **HTMX)

        refused, absent = post(stranger.pk), post(999999)

        tree = html.fromstring(f"<div>{refused.content.decode()}</div>")
        assert refused.status_code == absent.status_code == 422
        assert refused.content == absent.content
        assert refused["HX-Retarget"] == "#composer-error"
        assert refused["HX-Reswap"] == "outerHTML"
        assert tree.xpath("//*[@id='composer-error']//*[@role='alert'][not(@x-show)]")
        assert not tree.xpath("//textarea")
        assert name_of(stranger) not in refused.content.decode()
        assert Message.objects.count() == 0


def selected_url(recipient: User) -> str:
    return f"{start_url()}?recipient={recipient.pk}"


def start_poll_url(recipient_pk: int, *, after: str = "") -> str:
    base = reverse("conversations:start_poll")
    return f"{base}?recipient={recipient_pk}&after={quote(after)}&composer=open&draft=0"


def list_links(response) -> list[tuple[str | None, str | None]]:
    """Each conversation list row as its address and ``aria-current``."""
    tree = html.fromstring(response.content)
    return [
        (link.get("href"), link.get("aria-current"))
        for link in tree.cssselect("#conversation-list a")
    ]


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestSelectedRecipient:
    """A chosen person the viewer has no conversation with yet."""

    def test_the_page_shows_them_as_an_empty_conversation(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.TwoCohortPolicy"
        user = UserFactory()
        other = UserFactory(first_name="Kai", last_name="Ngata")
        earlier = ConversationFactory(between=(user, UserFactory()))
        MessageFactory(conversation=earlier)

        response = logged_in_client(user).get(selected_url(other))

        tree = html.fromstring(response.content)
        assert response.status_code == 200
        assert list_links(response) == [
            (selected_url(other), "true"),
            (thread_url(earlier), None),
        ]
        row = tree.cssselect("#conversation-list a")[0]
        assert not row.cssselect("time, [data-testid='last-message']")
        assert row.get("data-unread") is None
        assert tree.xpath("//header//h1[normalize-space()='Kai Ngata']")
        assert len(tree.cssselect("[data-testid='cohort-chip']")) == 2
        (back,) = tree.cssselect("header a[aria-label='Back to messages']")
        assert back.get("href") == inbox_url()
        (only,) = tree.cssselect("#thread-log li")
        assert only.get("data-testid") == "thread-no-messages"
        (poller,) = tree.cssselect("[hx-target='#thread-log'][hx-trigger='refresh']")
        assert poller.get("hx-get") == (
            f"{reverse('conversations:start_poll')}?recipient={other.pk}"
        )
        composer = tree.get_element_by_id("composer")
        assert composer.get("action") == start_url()
        assert composer.xpath(".//input[@name='recipient']")[0].get("value") == str(
            other.pk
        )
        assert tree.get_element_by_id("inbox-recipient").get("value") == str(other.pk)
        assert Conversation.objects.count() == 1

    def test_the_list_is_drawn_for_them_alone(
        self, mock_site_context, logged_in_client
    ) -> None:
        other = UserFactory()

        response = logged_in_client(UserFactory()).get(selected_url(other))

        assert list_links(response) == [(selected_url(other), "true")]
        assert not html.fromstring(response.content).cssselect(
            "[data-testid='messages-inbox-empty']"
        )

    @pytest.mark.parametrize(
        ("policy", "draft"),
        [("OfferedButRefusedPolicy", "My draft"), ("AllowPolicy", "   ")],
    )
    def test_a_refused_send_without_htmx_keeps_the_page_and_the_draft(
        self, mock_site_context, logged_in_client, settings, policy, draft
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.{policy}"
        other = UserFactory()
        data = {"recipient": other.pk, "body": draft, "client_key": str(uuid.uuid4())}

        response = logged_in_client(UserFactory()).post(start_url(), data)

        tree = html.fromstring(response.content)
        assert response.status_code == 422
        assert list_links(response) == [(selected_url(other), "true")]
        assert tree.cssselect("#thread-log [data-testid='thread-no-messages']")
        assert tree.get_element_by_id("message-body").text == draft
        assert tree.xpath("//*[@id='composer-error']//*[@role='alert'][not(@x-show)]")
        assert Conversation.objects.count() == 0
        assert Message.objects.count() == 0

    def test_the_list_refresh_keeps_their_row(
        self, mock_site_context, logged_in_client
    ) -> None:
        other = UserFactory()

        response = logged_in_client(UserFactory()).get(
            inbox_poll_url(state="stale", recipient=other.pk)
        )

        assert list_links(response) == [(selected_url(other), "true")]

    def test_the_list_refresh_shows_them_once_after_they_write_first(
        self, pair, logged_in_client, settings
    ) -> None:
        # The viewer may no longer start a conversation with them.
        settings.MESSAGING_POLICY = f"{__name__}.ClosedPolicy"
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other)

        response = logged_in_client(user).get(
            inbox_poll_url(state="stale", recipient=other.pk)
        )

        assert list_links(response) == [(thread_url(conversation), "true")]

    def test_a_send_after_they_wrote_first_lands_in_their_conversation(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other)
        data = {"recipient": other.pk, "body": "Hi", "client_key": str(uuid.uuid4())}

        response = logged_in_client(user).post(start_url(), data, **HTMX)

        assert response["HX-Redirect"] == thread_url(conversation)
        assert Message.objects.get(sender=user).conversation == conversation

    def test_the_list_refresh_never_names_someone_not_offered(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        stranger = UserFactory(first_name="Zelda", last_name="Unoffered")
        OnlyPolicy.only_pk = UserFactory().pk
        settings.MESSAGING_POLICY = f"{__name__}.OnlyPolicy"

        response = logged_in_client(UserFactory()).get(
            inbox_poll_url(state="stale", recipient=stranger.pk)
        )

        assert response.status_code == 200
        assert list_links(response) == []
        assert "Zelda" not in response.content.decode()

    @pytest.mark.parametrize("raw", ["", "x"])
    def test_the_list_refresh_without_a_usable_recipient_selects_nobody(
        self, pair, logged_in_client, raw
    ) -> None:
        user, _, conversation = pair

        response = logged_in_client(user).get(
            inbox_poll_url(state="stale", recipient=raw)
        )

        assert list_links(response) == [(thread_url(conversation), None)]

    def test_the_poll_says_nothing_while_there_is_no_conversation(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        offered, stranger = UserFactory(), UserFactory()
        OnlyPolicy.only_pk = offered.pk
        settings.MESSAGING_POLICY = f"{__name__}.OnlyPolicy"
        client = logged_in_client(UserFactory())

        responses = [
            client.get(start_poll_url(pk), **HTMX)
            for pk in (offered.pk, stranger.pk, 999999)
        ]

        assert [(r.status_code, r.content) for r in responses] == [(204, b"")] * 3
        assert Conversation.objects.count() == 0

    def test_the_poll_brings_their_first_message_and_marks_it_read(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        message = MessageFactory(conversation=conversation, sender=other)

        response = logged_in_client(user).get(start_poll_url(other.pk), **HTMX)

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        assert response.status_code == 200
        assert tree.get_element_by_id(f"msg-{message.pk}") is not None
        assert tree.get_element_by_id("thread-cursor").get("value") == encode_cursor(
            message
        )
        assert tree.get_element_by_id("thread-status").text_content()
        assert "conversationChanged" in response["HX-Trigger"]
        assert not tree.cssselect("#composer")
        assert last_read_at(conversation, user) == message.created_at

    def test_the_poll_is_204_once_the_page_holds_their_message(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        message = MessageFactory(conversation=conversation, sender=other)

        response = logged_in_client(user).get(
            start_poll_url(other.pk, after=encode_cursor(message)), **HTMX
        )

        assert response.status_code == 204

    def test_the_typed_search_stays_out_of_every_address(
        self, mock_site_context, logged_in_client
    ) -> None:
        other = UserFactory(first_name="Kai")
        client = logged_in_client(UserFactory())

        response = client.get(start_url(), {"recipient": other.pk, "q": "kai"})

        tree = html.fromstring(response.content)
        button = tree.get_element_by_id("new-message-button")
        assert [button.get("href"), button.get("hx-get")] == [start_url()] * 2
        (back,) = tree.cssselect("header a[aria-label='Back to messages']")
        assert back.get("href") == inbox_url()


@pytest.mark.django_db
class TestMessagesPageNewMessage:
    def test_the_list_pane_holds_the_one_button_that_opens_the_dialog(
        self, mock_site_context, logged_in_client, allow_policy
    ) -> None:
        UserFactory()

        response = logged_in_client(UserFactory()).get(inbox_url())

        tree = html.fromstring(response.content)
        (button,) = tree.xpath(f"//main//a[@href='{start_url()}']")
        assert tree.xpath("//aside//a[@id='new-message-button']") == [button]
        assert button.get("hx-get") == start_url()
        assert button.get("hx-target") == "#app-modal-body"
        assert button.get("hx-swap") == "innerHTML"
        assert button.get("hx-push-url") is None
        assert button.get("aria-haspopup") == "dialog"
        assert tree.cssselect("dialog#app-modal:not([open])")
        assert not tree.cssselect("[data-server-inert]")

    def test_without_recipients_the_empty_inbox_offers_replies_only(
        self, mock_site_context, logged_in_client, closed_policy
    ) -> None:
        response = logged_in_client(UserFactory()).get(inbox_url())

        tree = html.fromstring(response.content)
        (empty,) = tree.cssselect("[data-testid='messages-inbox-empty']")
        assert not tree.xpath(f"//main//a[@href='{start_url()}']")
        assert empty.get("data-variant") == "reply-only"


def search_url() -> str:
    return reverse("conversations:recipient_search")


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestRecipientPicker:
    def test_a_search_returns_the_grouped_results_fragment(
        self, mock_site_context, logged_in_client
    ) -> None:
        kai = UserFactory(
            first_name="Kai", last_name="Ngata", email="kai-private@example.com"
        )

        response = logged_in_client(UserFactory()).get(search_url(), {"q": "kai"})

        content = response.content.decode()
        tree = html.fromstring(content)
        link = tree.xpath("//a[contains(normalize-space(.), 'Kai Ngata')]")[0]
        status = tree.xpath("//*[@role='status']")[0]
        assert "<html" not in content
        assert content.lstrip().startswith("<div")
        assert 'id="recipient-results"' in content
        assert tree.xpath("//*[@role='group']")
        assert link.get("href") == f"{start_url()}?recipient={kai.pk}"
        assert link.get("hx-get") is None
        assert "kai-private@example.com" not in content
        assert status.get("aria-live") == "polite"
        assert status.text_content().strip() == "1 person found"
        assert _picture_sources(response) == []
        assert 'src="None"' not in content

    def test_a_staff_sender_finds_a_person_by_part_of_their_email(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.StaffSenderPolicy"
        kai = UserFactory(first_name="Kai", email="zq-private@example.com")
        client = logged_in_client(UserFactory(first_name="Staff"))

        response = client.get(search_url(), {"q": "zq-priv"})

        tree = html.fromstring(response.content)
        [link] = tree.cssselect("#recipient-results a")
        assert link.get("href") == f"{start_url()}?recipient={kai.pk}"
        assert "zq-private@example.com" in link.text_content()

    def test_a_staff_sender_is_shown_no_email_the_policy_withholds(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.StaffSenderPolicy"
        UserFactory(first_name="Kai", last_name="Peer", email="zq-peer@example.com")
        UserFactory(first_name="Kai", last_name="Seen", email="zq-seen@example.com")
        client = logged_in_client(UserFactory(first_name="Staff"))

        response = client.get(search_url(), {"q": "kai"})

        content = response.content.decode()
        assert len(html.fromstring(content).cssselect("#recipient-results a")) == 2
        assert "zq-seen@example.com" in content
        assert "zq-peer@example.com" not in content

    @pytest.mark.parametrize("extra", [{}, {"include_email": "1"}])
    def test_another_sender_finds_nobody_by_email(
        self, mock_site_context, logged_in_client, settings, extra
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.StaffSenderPolicy"
        UserFactory(first_name="Kai", email="zq-private@example.com")
        client = logged_in_client(UserFactory(first_name="Other"))

        response = client.get(search_url(), {"q": "zq-priv", **extra})

        tree = html.fromstring(response.content)
        assert tree.cssselect("[data-testid='recipient-search-empty']")
        assert "zq-private@example.com" not in response.content.decode()

    def test_another_sender_is_shown_no_email_for_a_name_match(
        self, mock_site_context, logged_in_client
    ) -> None:
        UserFactory(first_name="Kai", email="zq-private@example.com")

        response = logged_in_client(UserFactory()).get(
            start_url(), {"q": "kai", "include_email": "1"}
        )

        tree = html.fromstring(response.content)
        assert tree.cssselect("#recipient-results a")
        assert "zq-private@example.com" not in response.content.decode()

    @pytest.mark.parametrize("url_of", [start_url, search_url])
    def test_another_sender_is_shown_no_address_for_a_nameless_person(
        self, mock_site_context, logged_in_client, settings, url_of
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.StaffSenderPolicy"
        nameless = UserFactory(first_name="", last_name="", email="zq@example.com")
        client = logged_in_client(UserFactory(first_name="Other"))

        response = client.get(url_of(), **HTMX)

        assert nameless.email not in response.content.decode()
        (link,) = html.fromstring(response.content).cssselect("#recipient-results a")
        assert link.get("href") == f"{start_url()}?recipient={nameless.pk}"
        (circle,) = link.cssselect("[aria-hidden='true']")
        assert circle.text_content().strip() == "?"

    def test_a_staff_sender_sees_a_nameless_person_by_a_covered_address_only(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        covered = UserFactory(first_name="", last_name="", email="zq-a@example.com")
        named = UserFactory(first_name="Kai", email="zq-b@example.com")
        withheld = UserFactory(first_name="", last_name="", email="zq-c@example.com")
        ChosenEmailStaffPolicy.covered_pks = [covered.pk, named.pk]
        settings.MESSAGING_POLICY = f"{__name__}.ChosenEmailStaffPolicy"
        client = logged_in_client(UserFactory(first_name="Staff"))

        response = client.get(search_url())

        links = {
            link.get("href"): link.text_content()
            for link in html.fromstring(response.content).cssselect(
                "#recipient-results a"
            )
        }
        assert links[f"{start_url()}?recipient={covered.pk}"].count(covered.email) == 1
        assert named.email in links[f"{start_url()}?recipient={named.pk}"]
        assert withheld.email not in response.content.decode()

    def test_an_email_never_finds_someone_outside_the_recipients(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        allowed = UserFactory(email="zq-allowed@example.com")
        UserFactory(email="zq-refused@example.com")
        StaffOnlyPolicy.only_pk = allowed.pk
        settings.MESSAGING_POLICY = f"{__name__}.StaffOnlyPolicy"
        client = logged_in_client(UserFactory(first_name="Staff"))

        response = client.get(search_url(), {"q": "zq-"})

        content = response.content.decode()
        assert "zq-allowed@example.com" in content
        assert "zq-refused@example.com" not in content

    def test_no_match_says_so_with_the_term(
        self, mock_site_context, logged_in_client
    ) -> None:
        response = logged_in_client(UserFactory()).get(search_url(), {"q": "zzzz"})

        (empty,) = html.fromstring(response.content).cssselect(
            "[data-testid='recipient-search-empty']"
        )
        assert empty.get("data-variant") == "no-match"
        assert "zzzz" in empty.text_content()

    def test_nobody_to_offer_without_a_term_quotes_no_term(
        self, mock_site_context, logged_in_client
    ) -> None:
        response = logged_in_client(UserFactory()).get(search_url())

        (empty,) = html.fromstring(response.content).cssselect(
            "[data-testid='recipient-search-empty']"
        )
        assert empty.get("data-variant") == "no-recipients"

    def test_a_long_list_is_listed_to_the_cap_with_the_note(
        self, mock_site_context, logged_in_client
    ) -> None:
        UserFactory.create_batch(25)

        response = logged_in_client(UserFactory()).get(search_url())

        tree = html.fromstring(response.content)
        assert "20 people found" in response.content.decode()
        assert tree.cssselect("[data-testid='recipient-search-truncated']")
        assert response.context["search"].needs_term is False

    def test_truncated_results_say_to_keep_typing(
        self, mock_site_context, logged_in_client
    ) -> None:
        UserFactory.create_batch(21, first_name="Match")

        response = logged_in_client(UserFactory()).get(search_url(), {"q": "match"})

        tree = html.fromstring(response.content)
        assert tree.cssselect("[data-testid='recipient-search-truncated']")

    def test_the_search_is_404_when_messaging_is_off(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_ENABLED = False

        response = logged_in_client(UserFactory()).get(search_url())

        assert response.status_code == 404

    def test_the_search_never_offers_someone_outside_the_recipients(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        user, other = UserFactory(), UserFactory(first_name="Kai", last_name="Allowed")
        UserFactory(first_name="Kai", last_name="Refused")
        OnlyPolicy.only_pk = other.pk
        settings.MESSAGING_POLICY = f"{__name__}.OnlyPolicy"

        response = logged_in_client(user).get(search_url(), {"q": "kai"})

        content = response.content.decode()
        assert "Kai Allowed" in content
        assert "Refused" not in content

    def test_an_empty_term_never_offers_someone_outside_the_recipients(
        self, mock_site_context, logged_in_client, settings
    ) -> None:
        user, other = UserFactory(), UserFactory(first_name="Kai", last_name="Allowed")
        UserFactory(first_name="Kai", last_name="Refused")
        OnlyPolicy.only_pk = other.pk
        settings.MESSAGING_POLICY = f"{__name__}.OnlyPolicy"

        response = logged_in_client(user).get(search_url())

        content = response.content.decode()
        assert "Kai Allowed" in content
        assert "Refused" not in content


@pytest.mark.django_db
@pytest.mark.usefixtures("closed_policy")
class TestClosedThread:
    def test_the_note_replaces_the_composer(self, pair, logged_in_client) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other, body="Earlier")

        response = logged_in_client(user).get(thread_url(conversation))

        tree = html.fromstring(response.content)
        note = tree.xpath("//*[@id='composer']")[0]
        state = tree.xpath("//input[@id='composer-state']")[0]
        assert not tree.xpath("//form[@id='composer']")
        assert not tree.xpath("//textarea")
        assert note.get("role") == "status"
        assert note.get("data-testid") == "thread-closed-note"
        assert note.get("data-refusal") == "closed_by_configuration"
        assert name_of(other) in note.text_content()
        assert "Earlier" in response.content.decode()
        assert state.get("value") == "closed"
        assert state.get("name") == "composer"
        assert tree.xpath("//input[@id='composer-draft']")[0].get("value") == "0"

    def test_the_inbox_row_is_tagged_read_only_and_keeps_its_state(
        self, mock_site_context, logged_in_client
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        MessageFactory(conversation=conversation, sender=other)

        response = logged_in_client(user).get(inbox_url())

        tree = html.fromstring(response.content)
        row = tree.xpath(f"//li[.//a[@href='{thread_url(conversation)}']]")[0]
        assert row.cssselect("[data-testid='conversation-read-only']")
        assert row.cssselect("a[data-unread]")


@pytest.mark.django_db
@pytest.mark.usefixtures("no_relationship_policy")
class TestClosedThreadNoRelationship:
    def test_a_no_relationship_refusal_uses_its_own_body(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair

        response = logged_in_client(user).get(thread_url(conversation))

        note = html.fromstring(response.content).get_element_by_id("composer")
        assert note.get("data-refusal") == "no_relationship"
        assert name_of(other) in note.text_content()


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestOpenThread:
    def test_an_open_inbox_row_links_to_its_thread_without_a_read_only_tag(
        self, pair, logged_in_client
    ) -> None:
        user, _, conversation = pair

        response = logged_in_client(user).get(inbox_url())

        tree = html.fromstring(response.content)
        assert tree.xpath(f"//li//a[@href='{thread_url(conversation)}']")
        assert not tree.cssselect("[data-testid='conversation-read-only']")


class NoRelationshipReplyPolicy(AllowPolicy):
    def can_reply(self, *, sender, recipient, site, conversation):
        return MessagingDecision.refuse(MessagingRefusal.NO_RELATIONSHIP)


class ExplodingPolicy(AllowPolicy):
    def can_reply(self, *, sender, recipient, site, conversation):
        raise AssertionError("the policy must not be asked about a deleted user")


@pytest.mark.django_db
class TestDeletedParticipantViews:
    @pytest.fixture(autouse=True)
    def _exploding_policy(self, settings) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.ExplodingPolicy"

    def test_the_thread_renders_with_the_generic_closed_note(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other, body="Bye")
        other.delete()

        response = logged_in_client(user).get(thread_url(conversation))

        tree = html.fromstring(response.content)
        note = tree.get_element_by_id("composer")
        assert response.status_code == 200
        assert response.context["decision"].reason == MessagingRefusal.INACTIVE_USER
        assert note.get("data-testid") == "thread-closed-note"
        assert "data-refusal" not in note.attrib
        assert tree.cssselect("[data-testid='thread-deleted-participant']")
        assert tree.cssselect("[data-testid='message-deleted-sender']")
        assert "Bye" in response.content.decode()
        assert not tree.xpath("//textarea")

    def test_a_send_shows_the_deleted_variant_and_stores_nothing(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        other.delete()

        response = logged_in_client(user).post(
            send_url(conversation),
            {"body": "Hello?", "client_key": str(uuid.uuid4())},
            **HTMX,
        )

        assert response.status_code == 422
        assert response.context["composer"]["alert"] == refusal_alert_copy(
            MessagingRefusal.INACTIVE_USER, None
        )
        assert Message.objects.count() == 0

    def test_the_survivors_inbox_keeps_the_unread_state(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other)
        other.delete()

        row = html.fromstring(logged_in_client(user).get(inbox_url()).content).xpath(
            f"//li[.//a[@href='{thread_url(conversation)}']]"
        )[0]

        assert row.cssselect("[data-testid='conversation-deleted-participant']")
        assert row.cssselect("a[data-unread]")
        assert row.cssselect("[data-testid='conversation-read-only']")


HEADER_CHIPS = "[data-testid='staff-chip'], [data-testid='cohort-chip']"


@pytest.mark.django_db
class TestHeaderChips:
    def test_the_staff_chip_leads_two_cohorts_and_the_rest_wait_behind_a_button(
        self, pair, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.FourCohortStaffPolicy"
        user, _, conversation = pair

        response = logged_in_client(user).get(thread_url(conversation))

        tree = html.fromstring(response.content)
        chips = tree.cssselect(HEADER_CHIPS)
        shown = [
            chip.get("data-testid") for chip in chips if "x-cloak" not in chip.attrib
        ]
        assert shown == ["staff-chip", "cohort-chip", "cohort-chip"]
        assert len(chips) == 5
        [button] = tree.cssselect("button[data-more-count]")
        assert button.get("data-more-count") == "2"
        assert button.get("type") == "button"
        assert button.get("aria-label")

    def test_two_cohorts_need_no_button(self, pair, logged_in_client, settings) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.TwoCohortPolicy"
        user, _, conversation = pair

        response = logged_in_client(user).get(thread_url(conversation))

        tree = html.fromstring(response.content)
        assert len(tree.cssselect("[data-testid='cohort-chip']")) == 2
        assert not tree.cssselect("[data-testid='staff-chip']")
        assert not tree.cssselect("button[data-more-count]")

    def test_a_deleted_user_has_no_chips(
        self, pair, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.FourCohortStaffPolicy"
        user, other, conversation = pair
        other.delete()

        response = logged_in_client(user).get(thread_url(conversation))

        tree = html.fromstring(response.content)
        assert tree.cssselect("[data-testid='thread-deleted-participant']")
        assert not tree.cssselect(HEADER_CHIPS)

    def test_a_refused_send_without_htmx_keeps_the_chips(
        self, pair, logged_in_client, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.FourCohortStaffPolicy"
        user, _, conversation = pair

        response = logged_in_client(user).post(
            send_url(conversation), {"body": " ", "client_key": str(uuid.uuid4())}
        )

        assert response.status_code == 422
        tree = html.fromstring(response.content)
        assert tree.cssselect("[data-testid='staff-chip']")


def older_url(conversation, cursor: str) -> str:
    base = reverse("conversations:thread_older", kwargs={"pk": conversation.pk})
    return f"{base}?before={quote(cursor)}"


def stamped_message(conversation, sender, at, body="x") -> Message:
    message = MessageFactory(conversation=conversation, sender=sender, body=body)
    Message.objects.filter(pk=message.pk).update(created_at=at)
    return cast("Message", Message.objects.get(pk=message.pk))


def older_control(tree):
    return tree.xpath("//div[@id='thread-older']")[0]


@pytest.mark.django_db
class TestEarlierMessages:
    @pytest.fixture
    def long_thread(self, pair, settings):
        settings.MESSAGE_PAGE_SIZE = 3
        user, other, conversation = pair
        base = timezone.now() - timedelta(days=3)
        messages = [
            stamped_message(conversation, other, base + timedelta(minutes=i), f"m{i}")
            for i in range(7)
        ]
        return user, conversation, messages

    def test_the_thread_shows_the_control_when_older_messages_exist(
        self, long_thread, logged_in_client
    ) -> None:
        user, conversation, messages = long_thread

        response = logged_in_client(user).get(thread_url(conversation))

        tree = html.fromstring(response.content)
        button = older_control(tree).xpath(".//button")[0]
        assert button.get("hx-target") == "#thread-log"
        assert button.get("hx-swap") == "afterbegin"
        assert quote(encode_cursor(messages[4])) in button.get("hx-get")
        assert not tree.xpath("//ol[@id='thread-log']//*[@id='thread-older']")

    def test_a_page_returns_the_page_size_with_the_next_control(
        self, long_thread, logged_in_client
    ) -> None:
        user, conversation, messages = long_thread
        cursor = encode_cursor(messages[4])
        # The offset's "+" has to survive the query string.
        assert "+00:00" in cursor

        response = logged_in_client(user).get(older_url(conversation, cursor), **HTMX)

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        ids = [li.get("id") for li in tree.xpath("./li[not(@hx-swap-oob)]")]
        assert response.status_code == 200
        assert ids == [f"msg-{m.pk}" for m in messages[1:4]]
        control = tree.xpath("./div[@id='thread-older']")[0]
        assert control.get("hx-swap-oob") == "outerHTML"
        assert quote(encode_cursor(messages[1])) in control.xpath(".//button")[0].get(
            "hx-get"
        )

    def test_an_exactly_full_last_page_returns_an_empty_control(
        self, long_thread, logged_in_client
    ) -> None:
        user, conversation, messages = long_thread

        response = logged_in_client(user).get(
            older_url(conversation, encode_cursor(messages[3])), **HTMX
        )

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        assert len(tree.xpath("./li[not(@hx-swap-oob)]")) == 3
        control = tree.xpath("./div[@id='thread-older']")[0]
        assert not control.xpath(".//button")

    def test_a_render_with_an_older_url_puts_that_address_on_the_control(
        self, long_thread, rf
    ) -> None:
        user, conversation, messages = long_thread
        request = rf.get("/")
        request.user = user

        response = older_page_response(
            request,
            conversation,
            decode_cursor(encode_cursor(messages[5])),
            older_url="/elsewhere/older/",
        )

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        button = tree.xpath("./div[@id='thread-older']//button")[0]
        assert button.get("hx-get").startswith("/elsewhere/older/?before=")

    def test_a_malformed_cursor_is_a_400(self, long_thread, logged_in_client) -> None:
        user, conversation, _ = long_thread

        response = logged_in_client(user).get(older_url(conversation, "junk"), **HTMX)

        assert response.status_code == 400

    def test_a_stranger_gets_a_404(self, long_thread, logged_in_client) -> None:
        _, conversation, messages = long_thread

        response = logged_in_client(UserFactory()).get(
            older_url(conversation, encode_cursor(messages[4])), **HTMX
        )

        assert response.status_code == 404

    def test_the_boundary_entry_loses_its_separator_when_the_page_ends_on_its_day(
        self, pair, logged_in_client, settings
    ) -> None:
        settings.MESSAGE_PAGE_SIZE = 2
        user, other, conversation = pair
        noon = timezone.now().replace(hour=12, minute=0) - timedelta(days=2)
        stamped_message(conversation, other, noon, "a")
        stamped_message(conversation, other, noon + timedelta(minutes=1), "b")
        boundary = stamped_message(
            conversation, other, noon + timedelta(minutes=2), "c"
        )
        client = logged_in_client(user)
        page = html.fromstring(client.get(thread_url(conversation)).content)
        assert (
            page.xpath(f"//li[@id='msg-{boundary.pk}']//*[@data-day-separator]") == []
        )

        response = client.get(older_url(conversation, encode_cursor(boundary)), **HTMX)

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        redrawn = tree.xpath(f"./li[@id='msg-{boundary.pk}']")[0]
        assert redrawn.get("hx-swap-oob") == "outerHTML"
        assert not redrawn.xpath(".//*[@data-day-separator]")
        assert not redrawn.xpath(".//time")
        first = tree.xpath("./li[not(@hx-swap-oob)]")[0]
        assert first.xpath(".//*[@data-day-separator]")

    def test_the_boundary_entry_keeps_its_separator_across_a_day_change(
        self, pair, logged_in_client, settings
    ) -> None:
        settings.MESSAGE_PAGE_SIZE = 1
        user, other, conversation = pair
        noon = timezone.now().replace(hour=12, minute=0) - timedelta(days=3)
        stamped_message(conversation, other, noon, "a")
        boundary = stamped_message(conversation, other, noon + timedelta(days=1), "b")

        response = logged_in_client(user).get(
            older_url(conversation, encode_cursor(boundary)), **HTMX
        )

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        redrawn = tree.xpath(f"./li[@id='msg-{boundary.pk}']")[0]
        assert redrawn.xpath(".//*[@data-day-separator]")

    def test_a_message_landing_during_the_load_appears_once(
        self, long_thread, logged_in_client
    ) -> None:
        user, conversation, messages = long_thread
        client = logged_in_client(user)
        cursor = encode_cursor(messages[4])
        landed = MessageFactory(conversation=conversation, body="late")

        response = client.get(older_url(conversation, cursor), **HTMX)

        assert f"msg-{landed.pk}" not in response.content.decode()
        page = client.get(thread_url(conversation)).content.decode()
        assert page.count(f"msg-{landed.pk}") == 1


def poll_url(conversation, *, after="", composer="open", draft="0") -> str:
    base = reverse("conversations:thread_poll", kwargs={"pk": conversation.pk})
    return f"{base}?after={quote(after)}&composer={composer}&draft={draft}"


def poll_tree(response):
    return html.fromstring(f"<div>{response.content.decode()}</div>")


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestThreadPoll:
    @pytest.fixture
    def seen(self, pair):
        """The pair with one message already on screen, and its cursor."""
        user, other, conversation = pair
        first = MessageFactory(conversation=conversation, sender=other, body="First")
        return user, other, conversation, encode_cursor(first)

    def test_nothing_new_is_204_and_writes_nothing(
        self, seen, logged_in_client
    ) -> None:
        user, _, conversation, cursor = seen
        before = last_read_at(conversation, user)

        response = logged_in_client(user).get(
            poll_url(conversation, after=cursor), **HTMX
        )

        assert response.status_code == 204
        assert last_read_at(conversation, user) == before
        assert "HX-Trigger" not in response

    def test_incoming_messages_come_back_as_entries_marked_read_and_announced(
        self, seen, logged_in_client
    ) -> None:
        user, other, conversation, cursor = seen
        second = MessageFactory(conversation=conversation, sender=other, body="Second")
        newest = MessageFactory(conversation=conversation, sender=other, body="Third")

        response = logged_in_client(user).get(
            poll_url(conversation, after=cursor), **HTMX
        )

        tree = poll_tree(response)
        assert response.status_code == 200
        assert [li.get("id") for li in tree.xpath("./li")] == [
            f"msg-{second.pk}",
            f"msg-{newest.pk}",
        ]
        assert not tree.xpath("./li[@data-own]")
        # Laid out against the cursor message: same day, same sender.
        assert not tree.xpath("./li//*[@data-day-separator]")
        assert not tree.xpath("./li//time")
        cursor_input = tree.xpath("./input[@id='thread-cursor']")[0]
        assert cursor_input.get("hx-swap-oob") == "outerHTML"
        assert cursor_input.get("value") == encode_cursor(newest)
        assert not tree.xpath("//form")
        status = tree.xpath("./*[@id='thread-status']")[0]
        assert status.get("hx-swap-oob") == "true"
        assert status.get("role") == "status"
        assert status.text_content().strip() == (
            f"2 new messages from {other.display_name}"
        )
        assert json.loads(response["HX-Trigger"]) == {"conversationChanged": {}}
        assert last_read_at(conversation, user) >= newest.created_at

    def test_the_viewers_own_new_message_is_an_entry_without_an_announcement(
        self, seen, logged_in_client
    ) -> None:
        user, _, conversation, cursor = seen
        mine = MessageFactory(conversation=conversation, sender=user, body="Mine")

        response = logged_in_client(user).get(
            poll_url(conversation, after=cursor), **HTMX
        )

        tree = poll_tree(response)
        assert tree.xpath(f"./li[@id='msg-{mine.pk}'][@data-own]")
        assert not tree.xpath("//*[@id='thread-status']")
        assert "HX-Trigger" not in response

    def test_an_empty_cursor_returns_the_whole_thread(
        self, seen, logged_in_client
    ) -> None:
        user, _, conversation, _ = seen

        response = logged_in_client(user).get(poll_url(conversation), **HTMX)

        assert len(poll_tree(response).xpath("./li")) == 1

    def test_a_malformed_cursor_is_a_400(self, seen, logged_in_client) -> None:
        user, _, conversation, _ = seen

        response = logged_in_client(user).get(
            poll_url(conversation, after="junk"), **HTMX
        )

        assert response.status_code == 400

    def test_a_non_participant_gets_404(
        self, seen, logged_in_client, mock_site_context
    ) -> None:
        _, _, conversation, cursor = seen

        response = logged_in_client(UserFactory()).get(
            poll_url(conversation, after=cursor), **HTMX
        )

        assert response.status_code == 404

    def test_an_anonymous_htmx_poll_is_sent_to_login(self, seen, client) -> None:
        _, _, conversation, cursor = seen

        response = client.get(poll_url(conversation, after=cursor), **HTMX)

        assert response.status_code == 204
        assert "HX-Redirect" in response


@pytest.mark.django_db
class TestThreadPollComposerFlip:
    @pytest.fixture
    def seen(self, pair):
        user, other, conversation = pair
        first = MessageFactory(conversation=conversation, sender=other)
        return user, other, conversation, encode_cursor(first)

    @pytest.mark.usefixtures("closed_policy")
    def test_a_newly_closed_thread_swaps_in_the_note_when_there_is_no_draft(
        self, seen, logged_in_client
    ) -> None:
        user, _, conversation, cursor = seen

        response = logged_in_client(user).get(
            poll_url(conversation, after=cursor, composer="open", draft="0"), **HTMX
        )

        note = poll_tree(response).xpath("./div[@id='composer']")[0]
        assert response.status_code == 200
        assert note.get("hx-swap-oob") == "outerHTML:#composer"
        assert note.get("data-testid") == "thread-closed-note"
        assert note.get("data-refusal") == "closed_by_configuration"

    @pytest.mark.usefixtures("closed_policy")
    def test_a_newly_closed_thread_leaves_a_drafted_composer_in_place(
        self, seen, logged_in_client
    ) -> None:
        user, _, conversation, cursor = seen

        response = logged_in_client(user).get(
            poll_url(conversation, after=cursor, composer="open", draft="1"), **HTMX
        )

        tree = poll_tree(response)
        assert not tree.xpath("//*[@id='composer']")
        assert not tree.xpath("//textarea")

    @pytest.mark.usefixtures("allow_policy")
    def test_a_reopened_thread_brings_the_composer_back(
        self, seen, logged_in_client
    ) -> None:
        user, _, conversation, cursor = seen

        response = logged_in_client(user).get(
            poll_url(conversation, after=cursor, composer="closed", draft="0"), **HTMX
        )

        composer = poll_tree(response).xpath("./form[@id='composer']")[0]
        assert composer.get("hx-swap-oob") == "outerHTML:#composer"
        assert composer.xpath(".//textarea")

    @pytest.mark.usefixtures("closed_policy")
    def test_a_closed_thread_with_the_note_showing_is_not_flipped(
        self, seen, logged_in_client
    ) -> None:
        user, _, conversation, cursor = seen

        response = logged_in_client(user).get(
            poll_url(conversation, after=cursor, composer="closed"), **HTMX
        )

        assert response.status_code == 204

    @pytest.mark.usefixtures("closed_policy")
    def test_new_messages_and_a_flip_arrive_in_one_response(
        self, seen, logged_in_client
    ) -> None:
        user, other, conversation, cursor = seen
        newer = MessageFactory(conversation=conversation, sender=other)

        tree = poll_tree(
            logged_in_client(user).get(
                poll_url(conversation, after=cursor, composer="open"), **HTMX
            )
        )

        assert tree.xpath(f"./li[@id='msg-{newer.pk}']")
        assert tree.xpath("./div[@id='composer']")


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestSendCarriesTheThreadSignals:
    def test_a_send_brings_back_what_arrived_after_the_page_cursor(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        on_screen = MessageFactory(conversation=conversation, sender=other)
        missed = MessageFactory(conversation=conversation, sender=other, body="Missed")

        response = logged_in_client(user).post(
            send_url(conversation),
            {
                "body": "Hello",
                "client_key": str(uuid.uuid4()),
                "after": encode_cursor(on_screen),
            },
            **HTMX,
        )

        tree = poll_tree(response)
        sent = Message.objects.get(sender=user)
        ids = [li.get("id") for li in tree.xpath("//li")]
        assert ids == [f"msg-{missed.pk}", f"msg-{sent.pk}"]
        cursor_input = tree.xpath("//input[@id='thread-cursor']")[0]
        assert cursor_input.get("value") == encode_cursor(sent)
        status = tree.xpath("//*[@id='thread-status']")[0]
        assert other.display_name in status.text_content()
        assert last_read_at(conversation, user) == sent.created_at


def inbox_poll_url(*, state="", current="", recipient="") -> str:
    base = reverse("conversations:inbox_poll")
    return f"{base}?state={quote(state)}&current={current}&recipient={recipient}"


def inbox_state(client) -> str:
    tree = html.fromstring(client.get(inbox_url()).content)
    return str(tree.xpath("//input[@id='inbox-state']")[0].get("value"))


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestInboxPoll:
    @pytest.fixture
    def seen(self, pair, logged_in_client):
        """The pair with one unread message listed, and the inbox's state token."""
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other)
        return user, other, conversation, inbox_state(logged_in_client(user))

    def test_nothing_changed_is_204_and_writes_nothing(
        self, seen, logged_in_client
    ) -> None:
        user, _, conversation, state = seen
        before = Conversation.objects.get(pk=conversation.pk).last_message_at

        response = logged_in_client(user).get(inbox_poll_url(state=state), **HTMX)

        assert response.status_code == 204
        assert Conversation.objects.get(pk=conversation.pk).last_message_at == before

    def test_a_new_message_rerenders_the_list_with_its_row_first(
        self, seen, logged_in_client
    ) -> None:
        user, other, _, state = seen
        third = UserFactory(first_name="Newest", last_name="Sender")
        MessageFactory(conversation=ConversationFactory(between=(user, third)))

        response = logged_in_client(user).get(inbox_poll_url(state=state), **HTMX)

        assert response.status_code == 200
        content = response.content.decode()
        assert content.index("Newest Sender") < content.index(other.display_name)
        assert "<html" not in content
        marker = poll_tree(response).xpath("//input[@id='inbox-state']")[0]
        assert marker.get("hx-swap-oob") == "outerHTML"
        assert marker.get("value") != state

    def test_reading_a_conversation_rerenders_its_row_as_read(
        self, seen, logged_in_client
    ) -> None:
        user, _, conversation, state = seen
        conversation.refresh_from_db()
        mark_conversation_read(
            user=user, conversation=conversation, up_to=conversation.last_message_at
        )

        response = logged_in_client(user).get(inbox_poll_url(state=state), **HTMX)

        assert response.status_code == 200
        tree = html.fromstring(response.content)
        assert tree.cssselect("#conversation-list li")
        assert not tree.cssselect("a[data-unread]")

    def test_a_conversation_closing_rerenders_the_list(
        self, seen, logged_in_client, settings
    ) -> None:
        user, _, _, state = seen
        settings.MESSAGING_POLICY = f"{__name__}.ClosedPolicy"

        response = logged_in_client(user).get(inbox_poll_url(state=state), **HTMX)

        assert response.status_code == 200
        tree = html.fromstring(response.content)
        assert tree.cssselect("[data-testid='conversation-read-only']")

    def test_the_open_threads_row_keeps_aria_current(
        self, seen, logged_in_client
    ) -> None:
        user, _, conversation, _ = seen

        response = logged_in_client(user).get(
            inbox_poll_url(current=str(conversation.pk)), **HTMX
        )

        links = poll_tree(response).xpath("//a[@aria-current='true']")
        assert [link.get("href") for link in links] == [thread_url(conversation)]

    def test_a_poll_without_a_token_rerenders_only_the_viewers_conversations(
        self, seen, logged_in_client
    ) -> None:
        user, *_ = seen
        a = UserFactory(first_name="Ana", last_name="Outsider")
        b = UserFactory(first_name="Ben", last_name="Outsider")
        MessageFactory(
            conversation=ConversationFactory(between=(a, b)), body="Not for you"
        )

        response = logged_in_client(user).get(inbox_poll_url(), **HTMX)

        content = response.content.decode()
        assert response.status_code == 200
        assert 'id="conversation-list"' in content
        assert a.display_name not in content


QUICK_VIEW = {**HTMX, "HTTP_HX_TARGET": "quick-view-message-box"}


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestSendFromTheQuickViewBox:
    def test_a_send_returns_the_box_with_the_latest_three_entries_and_a_composer(
        self, pair, logged_in_client
    ) -> None:
        user, other, conversation = pair
        for body in ("one", "two", "three"):
            MessageFactory(conversation=conversation, sender=other, body=body)
        old_key = str(uuid.uuid4())

        response = logged_in_client(user).post(
            send_url(conversation),
            {"body": "four", "client_key": old_key},
            **QUICK_VIEW,
        )

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        sent = Message.objects.get(sender=user)
        box = tree.xpath("//div[@id='quick-view-message-box']")[0]
        assert response.status_code == 200
        assert box.xpath(f".//li[@id='msg-{sent.pk}']")
        assert len(tree.xpath("//li[starts-with(@id, 'msg-')]")) == 3
        assert "one" not in tree.text_content()
        composer = box.xpath(".//form[@id='composer']")[0]
        assert composer.get("hx-swap-oob") is None
        assert composer.get("hx-target") == "#quick-view-message-box"
        new_key = composer.xpath(".//input[@name='client_key']")[0].get("value")
        assert new_key != old_key
        # Send sits under the textarea rather than beside it.
        textarea = composer.xpath(".//textarea")[0]
        send = composer.xpath(".//button[@type='submit']")[0]
        assert textarea.getparent() is not send.getparent()
        assert send.getparent() in textarea.getparent().itersiblings()
        assert json.loads(response["HX-Trigger"]) == {"conversationChanged": {}}

    def test_a_first_message_returns_the_box_for_the_new_conversation(
        self, logged_in_client, mock_site_context
    ) -> None:
        user, recipient = UserFactory(), UserFactory()

        response = logged_in_client(user).post(
            reverse("conversations:start"),
            {
                "body": "Hi",
                "client_key": str(uuid.uuid4()),
                "recipient": recipient.pk,
            },
            **QUICK_VIEW,
        )

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        conversation = Conversation.objects.get()
        box = tree.xpath("//div[@id='quick-view-message-box']")[0]
        assert response.status_code == 200
        assert "HX-Redirect" not in response
        assert box.xpath(".//li[starts-with(@id, 'msg-')]")
        form = box.xpath(".//form[@id='composer']")[0]
        assert form.get("hx-post") == send_url(conversation)

    def test_a_422_keeps_the_draft_and_the_box_as_the_target(
        self, pair, logged_in_client
    ) -> None:
        user, _, conversation = pair
        key = str(uuid.uuid4())

        response = logged_in_client(user).post(
            send_url(conversation), {"body": "  ", "client_key": key}, **QUICK_VIEW
        )

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        assert response.status_code == 422
        assert "HX-Retarget" not in response
        box = tree.xpath("//div[@id='quick-view-message-box']")[0]
        assert box.xpath(".//*[@role='alert'][not(@x-show)]")
        assert box.xpath(".//textarea")[0].get("aria-invalid") == "true"
        assert box.xpath(".//input[@name='client_key']")[0].get("value") == key


@pytest.mark.django_db
class TestRefusedFromTheQuickViewBox:
    @pytest.mark.usefixtures("offered_but_refused_policy")
    def test_a_refused_first_message_keeps_the_draft_in_the_box(
        self, logged_in_client, mock_site_context
    ) -> None:
        user, recipient = UserFactory(), UserFactory()

        response = logged_in_client(user).post(
            reverse("conversations:start"),
            {
                "body": "Please read",
                "client_key": str(uuid.uuid4()),
                "recipient": recipient.pk,
            },
            **QUICK_VIEW,
        )

        tree = html.fromstring(f"<div>{response.content.decode()}</div>")
        box = tree.xpath("//div[@id='quick-view-message-box']")[0]
        assert response.status_code == 422
        assert box.xpath(".//textarea")[0].text_content() == "Please read"
        assert box.xpath(".//input[@name='recipient']")[0].get("value") == str(
            recipient.pk
        )
        assert Message.objects.count() == 0

    @pytest.mark.usefixtures("closed_policy")
    def test_a_recipient_not_offered_replaces_only_the_alert(
        self, logged_in_client, mock_site_context
    ) -> None:
        user = UserFactory()
        recipient = UserFactory(first_name="Robin", last_name="Other")

        response = logged_in_client(user).post(
            reverse("conversations:start"),
            {
                "body": "Please read",
                "client_key": str(uuid.uuid4()),
                "recipient": recipient.pk,
            },
            **QUICK_VIEW,
        )

        assert response.status_code == 422
        assert response["HX-Retarget"] == "#composer-error"
        assert name_of(recipient) not in response.content.decode()
        assert Message.objects.count() == 0


@pytest.mark.django_db
class TestReadOnlyThread:
    def test_the_partial_shows_the_banner_without_composer_poll_or_read_marker(
        self, pair, rf
    ) -> None:
        user, other, conversation = pair
        MessageFactory(conversation=conversation, sender=other, body="visible words")

        context = read_only_thread_context(conversation, other=other, older_url="")
        context["viewer_role_label"] = "an organisation admin"
        tree = html.fromstring(
            render_to_string("comms/partials/thread.html", context, request=rf.get("/"))
        )

        (banner,) = tree.cssselect("[data-testid='thread-read-only-banner']")
        assert last_read_at(conversation, user) is None
        assert context["read_only"] is True
        assert "composer" not in context
        assert "decision" not in context
        assert "visible words" in tree.text_content()
        assert "an organisation admin" in banner.text_content()
        assert not tree.xpath("//*[@id='composer']")
        assert not tree.xpath("//*[@id='thread-cursor']")
        assert not tree.xpath("//*[@hx-trigger='refresh']")
        assert not tree.xpath("//*[@data-just-read]")

    def test_the_load_earlier_control_fetches_from_the_oversight_url(
        self, pair, rf, settings
    ) -> None:
        settings.MESSAGE_PAGE_SIZE = 2
        _, other, conversation = pair
        for number in range(5):
            MessageFactory(conversation=conversation, sender=other, body=f"m{number}")

        def control(older_url: str):
            context = read_only_thread_context(
                conversation, other=other, older_url=older_url
            )
            context["viewer_role_label"] = "a site admin"
            return html.fromstring(
                render_to_string(
                    "comms/partials/thread.html", context, request=rf.get("/")
                )
            ).xpath(f"//div[@id='read-only-thread-{conversation.pk}-older']//button")

        (button,) = control("/oversight/older")
        assert button.get("hx-get").startswith("/oversight/older?before=")


def _picture_sources(response) -> list[str]:
    return [
        image.get("src")
        for image in html.fromstring(response.content).cssselect(
            "img[data-profile-picture]"
        )
    ]


PARTICIPANT_PAGES = [
    pytest.param(lambda conversation: inbox_url(), id="inbox"),
    pytest.param(lambda conversation: recent_url(), id="messages-panel"),
    pytest.param(thread_url, id="thread"),
]


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestParticipantPictures:
    @pytest.mark.parametrize("page_url", PARTICIPANT_PAGES)
    def test_the_other_participants_picture_renders(
        self, mock_site_context, logged_in_client, page_url
    ) -> None:
        user = UserFactory()
        other = UserFactory(with_profile_picture=True)
        conversation = ConversationFactory(between=(user, other))
        MessageFactory(conversation=conversation, sender=other)

        response = logged_in_client(user).get(page_url(conversation))

        assert other.profile_picture_url in _picture_sources(response)

    @pytest.mark.parametrize("page_url", PARTICIPANT_PAGES)
    def test_a_participant_without_a_picture_gets_initials_alone(
        self, mock_site_context, logged_in_client, page_url
    ) -> None:
        user = UserFactory()
        other = UserFactory()
        conversation = ConversationFactory(between=(user, other))
        MessageFactory(conversation=conversation, sender=other)

        response = logged_in_client(user).get(page_url(conversation))

        assert _picture_sources(response) == []
        assert 'src="None"' not in response.content.decode()

    @pytest.mark.parametrize("page_url", PARTICIPANT_PAGES)
    def test_a_deleted_participant_gets_the_neutral_circle_and_no_image(
        self, mock_site_context, logged_in_client, page_url, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.ExplodingPolicy"
        user = UserFactory()
        other = UserFactory(with_profile_picture=True)
        conversation = ConversationFactory(between=(user, other))
        MessageFactory(conversation=conversation, sender=other)
        other.delete()

        response = logged_in_client(user).get(page_url(conversation))

        assert response.status_code == 200
        tree = html.fromstring(response.content)
        assert tree.cssselect(
            "[data-testid='thread-deleted-participant'], "
            "[data-testid='conversation-deleted-participant']"
        )
        assert _picture_sources(response) == []

    def test_the_inbox_query_count_does_not_grow_with_pictures(
        self, mock_site_context, logged_in_client, django_assert_max_num_queries
    ) -> None:
        user = UserFactory()
        MessageFactory(
            conversation=ConversationFactory(
                between=(user, UserFactory(with_profile_picture=True))
            )
        )
        client = logged_in_client(user)
        client.get(inbox_url())

        with django_assert_max_num_queries(15) as small:
            client.get(inbox_url())
        for _ in range(8):
            MessageFactory(
                conversation=ConversationFactory(
                    between=(user, UserFactory(with_profile_picture=True))
                )
            )
        with django_assert_max_num_queries(len(small.captured_queries)):
            client.get(inbox_url())


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestRecipientPickerPictures:
    def test_a_recipient_with_a_picture_shows_it(
        self, mock_site_context, logged_in_client
    ) -> None:
        kai = UserFactory(first_name="Kai", with_profile_picture=True)

        response = logged_in_client(UserFactory()).get(search_url(), {"q": "kai"})

        assert _picture_sources(response) == [kai.profile_picture_url]

    def test_the_query_count_does_not_grow_with_recipients(
        self, mock_site_context, logged_in_client, django_assert_max_num_queries
    ) -> None:
        UserFactory(first_name="Kai", with_profile_picture=True)
        client = logged_in_client(UserFactory())
        client.get(search_url(), {"q": "kai"})

        with django_assert_max_num_queries(15) as small:
            client.get(search_url(), {"q": "kai"})
        for _ in range(8):
            UserFactory(first_name="Kai", with_profile_picture=True)
        with django_assert_max_num_queries(len(small.captured_queries)):
            client.get(search_url(), {"q": "kai"})


def assert_person_shown(element, person: User, *, email_shown: bool) -> None:
    """``element`` names the nameless ``person`` by address, or hides them."""
    (circle,) = element.cssselect("span[class*='panel-avatar-']")
    if email_shown:
        assert person.email in element.text_content()
    else:
        assert person.email not in html.tostring(element, encoding="unicode")
        assert circle.text_content().strip() == "?"


@pytest.fixture
def nameless_pair(mock_site_context, settings):
    """A viewer and a nameless user in conversation, under a policy that lets a
    staff viewer see that user's email."""

    def build(*, staff: bool):
        user = UserFactory(first_name="Staff" if staff else "Other")
        other = UserFactory(first_name="", last_name="", email="zq@example.com")
        conversation = ConversationFactory(between=(user, other))
        MessageFactory(conversation=conversation, sender=other)
        ChosenEmailStaffPolicy.covered_pks = [other.pk]
        settings.MESSAGING_POLICY = f"{__name__}.ChosenEmailStaffPolicy"
        return user, other, conversation

    return build


@pytest.mark.django_db
class TestNamelessParticipant:
    @pytest.mark.parametrize("staff", [True, False])
    @pytest.mark.parametrize("url_of", [inbox_url, inbox_poll_url, recent_url])
    def test_a_list_shows_their_address_to_covering_staff_only(
        self, nameless_pair, logged_in_client, url_of, staff
    ) -> None:
        user, other, conversation = nameless_pair(staff=staff)

        response = logged_in_client(user).get(url_of(), **HTMX)

        (link,) = html.fromstring(response.content).cssselect(
            f"a[href='{thread_url(conversation)}']"
        )
        assert_person_shown(link, other, email_shown=staff)
        assert (other.email in response.content.decode()) is staff

    @pytest.mark.parametrize("staff", [True, False])
    def test_the_thread_header_and_row_follow_the_rule(
        self, nameless_pair, logged_in_client, staff
    ) -> None:
        user, other, conversation = nameless_pair(staff=staff)

        response = logged_in_client(user).get(thread_url(conversation))

        tree = html.fromstring(response.content)
        (header,) = tree.cssselect("section[x-data='conversationThread'] > header")
        (row,) = tree.cssselect("#conversation-list a")
        assert_person_shown(header, other, email_shown=staff)
        assert_person_shown(row, other, email_shown=staff)

    @pytest.mark.parametrize("staff", [True, False])
    def test_a_selected_persons_header_and_row_follow_the_rule(
        self, nameless_pair, logged_in_client, staff
    ) -> None:
        user, other, conversation = nameless_pair(staff=staff)
        conversation.delete()

        response = logged_in_client(user).get(selected_url(other))

        tree = html.fromstring(response.content)
        (header,) = tree.cssselect("section[x-data='conversationThread'] > header")
        (row,) = tree.cssselect("#conversation-list a")
        assert_person_shown(header, other, email_shown=staff)
        assert_person_shown(row, other, email_shown=staff)

    @pytest.mark.parametrize("staff", [True, False])
    @pytest.mark.parametrize("fetch", ["load_earlier", "thread_poll", "start_poll"])
    def test_later_loads_of_their_messages_follow_the_rule(
        self, nameless_pair, logged_in_client, fetch, staff
    ) -> None:
        user, other, conversation = nameless_pair(staff=staff)
        newest = MessageFactory(conversation=conversation, sender=other)
        url = {
            "load_earlier": older_url(conversation, encode_cursor(newest)),
            "thread_poll": poll_url(conversation),
            "start_poll": start_poll_url(other.pk),
        }[fetch]

        response = logged_in_client(user).get(url, **HTMX)

        assert response.status_code == 200
        assert poll_tree(response).xpath("./li")
        assert (other.email in response.content.decode()) is staff

    def test_the_announcement_of_their_message_calls_them_this_person(
        self, nameless_pair, logged_in_client
    ) -> None:
        user, _, conversation = nameless_pair(staff=False)

        response = logged_in_client(user).get(poll_url(conversation), **HTMX)

        (status,) = poll_tree(response).xpath("./*[@id='thread-status']")
        assert str(THIS_PERSON) in status.text_content()
        assert str(NAME_NOT_GIVEN) not in status.text_content()

    @pytest.mark.parametrize(
        ("request_name", "closed", "status"),
        [
            ("thread", False, 200),
            ("thread", True, 200),
            ("selected_person", False, 200),
            ("send_with_missed_message", False, 200),
            ("quick_view_send", False, 200),
            ("refused_send", True, 422),
            ("refused_send_without_javascript", True, 422),
            ("refused_quick_view_send", True, 422),
            ("poll_swapping_in_composer", False, 200),
            ("poll_swapping_in_closed_note", True, 200),
        ],
    )
    def test_no_answer_holds_their_address_for_a_viewer_who_is_not_staff(
        self,
        nameless_pair,
        logged_in_client,
        settings,
        request_name,
        closed,
        status,
    ) -> None:
        user, other, conversation = nameless_pair(staff=False)
        if closed:
            settings.MESSAGING_POLICY = f"{__name__}.ClosedPolicy"
        cursor = encode_cursor(Message.objects.get())
        if request_name == "selected_person":
            conversation.delete()
        if request_name == "send_with_missed_message":
            MessageFactory(conversation=conversation, sender=other)
        client = logged_in_client(user)

        def send(**headers):
            data = {"body": "Hi", "client_key": str(uuid.uuid4()), "after": cursor}
            return client.post(send_url(conversation), data, **headers)

        def poll(composer: str):
            url = poll_url(conversation, after=cursor, composer=composer)
            return client.get(url, **HTMX)

        requests = {
            "thread": lambda: client.get(thread_url(conversation)),
            "selected_person": lambda: client.get(selected_url(other)),
            "send_with_missed_message": lambda: send(**HTMX),
            "quick_view_send": lambda: send(**QUICK_VIEW),
            "refused_send": lambda: send(**HTMX),
            "refused_send_without_javascript": send,
            "refused_quick_view_send": lambda: send(**QUICK_VIEW),
            "poll_swapping_in_composer": lambda: poll("closed"),
            "poll_swapping_in_closed_note": lambda: poll("open"),
        }

        response = requests[request_name]()

        assert response.status_code == status
        content = response.content.decode()
        assert 'id="composer"' in content
        assert other.email not in content

    def test_the_log_and_composer_labels_call_them_this_person(
        self, nameless_pair, logged_in_client
    ) -> None:
        user, _, conversation = nameless_pair(staff=False)

        response = logged_in_client(user).get(thread_url(conversation))

        tree = html.fromstring(response.content)
        (label,) = tree.cssselect("label[for='message-body']")
        log_label = tree.get_element_by_id("thread-log").get("aria-label")
        for text in (log_label, label.text_content()):
            assert str(THIS_PERSON) in text
            assert str(NAME_NOT_GIVEN) not in text

    def test_the_list_query_count_does_not_grow_with_nameless_rows_for_staff(
        self, nameless_pair, logged_in_client, django_assert_max_num_queries
    ) -> None:
        user, *_ = nameless_pair(staff=True)
        client = logged_in_client(user)
        client.get(inbox_url())

        with django_assert_max_num_queries(15) as small:
            client.get(inbox_url())
        for _ in range(8):
            other = UserFactory(first_name="", last_name="")
            ChosenEmailStaffPolicy.covered_pks.append(other.pk)
            MessageFactory(conversation=ConversationFactory(between=(user, other)))
        with django_assert_max_num_queries(len(small.captured_queries)):
            client.get(inbox_url())

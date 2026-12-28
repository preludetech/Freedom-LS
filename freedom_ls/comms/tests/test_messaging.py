"""The messaging service: pairing, sending, idempotency and read state."""

from __future__ import annotations

import threading
import uuid
from datetime import timedelta
from typing import cast

import pytest

from django.db import connection
from django.db.models import Q
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.comms.factories import (
    ConversationFactory,
    MessageFactory,
)
from freedom_ls.comms.messaging import (
    BLANK_BODY,
    MESSAGE_EXCERPT_LENGTH,
    NAME_NOT_GIVEN,
    THIS_PERSON,
    TOO_LONG_BODY,
    SendResult,
    closed_note_copy,
    conversation_between,
    decode_cursor,
    encode_cursor,
    get_or_create_conversation,
    inbox_for,
    latest_messages,
    latest_page,
    mark_conversation_read,
    messages_after,
    messaging_name,
    new_messages_announcement,
    other_participant,
    page_before,
    pair_key_for,
    recent_conversations_for,
    refusal_alert_copy,
    render_message_entries,
    reply_decision,
    reply_decisions,
    search_recipients,
    send_message,
    unreachable_recipient_alert_copy,
    unread_conversation_count,
    visible_email_pks,
)
from freedom_ls.comms.messaging_policy import (
    MessagingDecision,
    MessagingPolicy,
    MessagingRefusal,
)
from freedom_ls.comms.models import (
    Conversation,
    ConversationParticipant,
    Message,
    Notification,
)
from freedom_ls.site_aware_models.models import _thread_locals
from freedom_ls.tests.factories import SiteFactory


class AllowPolicy(MessagingPolicy):
    def can_start(self, *, sender, recipient, site):
        return MessagingDecision.allow()

    def can_reply(self, *, sender, recipient, site, conversation):
        return MessagingDecision.allow()


class NoneOfThemPolicy(MessagingPolicy):
    def recipients_for(self, *, sender, site):
        return User.objects.none()


class ClosedPolicy(MessagingPolicy):
    def can_start(self, *, sender, recipient, site):
        return MessagingDecision.refuse(MessagingRefusal.CLOSED_BY_CONFIGURATION)

    def can_reply(self, *, sender, recipient, site, conversation):
        return MessagingDecision.refuse(MessagingRefusal.CLOSED_BY_CONFIGURATION)


def stored(result: SendResult) -> Message:
    assert result.message is not None
    return result.message


def stored_conversation(result: SendResult) -> Conversation:
    assert result.conversation is not None
    return result.conversation


class EmailStubPolicy(MessagingPolicy):
    """Calls only a user whose first name is Staff messaging staff, and withholds
    the email of anyone whose last name is Peer."""

    def is_messaging_staff(self, *, user, site):
        return user.first_name == "Staff"

    def email_condition(self, *, sender, site):
        return ~Q(last_name="Peer")


class NeverAskedPolicy(MessagingPolicy):
    def is_messaging_staff(self, *, user, site):
        raise AssertionError("is_messaging_staff was asked")

    def email_condition(self, *, sender, site):
        raise AssertionError("email_condition was asked")


class CohortStubPolicy(MessagingPolicy):
    """Offers the people in `offered_pks`; the word "spring" reaches `member_pks`."""

    offered_pks: list[int] = []
    member_pks: list[int] = []

    def recipients_for(self, *, sender, site):
        return User.objects.filter(pk__in=self.offered_pks)

    def cohort_condition(self, *, sender, site, word):
        return Q(pk__in=self.member_pks if word == "spring" else [])


@pytest.fixture
def allow_policy(settings) -> None:
    settings.MESSAGING_POLICY = f"{__name__}.AllowPolicy"


@pytest.fixture
def closed_policy(settings) -> None:
    settings.MESSAGING_POLICY = f"{__name__}.ClosedPolicy"


@pytest.fixture(autouse=True)
def _length_limit(settings) -> None:
    settings.MESSAGE_MAX_LENGTH = 2000


@pytest.mark.parametrize(
    ("first_name", "last_name", "full_name"),
    [
        ("Kai", "Ngata", "Kai Ngata"),
        ("Kai", "", "Kai"),
        ("", "Ngata", "Ngata"),
        ("  ", "  ", None),
    ],
)
@pytest.mark.parametrize("email_visible", [True, False])
def test_messaging_name_hides_only_a_nameless_user_with_a_withheld_email(
    first_name: str, last_name: str, full_name: str | None, email_visible: bool
) -> None:
    user = User(first_name=first_name, last_name=last_name, email="zq@example.com")
    hidden = full_name is None and not email_visible
    text = str(NAME_NOT_GIVEN) if hidden else full_name or user.email

    name = messaging_name(user, email_visible=email_visible)

    assert (name.text, name.hidden) == (text, hidden)
    assert name.in_sentence == (str(THIS_PERSON) if hidden else text)
    assert name.initials == ("?" if hidden else "")


@pytest.mark.django_db
class TestVisibleEmailPks:
    @pytest.mark.parametrize(
        ("viewer_name", "sees_the_covered_one"), [("Staff", True), ("Kai", False)]
    )
    def test_only_messaging_staff_see_the_people_the_policy_covers(
        self,
        mock_site_context,
        site,
        settings,
        viewer_name: str,
        sees_the_covered_one: bool,
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.EmailStubPolicy"
        viewer = UserFactory(first_name=viewer_name)
        covered = UserFactory(first_name="", last_name="")
        withheld = UserFactory(first_name="", last_name="Peer")
        nameless = UserFactory(first_name="", last_name="")

        pks = visible_email_pks(
            viewer=viewer,
            site=site,
            users=cast("list[User]", [covered, withheld, nameless]),
        )

        expected = {covered.pk, nameless.pk} if sees_the_covered_one else set()
        assert pks == expected

    def test_the_policy_is_not_asked_when_nobody_is_nameless(
        self, mock_site_context, site, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.NeverAskedPolicy"
        named = UserFactory(first_name="Kai")

        pks = visible_email_pks(
            viewer=UserFactory(), site=site, users=cast("list[User]", [named])
        )

        assert pks == frozenset()


@pytest.mark.django_db
class TestPairing:
    def test_the_pair_key_is_the_same_in_both_orders_with_the_lower_pk_first(
        self, mock_site_context
    ) -> None:
        user_a = UserFactory()
        user_b = UserFactory()

        expected = f"{user_a.pk}:{user_b.pk}"
        assert pair_key_for(user_a, user_b) == expected
        assert pair_key_for(user_b, user_a) == expected

    def test_get_or_create_returns_one_conversation_in_both_orders(
        self, mock_site_context, site
    ) -> None:
        user_a = UserFactory()
        user_b = UserFactory()

        first = get_or_create_conversation(user_a=user_a, user_b=user_b, site=site)
        second = get_or_create_conversation(user_a=user_b, user_b=user_a, site=site)

        assert first.pk == second.pk

    def test_get_or_create_adds_both_participants(
        self, mock_site_context, site
    ) -> None:
        user_a = UserFactory()
        user_b = UserFactory()

        conversation = get_or_create_conversation(
            user_a=user_a, user_b=user_b, site=site
        )

        assert set(
            ConversationParticipant.objects.filter(
                conversation=conversation
            ).values_list("user_id", flat=True)
        ) == {user_a.pk, user_b.pk}

    def test_the_same_pair_on_another_site_gets_its_own_conversation(
        self, mock_site_context, site
    ) -> None:
        other_site = SiteFactory()
        user_a = UserFactory()
        user_b = UserFactory()

        here = get_or_create_conversation(user_a=user_a, user_b=user_b, site=site)
        there = get_or_create_conversation(
            user_a=user_a, user_b=user_b, site=other_site
        )

        assert here.pk != there.pk

    def test_conversation_between_is_none_for_a_stranger_pair(
        self, mock_site_context, site
    ) -> None:
        assert conversation_between(UserFactory(), UserFactory(), site) is None

    @pytest.mark.usefixtures("allow_policy")
    def test_rows_created_with_no_request_carry_the_site(
        self, mock_site_context, site
    ) -> None:
        user_a = UserFactory()
        user_b = UserFactory()
        saved_request = _thread_locals.request
        del _thread_locals.request
        try:
            conversation = get_or_create_conversation(
                user_a=user_a, user_b=user_b, site=site
            )
            result = send_message(
                sender=user_a,
                recipient=user_b,
                body="Hello",
                client_key=uuid.uuid4(),
                site=site,
                conversation=conversation,
            )
        finally:
            _thread_locals.request = saved_request

        sites = {
            conversation.site_id,
            *ConversationParticipant.objects.filter(
                conversation=conversation
            ).values_list("site_id", flat=True),
            stored(result).site_id,
        }
        assert sites == {site.pk}


# Each thread has its own connection, which sees only committed rows.
@pytest.mark.django_db(transaction=True)
def test_concurrent_first_messages_create_one_conversation(site) -> None:
    user_a = UserFactory(site=site)
    user_b = UserFactory(site=site)
    barrier = threading.Barrier(2)
    pks: list[uuid.UUID] = []

    def create() -> None:
        try:
            barrier.wait()
            pks.append(
                get_or_create_conversation(user_a=user_a, user_b=user_b, site=site).pk
            )
        finally:
            connection.close()

    threads = [threading.Thread(target=create) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(pks) == 2
    assert len(set(pks)) == 1
    assert Conversation._base_manager.filter(site=site).count() == 1


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestSendMessage:
    def test_sending_on_a_conversation_stores_it_and_moves_only_the_senders_marker(
        self, mock_site_context, site
    ) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))

        result = send_message(
            sender=sender,
            body="Hi there",
            client_key=uuid.uuid4(),
            site=site,
            conversation=conversation,
        )

        conversation.refresh_from_db()
        markers = dict(
            ConversationParticipant.objects.filter(
                conversation=conversation
            ).values_list("user_id", "last_read_at")
        )
        assert stored(result).body == "Hi there"
        assert stored(result).sender == sender
        assert conversation.last_message_at == stored(result).created_at
        assert markers == {sender.pk: stored(result).created_at, recipient.pk: None}

    def test_sending_to_a_recipient_starts_the_conversation(
        self, mock_site_context, site
    ) -> None:
        sender, recipient = UserFactory(), UserFactory()

        result = send_message(
            sender=sender,
            recipient=recipient,
            body="Hi",
            client_key=uuid.uuid4(),
            site=site,
        )

        assert stored_conversation(result).pair_key == pair_key_for(sender, recipient)

    def test_an_unread_incoming_message_keeps_the_senders_marker_where_it_was(
        self, mock_site_context, site
    ) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))
        MessageFactory(conversation=conversation, sender=recipient)

        send_message(
            sender=sender,
            body="Hi",
            client_key=uuid.uuid4(),
            site=site,
            conversation=conversation,
        )

        assert (
            ConversationParticipant.objects.get(
                conversation=conversation, user=sender
            ).last_read_at
            is None
        )

    def test_a_repeated_client_key_returns_the_original(
        self, mock_site_context, site
    ) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))
        key = uuid.uuid4()
        first = send_message(
            sender=sender,
            body="Hi",
            client_key=key,
            site=site,
            conversation=conversation,
        )

        second = send_message(
            sender=sender,
            body="Hi",
            client_key=key,
            site=site,
            conversation=conversation,
        )

        assert stored(second).pk == stored(first).pk
        assert Message.objects.filter(conversation=conversation).count() == 1

    def test_the_same_key_from_the_other_participant_is_a_new_message(
        self, mock_site_context, site
    ) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))
        key = uuid.uuid4()
        send_message(
            sender=sender,
            body="Hi",
            client_key=key,
            site=site,
            conversation=conversation,
        )

        send_message(
            sender=recipient,
            body="Hi back",
            client_key=key,
            site=site,
            conversation=conversation,
        )

        assert Message.objects.filter(conversation=conversation).count() == 2

    def test_a_blank_body_is_refused(self, mock_site_context, site) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))

        result = send_message(
            sender=sender,
            body="   ",
            client_key=uuid.uuid4(),
            site=site,
            conversation=conversation,
        )

        assert result.body_error == BLANK_BODY
        assert Message.objects.count() == 0

    def test_a_body_over_the_limit_is_refused(self, mock_site_context, site) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))

        result = send_message(
            sender=sender,
            body="a" * 2001,
            client_key=uuid.uuid4(),
            site=site,
            conversation=conversation,
        )

        assert result.body_error == TOO_LONG_BODY % {"limit": 2000}
        assert Message.objects.count() == 0

    def test_a_body_at_the_limit_is_accepted(self, mock_site_context, site) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))

        result = send_message(
            sender=sender,
            body="a" * 2000,
            client_key=uuid.uuid4(),
            site=site,
            conversation=conversation,
        )

        assert result.message is not None

    def test_windows_line_endings_are_normalised(self, mock_site_context, site) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))

        result = send_message(
            sender=sender,
            body="one\r\ntwo",
            client_key=uuid.uuid4(),
            site=site,
            conversation=conversation,
        )

        assert stored(result).body == "one\ntwo"


@pytest.mark.django_db
@pytest.mark.usefixtures("closed_policy")
class TestSendRefused:
    def test_a_refused_start_stores_nothing(self, mock_site_context, site) -> None:
        sender, recipient = UserFactory(), UserFactory()

        result = send_message(
            sender=sender,
            recipient=recipient,
            body="Hi",
            client_key=uuid.uuid4(),
            site=site,
        )

        assert result.refusal == MessagingRefusal.CLOSED_BY_CONFIGURATION
        assert Conversation.objects.count() == 0
        assert Message.objects.count() == 0

    def test_a_refused_reply_stores_nothing(self, mock_site_context, site) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))

        result = send_message(
            sender=sender,
            body="Hi",
            client_key=uuid.uuid4(),
            site=site,
            conversation=conversation,
        )

        assert result.refusal == MessagingRefusal.CLOSED_BY_CONFIGURATION
        assert Message.objects.count() == 0

    def test_a_repeat_after_the_policy_closed_returns_the_original_on_the_conversation(
        self, mock_site_context, site
    ) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))
        key = uuid.uuid4()
        original = MessageFactory(
            conversation=conversation, sender=sender, client_key=key
        )

        result = send_message(
            sender=sender,
            body="Hi",
            client_key=key,
            site=site,
            conversation=conversation,
        )

        assert stored(result).pk == original.pk
        assert result.refusal is None

    def test_a_repeat_after_the_policy_closed_returns_the_original_on_the_recipient_path(
        self, mock_site_context, site
    ) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))
        key = uuid.uuid4()
        original = MessageFactory(
            conversation=conversation, sender=sender, client_key=key
        )

        result = send_message(
            sender=sender,
            recipient=recipient,
            body="Hi",
            client_key=key,
            site=site,
        )

        assert stored(result).pk == original.pk


@pytest.mark.django_db
class TestReadState:
    def test_mark_read_sets_last_read_at(self, mock_site_context) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        moment = timezone.now()

        mark_conversation_read(user=user, conversation=conversation, up_to=moment)

        assert (
            ConversationParticipant.objects.get(
                conversation=conversation, user=user
            ).last_read_at
            == moment
        )

    def test_mark_read_never_moves_last_read_at_backwards(
        self, mock_site_context
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        later = timezone.now()
        mark_conversation_read(user=user, conversation=conversation, up_to=later)

        mark_conversation_read(
            user=user, conversation=conversation, up_to=later - timedelta(hours=1)
        )

        assert (
            ConversationParticipant.objects.get(
                conversation=conversation, user=user
            ).last_read_at
            == later
        )

    def test_mark_read_says_whether_the_marker_moved(self, mock_site_context) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        moment = timezone.now()

        first = mark_conversation_read(
            user=user, conversation=conversation, up_to=moment
        )
        again = mark_conversation_read(
            user=user, conversation=conversation, up_to=moment
        )

        assert first is True
        assert again is False


@pytest.mark.django_db
class TestConversationQueries:
    def test_other_participant_is_the_other_user(self, mock_site_context) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))

        assert other_participant(conversation, user) == other

    def test_other_participant_is_none_once_the_other_account_is_deleted(
        self, mock_site_context
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        other.delete()

        assert other_participant(conversation, user) is None

    def test_reply_decision_refuses_inactive_user_without_asking_the_policy(
        self, mock_site_context, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.MessagingPolicy"
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        other.delete()

        decision = reply_decision(viewer=user, conversation=conversation)

        assert decision.reason == MessagingRefusal.INACTIVE_USER

    def test_reply_decisions_refuses_inactive_user_without_asking_the_policy(
        self, mock_site_context, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.MessagingPolicy"
        user, other = UserFactory(), UserFactory()
        conversation = cast("Conversation", ConversationFactory(between=(user, other)))
        other.delete()

        decisions = reply_decisions(viewer=user, conversations=[conversation])

        assert decisions[conversation.pk].reason == MessagingRefusal.INACTIVE_USER

    def test_reply_decisions_asks_the_policy_about_the_remaining_conversations(
        self, mock_site_context, closed_policy
    ) -> None:
        user, gone, kept = UserFactory(), UserFactory(), UserFactory()
        with_gone = cast("Conversation", ConversationFactory(between=(user, gone)))
        with_kept = cast("Conversation", ConversationFactory(between=(user, kept)))
        gone.delete()

        decisions = reply_decisions(viewer=user, conversations=[with_gone, with_kept])

        assert (decisions[with_gone.pk].reason, decisions[with_kept.pk].reason) == (
            MessagingRefusal.INACTIVE_USER,
            MessagingRefusal.CLOSED_BY_CONFIGURATION,
        )

    def test_a_policy_that_only_defines_can_reply_answers_in_bulk(
        self, mock_site_context, allow_policy
    ) -> None:
        user = UserFactory()
        conversation = cast(
            "Conversation", ConversationFactory(between=(user, UserFactory()))
        )

        decisions = reply_decisions(viewer=user, conversations=[conversation])

        assert decisions[conversation.pk].allowed is True

    def test_latest_messages_are_the_newest_few_oldest_first(
        self, mock_site_context
    ) -> None:
        conversation = ConversationFactory(between=(UserFactory(), UserFactory()))
        messages = [MessageFactory(conversation=conversation) for _ in range(4)]

        assert [m.pk for m in latest_messages(conversation, 3)] == [
            m.pk for m in messages[1:]
        ]

    def test_latest_page_reads_oldest_to_newest(self, mock_site_context) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        first = MessageFactory(conversation=conversation)
        second = MessageFactory(conversation=conversation)

        assert [m.pk for m in latest_page(conversation)[0]] == [first.pk, second.pk]


@pytest.mark.django_db
class TestRefusalAlertCopy:
    def test_names_the_other_participant(self, mock_site_context) -> None:
        other = UserFactory(first_name="Kai")

        copy = refusal_alert_copy(MessagingRefusal.CLOSED_BY_CONFIGURATION, other)

        assert "Kai" in copy

    def test_without_another_participant_it_is_generic(self) -> None:
        inactive = refusal_alert_copy(MessagingRefusal.INACTIVE_USER, None)
        closed = refusal_alert_copy(MessagingRefusal.CLOSED_BY_CONFIGURATION, None)

        assert inactive == closed


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("first_name", "last_name", "covered", "shown_as"),
    [
        ("  ", "Ngata", False, "Ngata"),
        ("", "", True, "zq@example.com"),
    ],
)
def test_copy_about_someone_without_a_first_name_names_them_as_messaging_does(
    mock_site_context, first_name, last_name, covered, shown_as
) -> None:
    other = UserFactory(
        first_name=first_name, last_name=last_name, email="zq@example.com"
    )
    email_pks = frozenset({other.pk}) if covered else frozenset()
    reason = MessagingRefusal.NO_RELATIONSHIP

    alert = refusal_alert_copy(reason, other, email_pks=email_pks)
    _, note = closed_note_copy(reason, other, email_pks=email_pks)

    assert shown_as in alert
    assert shown_as in note


@pytest.mark.django_db
def test_copy_about_someone_hidden_calls_them_this_person(mock_site_context) -> None:
    other = UserFactory(first_name="", last_name="")
    reason = MessagingRefusal.NO_RELATIONSHIP

    alert = refusal_alert_copy(reason, other)
    _, note = closed_note_copy(reason, other)

    assert alert == unreachable_recipient_alert_copy()
    assert str(THIS_PERSON) in note


@pytest.mark.django_db
class TestInboxFor:
    def test_each_viewer_gets_their_own_read_marker(self, mock_site_context) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        message = MessageFactory(conversation=conversation, sender=other)
        mark_conversation_read(
            user=user, conversation=conversation, up_to=message.created_at
        )

        mine = inbox_for(user).get(pk=conversation.pk)
        theirs = inbox_for(other).get(pk=conversation.pk)

        assert mine.viewer_last_read_at == message.created_at
        assert mine.is_unread is False
        assert theirs.viewer_last_read_at is None
        assert theirs.is_unread is True

    def test_only_the_viewers_conversations_are_listed(self, mock_site_context) -> None:
        user, other, stranger = UserFactory(), UserFactory(), UserFactory()
        mine = ConversationFactory(between=(user, other))
        ConversationFactory(between=(other, stranger))

        assert list(inbox_for(user)) == [mine]

    def test_newest_activity_comes_first_and_empty_conversations_last(
        self, mock_site_context
    ) -> None:
        user = UserFactory()
        empty = ConversationFactory(between=(user, UserFactory()))
        older = ConversationFactory(between=(user, UserFactory()))
        newer = ConversationFactory(between=(user, UserFactory()))
        MessageFactory(conversation=older)
        MessageFactory(conversation=newer)

        assert list(inbox_for(user)) == [newer, older, empty]

    def test_a_conversation_with_no_messages_is_not_unread_and_has_no_excerpt(
        self, mock_site_context
    ) -> None:
        user = UserFactory()
        conversation = ConversationFactory(between=(user, UserFactory()))

        row = inbox_for(user).get(pk=conversation.pk)

        assert row.is_unread is False
        assert not hasattr(row, "last_message_body")

    def test_other_participants_are_prefetched(
        self, mock_site_context, django_assert_num_queries
    ) -> None:
        user, other = UserFactory(), UserFactory()
        ConversationFactory(between=(user, other))
        conversations = list(inbox_for(user))

        with django_assert_num_queries(0):
            assert other_participant(conversations[0], user) == other

    def test_a_message_created_after_the_mark_stays_unread(
        self, mock_site_context
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        shown = MessageFactory(conversation=conversation, sender=other)
        mark_conversation_read(
            user=user, conversation=conversation, up_to=shown.created_at
        )

        MessageFactory(conversation=conversation, sender=other)

        assert inbox_for(user).get(pk=conversation.pk).is_unread is True


@pytest.mark.django_db
class TestRecentConversationsFor:
    def test_it_orders_by_activity_and_annotates_the_newest_body(
        self, mock_site_context
    ) -> None:
        user = UserFactory()
        older = ConversationFactory(between=(user, UserFactory()))
        newer = ConversationFactory(between=(user, UserFactory()))
        at = timezone.now()
        _stamped(
            older,
            older.participants.exclude(user=user).get().user,
            at - timedelta(hours=2),
            "first",
        )
        _stamped(
            newer,
            newer.participants.exclude(user=user).get().user,
            at - timedelta(hours=1),
            "old reply",
        )
        _stamped(newer, user, at, "newest reply")
        Conversation.objects.filter(pk=newer.pk).update(last_message_at=at)
        Conversation.objects.filter(pk=older.pk).update(
            last_message_at=at - timedelta(hours=2)
        )

        rows = list(recent_conversations_for(user, 5))

        assert [row.pk for row in rows] == [newer.pk, older.pk]
        assert [row.last_message_body for row in rows] == ["newest reply", "first"]

    def test_the_excerpt_is_cut_to_the_excerpt_length(self, mock_site_context) -> None:
        user = UserFactory()
        conversation = ConversationFactory(between=(user, UserFactory()))
        MessageFactory(conversation=conversation, sender=user, body="x" * 500)

        (row,) = recent_conversations_for(user, 5)

        assert row.last_message_body == "x" * MESSAGE_EXCERPT_LENGTH

    def test_it_stops_at_the_limit(self, mock_site_context) -> None:
        user = UserFactory()
        for _ in range(3):
            ConversationFactory(between=(user, UserFactory()))

        assert len(recent_conversations_for(user, 2)) == 2


@pytest.mark.django_db
class TestUnreadConversationCount:
    def test_it_counts_conversations_not_messages(self, mock_site_context) -> None:
        user = UserFactory()
        busy = ConversationFactory(between=(user, UserFactory()))
        for _ in range(3):
            MessageFactory(conversation=busy)
        quiet = ConversationFactory(between=(user, UserFactory()))
        MessageFactory(conversation=quiet)
        ConversationFactory(between=(user, UserFactory()))

        assert unread_conversation_count(user) == 2

    def test_it_runs_one_query(
        self, mock_site_context, django_assert_num_queries
    ) -> None:
        user = UserFactory()
        MessageFactory(conversation=ConversationFactory(between=(user, UserFactory())))

        with django_assert_num_queries(1):
            unread_conversation_count(user)


@pytest.mark.django_db
class TestSearchRecipients:
    @pytest.fixture
    def sender(self, mock_site_context):
        return UserFactory()

    def search(self, sender, site, term, candidates, include_email=False):
        return search_recipients(
            sender=sender,
            site=site,
            term=term,
            candidates=candidates,
            include_email=include_email,
        )

    def names(self, result) -> list[str]:
        return [user.display_name for g in result.groups for user in g.users]

    def test_an_empty_term_lists_every_candidate_when_there_are_few(
        self, sender, mock_site_context
    ) -> None:
        UserFactory.create_batch(3)

        result = self.search(
            sender, mock_site_context, "", User.objects.exclude(pk=sender.pk)
        )

        assert not result.needs_term
        assert not result.truncated
        assert result.count == 3
        assert result.groups

    def test_an_empty_term_lists_up_to_the_cap_and_flags_truncation(
        self, sender, mock_site_context
    ) -> None:
        UserFactory.create_batch(25)

        result = self.search(
            sender, mock_site_context, "", User.objects.exclude(pk=sender.pk)
        )

        assert not result.needs_term
        assert result.truncated
        assert result.count == 20
        assert result.groups

    def test_a_one_character_term_needs_more(self, sender, mock_site_context) -> None:
        UserFactory(first_name="Kai")

        result = self.search(
            sender, mock_site_context, "k", User.objects.exclude(pk=sender.pk)
        )

        assert result.needs_term

    def test_it_matches_first_or_last_name_ignoring_case(
        self, sender, mock_site_context
    ) -> None:
        UserFactory(first_name="Kai", last_name="Ngata")
        UserFactory(first_name="Ana", last_name="Kaiser")
        UserFactory(first_name="Zed", last_name="Other")

        result = self.search(
            sender, mock_site_context, "KAI", User.objects.exclude(pk=sender.pk)
        )

        assert self.names(result) == ["Ana Kaiser", "Kai Ngata"]

    def test_a_full_name_matches_across_first_and_last_name(
        self, sender, mock_site_context
    ) -> None:
        UserFactory(first_name="Jane", last_name="Smith")
        UserFactory(first_name="Jane", last_name="Doe")

        result = self.search(
            sender, mock_site_context, "jane  smith", User.objects.exclude(pk=sender.pk)
        )

        assert self.names(result) == ["Jane Smith"]

    def test_it_caps_at_twenty_and_flags_truncation(
        self, sender, mock_site_context
    ) -> None:
        UserFactory.create_batch(21, first_name="Match")

        result = self.search(
            sender, mock_site_context, "match", User.objects.exclude(pk=sender.pk)
        )

        assert result.count == 20
        assert result.truncated

    def test_twenty_matches_are_not_truncated(self, sender, mock_site_context) -> None:
        UserFactory.create_batch(20, first_name="Match")

        result = self.search(
            sender, mock_site_context, "match", User.objects.exclude(pk=sender.pk)
        )

        assert result.count == 20
        assert not result.truncated

    def test_email_matches_only_when_asked_and_only_where_the_policy_allows(
        self, sender, mock_site_context, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.EmailStubPolicy"
        kai = UserFactory(first_name="Kai", email="zzunique@example.com")
        UserFactory(last_name="Peer", email="zzunique-peer@example.com")
        candidates = User.objects.exclude(pk=sender.pk)

        without = self.search(sender, mock_site_context, "zzunique", candidates)
        with_email = self.search(
            sender, mock_site_context, "zzunique", candidates, include_email=True
        )

        assert without.count == 0
        assert [u for g in with_email.groups for u in g.users] == [kai]
        assert with_email.email_pks == {kai.pk}

    def test_it_never_returns_a_user_outside_the_candidates(
        self, sender, mock_site_context
    ) -> None:
        UserFactory(first_name="Kai", last_name="Allowed")
        refused = UserFactory(first_name="Kai", last_name="Refused")

        result = self.search(
            sender,
            mock_site_context,
            "kai",
            User.objects.exclude(pk__in=[sender.pk, refused.pk]),
        )

        assert self.names(result) == ["Kai Allowed"]

    def test_a_refused_name_looks_the_same_as_an_absent_one(
        self, sender, mock_site_context
    ) -> None:
        UserFactory(first_name="Ghost", last_name="Refused")
        candidates = User.objects.none()

        refused = self.search(sender, mock_site_context, "ghost", candidates)
        absent = self.search(sender, mock_site_context, "nobodyhere", candidates)

        assert refused == absent

    def test_an_empty_term_never_lists_a_user_outside_the_candidates(
        self, sender, mock_site_context
    ) -> None:
        UserFactory(first_name="Kai", last_name="Allowed")
        refused = UserFactory(first_name="Kai", last_name="Refused")

        result = self.search(
            sender,
            mock_site_context,
            "",
            User.objects.exclude(pk__in=[sender.pk, refused.pk]),
        )

        assert self.names(result) == ["Kai Allowed"]

    def test_it_defaults_candidates_to_the_policys_recipients(
        self, sender, mock_site_context, settings
    ) -> None:
        settings.MESSAGING_POLICY = f"{__name__}.NoneOfThemPolicy"
        UserFactory(first_name="Kai")

        result = search_recipients(
            sender=sender, site=mock_site_context, term="kai", include_email=False
        )

        assert result.count == 0


@pytest.mark.django_db
class TestSearchRecipientsByCohort:
    @pytest.fixture
    def sender(self, mock_site_context):
        return UserFactory()

    @pytest.fixture
    def offer(self, settings, monkeypatch):
        """Set who the stub policy offers and who is in the "spring" cohort."""
        settings.MESSAGING_POLICY = f"{__name__}.CohortStubPolicy"

        def set_people(*, offered: list[User], members: list[User]) -> None:
            monkeypatch.setattr(
                CohortStubPolicy, "offered_pks", [user.pk for user in offered]
            )
            monkeypatch.setattr(
                CohortStubPolicy, "member_pks", [user.pk for user in members]
            )

        return set_people

    def search(self, sender, site, term):
        return search_recipients(
            sender=sender, site=site, term=term, include_email=False
        )

    def found(self, result) -> list[User]:
        return [user for group in result.groups for user in group.users]

    def test_two_words_may_match_across_a_name_and_a_cohort(
        self, sender, offer, mock_site_context
    ) -> None:
        lara = UserFactory(first_name="Lara")
        other_lara = UserFactory(first_name="Lara")
        classmate = UserFactory(first_name="Milo")
        offer(offered=[lara, other_lara, classmate], members=[lara, classmate])

        result = self.search(sender, mock_site_context, "spring lara")

        assert self.found(result) == [lara]

    def test_the_limit_never_drops_a_name_match_for_a_cohort_member(
        self, sender, offer, mock_site_context
    ) -> None:
        members = UserFactory.create_batch(20, first_name="Aaron")
        named = UserFactory(first_name="Zed", last_name="Spring")
        offer(offered=[*members, named], members=members)

        result = self.search(sender, mock_site_context, "spring")

        assert result.truncated
        assert result.count == 20
        assert self.found(result)[0] == named

    def test_a_cohort_member_the_policy_does_not_offer_never_appears(
        self, sender, offer, mock_site_context
    ) -> None:
        offered = UserFactory()
        refused = UserFactory()
        offer(offered=[offered], members=[offered, refused])

        result = self.search(sender, mock_site_context, "spring")

        assert self.found(result) == [offered]

    def test_a_one_character_term_still_needs_more(
        self, sender, offer, mock_site_context
    ) -> None:
        member = UserFactory()
        offer(offered=[member], members=[member])

        result = self.search(sender, mock_site_context, "s")

        assert result.needs_term


@pytest.mark.django_db
class TestClosedNoteCopy:
    def test_the_heading_is_the_same_for_every_reason(self) -> None:
        headings = {closed_note_copy(reason, None)[0] for reason in MessagingRefusal}

        assert len(headings) == 1

    def test_each_stated_refusal_names_the_other_participant_in_its_own_body(
        self, mock_site_context
    ) -> None:
        other = UserFactory(first_name="Kai")

        _, closed = closed_note_copy(MessagingRefusal.CLOSED_BY_CONFIGURATION, other)
        _, unrelated = closed_note_copy(MessagingRefusal.NO_RELATIONSHIP, other)

        assert "Kai" in closed
        assert "Kai" in unrelated
        assert closed != unrelated

    def test_inactive_and_same_user_share_the_generic_body(self) -> None:
        _, inactive = closed_note_copy(MessagingRefusal.INACTIVE_USER, None)
        _, same_user = closed_note_copy(MessagingRefusal.SAME_USER, None)

        assert inactive == same_user


@pytest.mark.django_db
class TestDeletedParticipant:
    def test_deleting_a_user_keeps_the_conversation_and_nulls_the_sender(
        self, mock_site_context
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        MessageFactory(conversation=conversation, sender=other)
        MessageFactory(conversation=conversation, sender=user)
        other.delete()

        assert Conversation.objects.filter(pk=conversation.pk).exists()
        assert Message.objects.filter(conversation=conversation).count() == 2
        assert (
            Message.objects.filter(
                conversation=conversation, sender__isnull=True
            ).count()
            == 1
        )

    def test_a_send_into_the_conversation_stores_nothing(
        self, mock_site_context, site
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        other.delete()

        result = send_message(
            sender=user,
            body="Hello?",
            client_key=uuid.uuid4(),
            site=site,
            conversation=conversation,
        )

        assert result.refusal == MessagingRefusal.INACTIVE_USER
        assert Message.objects.count() == 0


def _stamped(conversation, sender, at, body="x") -> Message:
    message = MessageFactory(conversation=conversation, sender=sender, body=body)
    Message.objects.filter(pk=message.pk).update(created_at=at)
    return cast("Message", Message.objects.get(pk=message.pk))


@pytest.mark.django_db
class TestCursor:
    def test_a_cursor_round_trips(self, mock_site_context) -> None:
        user, other = UserFactory(), UserFactory()
        message = MessageFactory(
            conversation=ConversationFactory(between=(user, other))
        )

        assert decode_cursor(encode_cursor(message)) == (
            message.created_at,
            message.pk,
        )

    @pytest.mark.parametrize(
        "value",
        ["garbage", "not-a-date~not-a-uuid", "2026-01-01T00:00:00+00:00~nope"],
    )
    def test_a_malformed_cursor_is_none(self, value) -> None:
        assert decode_cursor(value) is None


@pytest.mark.django_db
class TestPageBefore:
    @pytest.fixture
    def thread(self, mock_site_context, settings):
        settings.MESSAGE_PAGE_SIZE = 3
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        base = timezone.now() - timedelta(days=1)
        messages = [
            _stamped(conversation, user, base + timedelta(minutes=i)) for i in range(7)
        ]
        return conversation, messages

    def test_the_latest_page_says_older_messages_remain(self, thread) -> None:
        conversation, messages = thread

        page, has_more = latest_page(conversation)

        assert [m.pk for m in page] == [m.pk for m in messages[4:]]
        assert has_more is True

    def test_a_page_before_a_cursor_holds_the_page_size_oldest_first(
        self, thread
    ) -> None:
        conversation, messages = thread

        page, has_more = page_before(
            conversation, decode_cursor(encode_cursor(messages[4]))
        )

        assert [m.pk for m in page] == [m.pk for m in messages[1:4]]
        assert has_more is True

    def test_an_exactly_full_last_page_has_nothing_more(self, thread) -> None:
        conversation, messages = thread

        page, has_more = page_before(
            conversation, decode_cursor(encode_cursor(messages[3]))
        )

        assert [m.pk for m in page] == [m.pk for m in messages[0:3]]
        assert has_more is False

    def test_messages_sharing_a_timestamp_are_neither_skipped_nor_repeated(
        self, mock_site_context, settings
    ) -> None:
        settings.MESSAGE_PAGE_SIZE = 2
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        at = timezone.now() - timedelta(hours=1)
        same = sorted(
            (_stamped(conversation, user, at) for _ in range(5)),
            key=lambda m: m.pk,
        )

        first, _ = page_before(conversation, (at, same[4].pk))
        second, _ = page_before(conversation, (at, first[0].pk))

        assert {m.pk for m in first}.isdisjoint({m.pk for m in second})
        assert [m.pk for m in first] == [m.pk for m in same[2:4]]
        assert [m.pk for m in second] == [m.pk for m in same[0:2]]

    def test_a_message_landing_after_the_cursor_is_not_in_the_page(
        self, thread
    ) -> None:
        conversation, messages = thread
        cursor = decode_cursor(encode_cursor(messages[4]))
        newer = MessageFactory(conversation=conversation)

        page, _ = page_before(conversation, cursor)

        assert newer.pk not in {m.pk for m in page}


@pytest.mark.django_db
class TestMessagesAfter:
    @pytest.fixture
    def thread(self, mock_site_context):
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        base = timezone.now() - timedelta(days=1)
        messages = [
            _stamped(conversation, other, base + timedelta(minutes=i)) for i in range(5)
        ]
        return conversation, messages

    def test_it_returns_the_messages_after_the_cursor_oldest_first(
        self, thread
    ) -> None:
        conversation, messages = thread

        found = messages_after(conversation, decode_cursor(encode_cursor(messages[1])))

        assert [m.pk for m in found] == [m.pk for m in messages[2:]]

    def test_it_returns_nothing_at_the_newest_message(self, thread) -> None:
        conversation, messages = thread

        assert (
            messages_after(conversation, decode_cursor(encode_cursor(messages[-1])))
            == []
        )

    def test_no_cursor_means_the_whole_thread(self, thread) -> None:
        conversation, messages = thread

        assert [m.pk for m in messages_after(conversation, None)] == [
            m.pk for m in messages
        ]

    def test_messages_sharing_the_cursor_timestamp_are_split_by_id(
        self, mock_site_context
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        at = timezone.now() - timedelta(hours=1)
        same = sorted(
            (_stamped(conversation, other, at) for _ in range(4)), key=lambda m: m.pk
        )

        found = messages_after(conversation, (at, same[1].pk))

        assert [m.pk for m in found] == [m.pk for m in same[2:]]


class TestNewMessagesAnnouncement:
    def test_one_message_is_singular(self) -> None:
        assert new_messages_announcement(1, "Kai") == "1 new message from Kai"

    def test_several_messages_are_plural(self) -> None:
        assert new_messages_announcement(3, "Kai") == "3 new messages from Kai"


@pytest.mark.django_db
class TestRenderMessageEntries:
    def test_the_first_message_of_a_thread_shows_day_and_sender(
        self, mock_site_context
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        message = _stamped(conversation, user, timezone.now())

        (entry,) = render_message_entries([message], None)

        assert (entry.show_day, entry.show_sender) == (True, True)

    def test_a_same_day_same_sender_follow_up_shows_neither(
        self, mock_site_context
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        at = timezone.now().replace(hour=12, minute=0)
        first = _stamped(conversation, user, at)
        second = _stamped(conversation, user, at + timedelta(minutes=1))

        entries = render_message_entries([second], first)

        assert (entries[0].show_day, entries[0].show_sender) == (False, False)

    def test_a_new_sender_on_the_same_day_shows_only_the_sender(
        self, mock_site_context
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        at = timezone.now().replace(hour=12, minute=0)
        first = _stamped(conversation, user, at)
        second = _stamped(conversation, other, at + timedelta(minutes=1))

        entries = render_message_entries([second], first)

        assert (entries[0].show_day, entries[0].show_sender) == (False, True)

    def test_a_new_local_day_shows_day_and_sender_even_for_the_same_sender(
        self, mock_site_context
    ) -> None:
        user, other = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(user, other))
        first = _stamped(conversation, user, timezone.now() - timedelta(days=2))
        second = _stamped(conversation, user, timezone.now() - timedelta(days=1))

        entries = render_message_entries([first, second], None)

        assert [(e.show_day, e.show_sender) for e in entries] == [
            (True, True),
            (True, True),
        ]


@pytest.mark.django_db
@pytest.mark.usefixtures("allow_policy")
class TestSendRaisesNoNotification:
    def test_a_reply_writes_no_notification(
        self, mock_site_context, site, django_capture_on_commit_callbacks
    ) -> None:
        sender, recipient = UserFactory(), UserFactory()
        conversation = ConversationFactory(between=(sender, recipient))

        with django_capture_on_commit_callbacks(execute=True):
            send_message(
                sender=sender,
                body="Hi",
                client_key=uuid.uuid4(),
                site=site,
                conversation=conversation,
            )

        assert not Notification._base_manager.exists()

    def test_a_first_message_to_a_recipient_writes_no_notification(
        self, mock_site_context, site, django_capture_on_commit_callbacks
    ) -> None:
        sender, recipient = UserFactory(), UserFactory()

        with django_capture_on_commit_callbacks(execute=True):
            send_message(
                sender=sender,
                body="Hi",
                client_key=uuid.uuid4(),
                site=site,
                recipient=recipient,
            )

        assert not Notification._base_manager.exists()

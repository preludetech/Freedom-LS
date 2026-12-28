"""Direct messaging: the pairing of two users into a conversation, and sending.

Every create passes ``site`` explicitly and every lookup filters on it, so the
functions here work outside a request (a worker, a shell) as well as inside one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, cast
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import (
    BooleanField,
    Case,
    F,
    FilteredRelation,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Subquery,
    Value,
    When,
)
from django.db.models.functions import Left
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

from freedom_ls.accounts.models import User, display_name_for
from freedom_ls.accounts.search import MIN_TERM_LENGTH, term_condition
from freedom_ls.comms.config import config
from freedom_ls.comms.messaging_loader import get_messaging_policy
from freedom_ls.comms.messaging_policy import (
    MessagingDecision,
    MessagingRefusal,
    RecipientGroup,
)
from freedom_ls.comms.models import Conversation, ConversationParticipant, Message

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from django.contrib.sites.models import Site
    from django.db.models import Model

BLANK_BODY = _("Type a message first.")
PICKER_RESULT_LIMIT = 20
TOO_LONG_BODY = _("This message is too long. The limit is %(limit)s characters.")
NAME_NOT_GIVEN = _("Name not given")
THIS_PERSON = _("this person")


@dataclass(frozen=True, slots=True)
class MessagingName:
    """How messaging shows a person. ``hidden`` marks someone with no name
    whose email the viewer may not see."""

    text: str
    hidden: bool = False

    @property
    def in_sentence(self) -> str:
        """The name inside a sentence or label."""
        return str(THIS_PERSON) if self.hidden else self.text

    @property
    def initials(self) -> str:
        """What the avatar circle shows in place of the initials it derives
        from the name; empty leaves it to derive them."""
        return "?" if self.hidden else ""


def _is_nameless(user: User) -> bool:
    return not display_name_for(user.first_name, user.last_name, "")


def messaging_name(user: User, *, email_visible: bool) -> MessagingName:
    if _is_nameless(user) and not email_visible:
        return MessagingName(str(NAME_NOT_GIVEN), hidden=True)
    return MessagingName(user.display_name)


def visible_email_pks(
    *, viewer: User, site: Site, users: Iterable[User]
) -> frozenset[int]:
    """The pks of the ``users`` whose email the viewer may see.

    With no nameless user among them nobody's email would be shown, so the
    policy is not asked and the answer is empty.
    """
    people = list(users)
    if not any(_is_nameless(user) for user in people):
        return frozenset()
    policy = get_messaging_policy()
    # email_condition does not check for staff itself.
    if not policy.is_messaging_staff(user=viewer, site=site):
        return frozenset()
    # Not recipients_for: a participant may no longer be someone the viewer
    # can start a conversation with.
    return frozenset(
        User.objects.filter(
            policy.email_condition(sender=viewer, site=site),
            site=site,
            pk__in=[user.pk for user in people],
        ).values_list("pk", flat=True)
    )


@dataclass(frozen=True, slots=True)
class SendResult:
    message: Message | None = None
    conversation: Conversation | None = None
    refusal: MessagingRefusal | None = None
    body_error: str | None = None


def pair_key_for(user_a: User, user_b: User) -> str:
    return f"{min(user_a.pk, user_b.pk)}:{max(user_a.pk, user_b.pk)}"


def conversation_between(user_a: User, user_b: User, site: Site) -> Conversation | None:
    return Conversation.objects.filter(
        site=site, pair_key=pair_key_for(user_a, user_b)
    ).first()


def get_or_create_conversation(
    *, user_a: User, user_b: User, site: Site
) -> Conversation:
    existing = conversation_between(user_a, user_b, site)
    if existing is not None:
        return existing
    try:
        with transaction.atomic():
            conversation = Conversation.objects.create(
                site=site, pair_key=pair_key_for(user_a, user_b)
            )
            for user in (user_a, user_b):
                ConversationParticipant.objects.create(
                    site=site, conversation=conversation, user=user
                )
    except IntegrityError:
        # Two first messages raced; the row the other transaction committed is
        # the conversation.
        return cast(
            "Conversation",
            Conversation.objects.get(site=site, pair_key=pair_key_for(user_a, user_b)),
        )
    return cast("Conversation", conversation)


def inbox_for(user: User) -> QuerySet[Conversation]:
    """The user's conversations, newest activity first, ready to render as rows.

    The read marker comes through a filtered relation on the user's own
    participant row, so ``viewer_last_read_at`` and ``is_unread`` can never read
    the other participant's marker. The other participant is prefetched into
    ``other_participants`` so ``other_participant`` costs no query per row.
    """
    queryset = (
        Conversation.objects.annotate(
            mine=FilteredRelation("participants", condition=Q(participants__user=user))
        )
        .filter(mine__isnull=False)
        .annotate(viewer_last_read_at=F("mine__last_read_at"))
        .annotate(
            # A Case, not the bare Q: comparing against a null marker yields SQL
            # NULL, and the flag has to be a plain True or False.
            is_unread=Case(
                When(
                    Q(last_message_at__gt=F("viewer_last_read_at"))
                    | Q(
                        viewer_last_read_at__isnull=True, last_message_at__isnull=False
                    ),
                    then=Value(True),
                ),
                default=Value(False),
                output_field=BooleanField(),
            )
        )
        .select_related("site")
        .prefetch_related(
            Prefetch(
                "participants",
                queryset=ConversationParticipant.objects.exclude(
                    user=user
                ).select_related("user"),
                to_attr="other_participants",
            )
        )
        .order_by(F("last_message_at").desc(nulls_last=True), "-created_at")
    )
    return cast("QuerySet[Conversation]", queryset)


MESSAGE_EXCERPT_LENGTH = 140


def last_message_body_subquery() -> Subquery:
    """The start of a conversation's newest message, for an excerpt annotation.
    Rows show it on one clamped line, so the rest of the body is not fetched."""
    return Subquery(
        Message.objects.filter(conversation=OuterRef("pk"))
        .order_by("-created_at", "-id")
        .annotate(excerpt=Left("body", MESSAGE_EXCERPT_LENGTH))
        .values("excerpt")[:1]
    )


def recent_conversations_for(user: User, limit: int) -> QuerySet[Conversation]:
    """The user's newest conversations with an excerpt, for the messages panel."""
    return inbox_for(user).annotate(last_message_body=last_message_body_subquery())[
        :limit
    ]


def unread_conversation_count(user: User) -> int:
    """How many conversations hold a message the user has not been shown."""
    return inbox_for(user).filter(Q(is_unread=True)).count()


def other_participant(conversation: Conversation, viewer: User) -> User | None:
    """The participant who is not ``viewer``; None once that account was deleted.

    Reads the prefetched ``other_participants`` rows when the conversation came
    from a query that loaded them, else makes one query.
    """
    prefetched: list[ConversationParticipant] | None = getattr(
        conversation, "other_participants", None
    )
    if prefetched is not None:
        return prefetched[0].user if prefetched else None
    row = conversation.participants.exclude(user=viewer).select_related("user").first()
    return row.user if row is not None else None


def reply_decision(*, viewer: User, conversation: Conversation) -> MessagingDecision:
    other = other_participant(conversation, viewer)
    if other is None:
        return MessagingDecision.refuse(MessagingRefusal.INACTIVE_USER)
    return get_messaging_policy().can_reply(
        sender=viewer,
        recipient=other,
        site=conversation.site,
        conversation=conversation,
    )


def reply_decisions(
    *, viewer: User, conversations: Sequence[Conversation]
) -> dict[UUID, MessagingDecision]:
    """``reply_decision`` for each conversation, keyed by pk, in one policy call.

    A conversation whose other participant was deleted refuses without asking
    the policy; the rest go to the policy together, so the number of queries does
    not follow the number of conversations.
    """
    decisions: dict[UUID, MessagingDecision] = {}
    pairs: list[tuple[Conversation, User]] = []
    for conversation in conversations:
        other = other_participant(conversation, viewer)
        if other is None:
            decisions[conversation.pk] = MessagingDecision.refuse(
                MessagingRefusal.INACTIVE_USER
            )
        else:
            pairs.append((conversation, other))
    if pairs:
        decisions.update(
            get_messaging_policy().can_reply_many(
                sender=viewer, pairs=pairs, site=pairs[0][0].site
            )
        )
    return decisions


def mark_conversation_read(
    *, user: User, conversation: Conversation, up_to: datetime
) -> bool:
    """Advance the user's read marker to ``up_to``; it never moves backwards.

    Returns whether the marker moved, so a caller can tell the page its unread
    counts changed.
    """
    moved = ConversationParticipant.objects.filter(
        Q(last_read_at__isnull=True) | Q(last_read_at__lt=up_to),
        conversation=conversation,
        user=user,
    ).update(last_read_at=up_to)
    return moved > 0


def _has_unread_incoming(conversation: Conversation, user: User) -> bool:
    """Whether a message from someone else is newer than the user's read marker."""
    last_read_at = (
        ConversationParticipant.objects.filter(conversation=conversation, user=user)
        .values_list("last_read_at", flat=True)
        .first()
    )
    incoming = Message.objects.filter(conversation=conversation).exclude(sender=user)
    if last_read_at is not None:
        incoming = incoming.filter(created_at__gt=last_read_at)
    return incoming.exists()


def normalise_body(body: str) -> str:
    return body.replace("\r\n", "\n")


def _existing_send(
    conversation: Conversation, sender: User, client_key: UUID
) -> Message | None:
    return Message.objects.filter(
        conversation=conversation, sender=sender, client_key=client_key
    ).first()


def send_message(
    *,
    sender: User,
    body: str,
    client_key: UUID,
    site: Site,
    conversation: Conversation | None = None,
    recipient: User | None = None,
) -> SendResult:
    """Store ``body`` as a new message, or explain why it was not stored.

    Either ``conversation`` (a reply) or ``recipient`` (a first message, or a
    message to someone the sender may already have a conversation with) names
    where it goes. A ``client_key`` the sender already used in the conversation
    returns the original message.
    """
    body = normalise_body(body)
    if not body.strip():
        return SendResult(conversation=conversation, body_error=str(BLANK_BODY))
    if len(body) > config.MESSAGE_MAX_LENGTH:
        return SendResult(
            conversation=conversation,
            body_error=str(TOO_LONG_BODY % {"limit": config.MESSAGE_MAX_LENGTH}),
        )
    if conversation is None and recipient is not None:
        conversation = conversation_between(sender, recipient, site)
    if conversation is not None:
        repeat = _existing_send(conversation, sender, client_key)
        if repeat is not None:
            # A retry of a send that already landed is answered with the
            # original, whatever the policy says now.
            return SendResult(message=repeat, conversation=conversation)
        decision = reply_decision(viewer=sender, conversation=conversation)
    else:
        if recipient is None:
            raise ValueError("send_message needs a conversation or a recipient")
        decision = get_messaging_policy().can_start(
            sender=sender, recipient=recipient, site=site
        )
    if not decision.allowed:
        return SendResult(conversation=conversation, refusal=decision.reason)
    with transaction.atomic():
        if conversation is None:
            if recipient is None:
                raise ValueError("send_message needs a conversation or a recipient")
            conversation = get_or_create_conversation(
                user_a=sender, user_b=recipient, site=site
            )
        locked = Conversation.objects.select_for_update().get(pk=conversation.pk)
        # A same-key send may have committed while this one waited for the lock.
        repeat = _existing_send(locked, sender, client_key)
        if repeat is not None:
            return SendResult(message=repeat, conversation=locked)
        message = Message.objects.create(
            site=site,
            conversation=locked,
            sender=sender,
            body=body,
            client_key=client_key,
        )
        locked.last_message_at = message.created_at
        locked.save(update_fields=["last_message_at"])
        # The sender has read their own message, but not one that arrived
        # since they last looked: that stays unread until something shows it.
        if not _has_unread_incoming(locked, sender):
            mark_conversation_read(
                user=sender, conversation=locked, up_to=message.created_at
            )
    return SendResult(message=message, conversation=locked)


def _name_in_copy(other: User, email_pks: frozenset[int]) -> MessagingName:
    """The first name, or for someone without one what messaging shows."""
    first_name = other.first_name.strip()
    if first_name:
        return MessagingName(first_name)
    return messaging_name(other, email_visible=other.pk in email_pks)


def refusal_alert_copy(
    refusal: MessagingRefusal | None,
    other: User | None,
    *,
    email_pks: frozenset[int] = frozenset(),
) -> str:
    """The line shown above a composer whose send was refused."""
    if other is None:
        return str(
            _(
                "Not sent. This conversation can't take new messages. "
                "Your text is still in the box."
            )
        )
    name = _name_in_copy(other, email_pks)
    if name.hidden:
        # The name opens the sentence below, where a lowercase "this person"
        # reads wrong. This line says the same thing with a capital.
        return unreachable_recipient_alert_copy()
    return str(
        _(
            "Not sent. %(name)s can't receive messages from you here. "
            "Your text is still in the box."
        )
        % {"name": name.text}
    )


def unreachable_recipient_alert_copy() -> str:
    """The refusal line for a recipient the sender isn't offered.

    It names no one, so it reads the same whoever the posted id belongs to.
    """
    return str(
        _(
            "Not sent. This person can't receive messages from you here. "
            "Your text is still in the box."
        )
    )


def closed_note_refusal(
    reason: MessagingRefusal | None, other: User | None
) -> MessagingRefusal | None:
    """The refusal the closed note states outright, or None where its wording is
    neutral: a deactivated or deleted account must not show in the page source."""
    if other is not None and reason in (
        MessagingRefusal.CLOSED_BY_CONFIGURATION,
        MessagingRefusal.NO_RELATIONSHIP,
    ):
        return reason
    return None


def closed_note_copy(
    reason: MessagingRefusal | None,
    other: User | None,
    *,
    email_pks: frozenset[int] = frozenset(),
) -> tuple[str, str]:
    """The heading and body of the note that stands in for a closed thread's composer."""
    heading = str(_("Replies are closed"))
    named = closed_note_refusal(reason, other)
    if other is not None and named is not None:
        name = _name_in_copy(other, email_pks).in_sentence
        if named == MessagingRefusal.CLOSED_BY_CONFIGURATION:
            body = _(
                "Messaging between you and %(name)s is closed here. "
                "You can both still read this conversation."
            )
        else:
            body = _(
                "You can no longer message %(name)s from here. "
                "You can both still read this conversation."
            )
        return heading, str(body % {"name": name})
    return heading, str(
        _("This conversation can't take new messages. You can still read it.")
    )


def encode_cursor(message: Message) -> str:
    """A position in the thread, safe to carry in a query string with ``|urlencode``."""
    return f"{message.created_at.isoformat()}~{message.pk}"


def decode_cursor(value: str) -> tuple[datetime, UUID] | None:
    """The position ``value`` names, or None when it is not a cursor."""
    stamp, separator, raw_pk = value.rpartition("~")
    if not separator:
        return None
    try:
        return datetime.fromisoformat(stamp), UUID(raw_pk)
    except ValueError:
        return None


def _message_page(
    conversation: Conversation,
    *,
    before: tuple[datetime, UUID] | None = None,
    after: tuple[datetime, UUID] | None = None,
    limit: int,
) -> list[Message]:
    """Up to ``limit`` messages strictly before or after a position, nearest first.

    Ordered by ``(created_at, id)`` so messages sharing a timestamp keep a
    stable order and a keyset position never skips or repeats one. With
    neither bound the newest messages are returned. ``before`` and ``after``
    are exclusive of the message at the position.
    """
    queryset = Message.objects.filter(conversation=conversation).select_related(
        "sender"
    )
    if before is not None:
        stamp, pk = before
        queryset = queryset.filter(
            Q(created_at__lt=stamp) | Q(created_at=stamp, id__lt=pk)
        )
    if after is not None:
        stamp, pk = after
        queryset = queryset.filter(
            Q(created_at__gt=stamp) | Q(created_at=stamp, id__gt=pk)
        )
    ordering = ("created_at", "id") if after is not None else ("-created_at", "-id")
    return list(queryset.order_by(*ordering)[:limit])


def _page_with_more(
    conversation: Conversation, before: tuple[datetime, UUID] | None
) -> tuple[list[Message], bool]:
    """A page of messages oldest first, and whether older ones remain.

    One row beyond the page size is fetched to learn whether more exist.
    """
    fetched = _message_page(
        conversation, before=before, limit=config.MESSAGE_PAGE_SIZE + 1
    )
    has_more = len(fetched) > config.MESSAGE_PAGE_SIZE
    page = fetched[: config.MESSAGE_PAGE_SIZE]
    page.reverse()
    return page, has_more


def latest_page(conversation: Conversation) -> tuple[list[Message], bool]:
    """The newest page of messages, oldest first, and whether older ones remain."""
    return _page_with_more(conversation, None)


def latest_messages(conversation: Conversation, limit: int) -> list[Message]:
    """The newest ``limit`` messages, oldest first."""
    messages = _message_page(conversation, limit=limit)
    messages.reverse()
    return messages


def page_before(
    conversation: Conversation, cursor: tuple[datetime, UUID]
) -> tuple[list[Message], bool]:
    """The page of messages just older than ``cursor``, oldest first, and whether more remain."""
    return _page_with_more(conversation, cursor)


# Sorts before every real message, so no cursor means "from the first message".
_START_OF_THREAD = (datetime.min.replace(tzinfo=UTC), UUID(int=0))


def messages_after(
    conversation: Conversation, cursor: tuple[datetime, UUID] | None
) -> list[Message]:
    """The messages strictly newer than ``cursor``, oldest first.

    At most one page is returned; a longer backlog arrives over the next polls,
    each of which moves the cursor to the last message it carried. ``None``
    starts from the first message of the thread.
    """
    return _message_page(
        conversation,
        after=cursor if cursor is not None else _START_OF_THREAD,
        limit=config.MESSAGE_PAGE_SIZE,
    )


def new_messages_announcement(count: int, sender_name: str) -> str:
    """The polite screen-reader line for messages that arrived while the thread was open."""
    return ngettext(
        "%(count)d new message from %(name)s",
        "%(count)d new messages from %(name)s",
        count,
    ) % {"count": count, "name": sender_name}


@dataclass(frozen=True, slots=True)
class MessageEntry:
    """A message with what its log entry shows around it."""

    message: Message
    show_day: bool
    show_sender: bool


def render_message_entries(
    messages: list[Message], previous: Message | None
) -> list[MessageEntry]:
    """Entries for ``messages`` (oldest first) judged against the message before them.

    A day separator shows when the local date differs from the previous
    message's, and the sender line shows when the sender or the day changes.
    ``previous`` is None for the first message of the thread.
    """
    entries: list[MessageEntry] = []
    for message in messages:
        if previous is None:
            show_day = show_sender = True
        else:
            show_day = _local_day(message) != _local_day(previous)
            show_sender = show_day or message.sender_id != previous.sender_id
        entries.append(MessageEntry(message, show_day, show_sender))
        previous = message
    return entries


def _local_day(message: Message) -> date:
    return timezone.localtime(message.created_at).date()


def entry_for_message(message: Message) -> MessageEntry:
    """The entry for one message, judged against the message just before it."""
    older = _message_page(
        message.conversation,
        before=(message.created_at, message.pk),
        limit=1,
    )
    return render_message_entries([message], older[0] if older else None)[0]


@dataclass(frozen=True, slots=True)
class RecipientSearch:
    """What the picker shows: grouped people, or a prompt to type more.

    ``email_pks`` names the people in the groups whose email the sender may see.
    """

    groups: list[RecipientGroup]
    truncated: bool = False
    needs_term: bool = False
    email_pks: frozenset[int] = frozenset()

    @property
    def count(self) -> int:
        return sum(len(group.users) for group in self.groups)


def has_recipients(user: User, site: Site) -> bool:
    """Whether the policy offers ``user`` anyone to message on ``site``."""
    return get_messaging_policy().recipients_for(sender=user, site=site).exists()


def has_conversation(user: User, site: Site) -> bool:
    """Whether ``user`` takes part in any conversation on ``site``.

    ``site`` is filtered explicitly because the site-aware manager narrows only
    inside a request.
    """
    return ConversationParticipant.objects.filter(site=site, user=user).exists()


def search_recipients(
    *,
    sender: User,
    site: Site,
    term: str,
    include_email: bool,
    candidates: QuerySet[User] | None = None,
    scope: Model | None = None,
) -> RecipientSearch:
    """Narrow the people ``sender`` may message to those matching ``term``.

    Only narrows ``candidates`` (default: everyone the policy offers the
    sender); a person outside them never appears, so a name the sender may not
    message looks the same as a name that does not exist. An empty term lists
    everyone, capped like a search; a typed term shorter than two characters
    asks for more. Results are capped at 20, with ``truncated`` set when more
    matched.

    A word may also match what the policy's ``cohort_condition`` adds. People
    whose own name or email matches every word come before the rest.

    ``include_email`` lets a word match an email address, and fills
    ``email_pks``, for the people the policy's ``email_condition`` covers.
    """
    policy = get_messaging_policy()
    if candidates is None:
        candidates = policy.recipients_for(sender=sender, site=site)
    term = term.strip()
    if term and len(term) < MIN_TERM_LENGTH:
        return RecipientSearch(groups=[], needs_term=True)
    email_visible = (
        policy.email_condition(sender=sender, site=site)
        if include_email
        else Q(pk__in=[])
    )

    def by_email(word: str) -> Q:
        return Q(email__icontains=word) & email_visible

    def by_email_or_cohort(word: str) -> Q:
        return by_email(word) | policy.cohort_condition(
            sender=sender, site=site, word=word
        )

    by_person = term_condition(term, include_email=False, or_word=by_email)
    matches_term = term_condition(term, include_email=False, or_word=by_email_or_cohort)
    found = candidates.filter(matches_term)
    order = ["first_name", "last_name", "pk"]
    if term:
        # People matched by their own name or email come first, so the limit
        # never drops one of them for a member of a matching cohort.
        found = found.annotate(
            through_cohort=Case(
                When(by_person, then=Value(False)),
                default=Value(True),
                output_field=BooleanField(),
            )
        )
        order.insert(0, "through_cohort")
    fetched = list(found.order_by(*order)[: PICKER_RESULT_LIMIT + 1])
    truncated = len(fetched) > PICKER_RESULT_LIMIT
    matches = fetched[:PICKER_RESULT_LIMIT]
    if not matches:
        return RecipientSearch(groups=[])
    groups = policy.group_recipients(
        sender=sender, site=site, recipients=matches, scope=scope, term=term
    )
    email_pks: frozenset[int] = frozenset()
    if include_email:
        email_pks = frozenset(
            candidates.filter(
                email_visible, pk__in=[user.pk for user in matches]
            ).values_list("pk", flat=True)
        )
    return RecipientSearch(groups=groups, truncated=truncated, email_pks=email_pks)

"""Direct-message views: the thread page and sending into it."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

from django.contrib.sites.models import Site
from django.core.exceptions import BadRequest
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from freedom_ls.accounts.models import User
from freedom_ls.comms.config import config
from freedom_ls.comms.messaging import (
    SendResult,
    closed_note_copy,
    closed_note_refusal,
    conversation_between,
    decode_cursor,
    encode_cursor,
    entry_for_message,
    has_recipients,
    inbox_for,
    last_message_body_subquery,
    latest_messages,
    latest_page,
    mark_conversation_read,
    messages_after,
    messaging_name,
    new_messages_announcement,
    other_participant,
    page_before,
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
from freedom_ls.comms.messaging_loader import get_messaging_policy
from freedom_ls.comms.messaging_policy import MessagingDecision
from freedom_ls.comms.models import Conversation, Message
from freedom_ls.comms.views import messaging_view
from freedom_ls.site_aware_models.models import get_cached_site

if TYPE_CHECKING:
    from django.db.models import QuerySet


# The composer's character counter appears this many characters before the limit.
COUNTER_MARGIN = 200

CONVERSATION_CHANGED = json.dumps({"conversationChanged": {}})

# The id of the region a quick-view composer swaps, which is also the value
# htmx sends in ``HX-Target`` when a send comes from there.
QUICK_VIEW_BOX_ID = "quick-view-message-box"

# How many conversations the header messages panel lists.
RECENT_CONVERSATION_COUNT = 5

# How many of the conversation's newest messages the quick-view box shows.
QUICK_VIEW_MESSAGE_COUNT = 3

# How many cohort chips the conversation header shows before the "+N" button.
HEADER_COHORT_COUNT = 2


def participant_conversation(request: HttpRequest, pk: UUID) -> Conversation:
    """The conversation ``pk`` if the signed-in user takes part in it, else 404.

    The site-aware manager hides another site's conversations, so a pk from
    another site is a 404 as well.
    """
    return cast(
        "Conversation", get_object_or_404(inbox_for(cast("User", request.user)), pk=pk)
    )


@dataclass(frozen=True, slots=True)
class InboxRow:
    conversation: Conversation
    other: User | None
    can_reply: bool


def inbox_rows(user: User) -> list[InboxRow]:
    conversations = list(
        inbox_for(user).annotate(last_message_body=last_message_body_subquery())
    )
    decisions = reply_decisions(viewer=user, conversations=conversations)
    return [
        InboxRow(
            conversation,
            other_participant(conversation, user),
            decisions[conversation.pk].allowed,
        )
        for conversation in conversations
    ]


def inbox_state(rows: list[InboxRow]) -> str:
    """A token that changes whenever a row would render differently.

    It covers each row's newest message, its unread flag and whether the
    viewer can reply, so a read marker moving or a conversation closing
    refreshes the list as well as a new message does.
    """
    parts = [
        f"{row.conversation.pk}:{row.conversation.last_message_at}:"
        f"{getattr(row.conversation, 'is_unread', False)}:{row.can_reply}"
        for row in rows
    ]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def _email_pks(request: HttpRequest, *people: User | None) -> frozenset[int]:
    return visible_email_pks(
        viewer=cast("User", request.user),
        site=cast("Site", get_cached_site(request)),
        users=[person for person in people if person is not None],
    )


def _inbox_context(
    request: HttpRequest,
    rows: list[InboxRow],
    *,
    current_pk: UUID | None = None,
    recipient: User | None = None,
) -> dict[str, object]:
    """What the conversation list needs. ``recipient`` is the person selected
    with no conversation yet, who gets a row of their own."""
    if recipient is not None:
        # They may have written first: their conversation then takes the place
        # of the row that stood for them.
        started = next((row for row in rows if row.other == recipient), None)
        if started is not None:
            current_pk, recipient = started.conversation.pk, None
    return {
        "inbox_rows": rows,
        "inbox_state": inbox_state(rows),
        "inbox_poll_seconds": config.MESSAGE_INBOX_POLL_SECONDS,
        "current_pk": current_pk,
        "selected_recipient": recipient,
        "email_pks": _email_pks(request, *(row.other for row in rows), recipient),
    }


def composer_context(
    *,
    client_key: UUID,
    draft: str = "",
    alert: str = "",
    conversation: Conversation | None = None,
    recipient: User | None = None,
    action_url: str | None = None,
    in_quick_view: bool = False,
    swap_target: str | None = None,
) -> dict[str, object]:
    """What the composer partial needs.

    A composer for an existing conversation posts to its ``send`` URL and
    appends the new message to the log. A composer for a first message posts to
    ``start`` with the recipient, and replaces itself when refused. ``action_url``
    posts somewhere else instead. ``in_quick_view`` makes the answer replace the quick-view
    box instead, so the drawer around it stays open. ``swap_target`` is the id
    of a host page's region that the answer replaces whole.
    """
    if action_url is None:
        if conversation is not None:
            action_url = reverse("conversations:send", kwargs={"pk": conversation.pk})
        else:
            action_url = reverse("conversations:start")
    return {
        "client_key": client_key,
        "draft": draft,
        "alert": alert,
        "max_length": config.MESSAGE_MAX_LENGTH,
        "counter_from": max(0, config.MESSAGE_MAX_LENGTH - COUNTER_MARGIN),
        "action_url": action_url,
        "recipient": recipient,
        "in_quick_view": in_quick_view,
        "swap_target": swap_target,
    }


def message_box_context(
    *,
    conversation: Conversation | None,
    other: User | None,
    client_key: UUID,
    draft: str = "",
    alert: str = "",
    recipient: User | None = None,
    email_pks: frozenset[int] = frozenset(),
) -> dict[str, object]:
    """What the quick-view message box partial needs.

    The box shows the conversation's newest messages and a composer. Without a
    conversation yet the composer starts one with ``recipient``.
    """
    messages = (
        latest_messages(conversation, QUICK_VIEW_MESSAGE_COUNT)
        if conversation is not None
        else []
    )
    return {
        "conversation": conversation,
        "other": other,
        "email_pks": email_pks,
        "box_entries": render_message_entries(messages, None),
        "composer": composer_context(
            client_key=client_key,
            draft=draft,
            alert=alert,
            conversation=conversation,
            recipient=recipient,
            in_quick_view=True,
        ),
    }


def _thread_page_context(conversation: Conversation) -> dict[str, object]:
    """The newest page of the thread as the partial renders it, and the cursor
    the load-earlier control needs."""
    shown, has_older = latest_page(conversation)
    return {
        "thread_messages": shown,
        "thread_entries": render_message_entries(shown, None),
        "older_cursor": encode_cursor(shown[0]) if has_older and shown else "",
    }


def read_only_thread_id(conversation: Conversation) -> str:
    """The id prefix of a read-only pane. Several can be open on one page."""
    return f"read-only-thread-{conversation.pk}"


def read_only_thread_context(
    conversation: Conversation,
    *,
    other: User | None,
    older_url: str,
    email_pks: frozenset[int] = frozenset(),
) -> dict[str, object]:
    """What the thread partial needs to show a conversation to someone who is
    not in it. Reads the latest page and nothing else: no read marker moves,
    no composer, no poll."""
    return {
        "conversation": conversation,
        "other": other,
        "email_pks": email_pks,
        "read_only": True,
        "thread_id": read_only_thread_id(conversation),
        "older_url": older_url,
        **_thread_page_context(conversation),
    }


def thread_context(
    request: HttpRequest,
    conversation: Conversation,
    *,
    email_pks: frozenset[int] = frozenset(),
) -> dict[str, object]:
    """What the thread partial needs, and marks the conversation read.

    The marker moves to the newest message on the page, not to now, so a message
    that lands between this render and the mark stays unread.
    """
    viewer = cast("User", request.user)
    other = other_participant(conversation, viewer)
    decision = reply_decision(viewer=viewer, conversation=conversation)
    page = _thread_page_context(conversation)
    shown = cast("list[Message]", page["thread_messages"])
    closed_heading, closed_body = ("", "")
    if not decision.allowed:
        closed_heading, closed_body = closed_note_copy(
            decision.reason, other, email_pks=email_pks
        )
    just_read = bool(shown) and mark_conversation_read(
        user=viewer, conversation=conversation, up_to=shown[-1].created_at
    )
    return {
        "conversation": conversation,
        "just_read": just_read,
        "other": other,
        "email_pks": email_pks,
        "decision": decision,
        "closed_heading": closed_heading,
        "closed_body": closed_body,
        "closed_refusal": closed_note_refusal(decision.reason, other),
        **page,
        "thread_cursor": encode_cursor(shown[-1]) if shown else "",
        "poll_url": reverse(
            "conversations:thread_poll", kwargs={"pk": conversation.pk}
        ),
        "thread_poll_seconds": config.MESSAGE_THREAD_POLL_SECONDS,
        "composer": composer_context(client_key=uuid4(), conversation=conversation),
        "page_size": config.MESSAGE_PAGE_SIZE,
        "back_url": reverse("conversations:inbox"),
    }


def _page_context(
    request: HttpRequest,
    current: Conversation | None = None,
    *,
    recipient: User | None = None,
) -> dict[str, object]:
    """What every render of the messages page needs beyond the thread itself."""
    return {
        **_inbox_context(
            request,
            inbox_rows(cast("User", request.user)),
            current_pk=current.pk if current is not None else None,
            recipient=recipient,
        ),
        "has_recipients": request_has_recipients(request),
    }


def _header_context(request: HttpRequest, other: User | None) -> dict[str, object]:
    """The chips beside the other person's name. A deleted user has none.

    For the views that render the messages page only: the pane embedded
    elsewhere draws no header.
    """
    if other is None:
        return {}
    policy = get_messaging_policy()
    viewer = cast("User", request.user)
    site = cast("Site", get_cached_site(request))
    names = policy.visible_cohort_names(viewer=viewer, other=other, site=site)
    return {
        "other_is_staff": policy.is_messaging_staff(user=other, site=site),
        "header_cohorts": names[:HEADER_COHORT_COUNT],
        "more_cohorts": names[HEADER_COHORT_COUNT:],
    }


@messaging_view
def thread(request: HttpRequest, pk: UUID) -> HttpResponse:
    conversation = participant_conversation(request, pk)
    other = other_participant(conversation, cast("User", request.user))
    context = thread_context(
        request, conversation, email_pks=_email_pks(request, other)
    )
    context.update(_page_context(request, conversation))
    context.update(_header_context(request, cast("User | None", context["other"])))
    return render(request, "comms/thread.html", context)


def _is_fragment_request(request: HttpRequest) -> bool:
    """Whether htmx wants a piece of the page rather than the whole of it.

    A history-restore request comes from htmx and needs the full page.
    """
    return (
        request.headers.get("HX-Request") == "true"
        and request.headers.get("HX-History-Restore-Request") != "true"
    )


@messaging_view
def inbox(request: HttpRequest) -> HttpResponse:
    """The messages page with no conversation selected, or the list alone for htmx.

    A history-restore request needs the full page.
    """
    context = _page_context(request)
    if _is_fragment_request(request):
        return render(
            request, "comms/partials/conversation_list.html#conversation-list", context
        )
    return render(request, "comms/thread.html", context)


_HAS_RECIPIENTS_ATTR = "_fls_has_recipients"


def request_has_recipients(request: HttpRequest) -> bool:
    """Whether the policy offers the request's user anyone to message, cached
    on the request so the header and the messages page share one answer."""
    cached: bool | None = getattr(request, _HAS_RECIPIENTS_ATTR, None)
    if cached is None:
        cached = has_recipients(
            cast("User", request.user), cast("Site", get_cached_site(request))
        )
        setattr(request, _HAS_RECIPIENTS_ATTR, cached)
    return cached


@messaging_view
def partial_inbox_poll(request: HttpRequest) -> HttpResponse:
    """The refreshed conversation list, or 204 when no row changed.

    The page sends the state token of the list it shows (``state``), the pk of
    the open thread (``current``), which keeps ``aria-current`` on that row, and
    the pk of a person selected with no conversation yet (``recipient``), which
    keeps their row. A missing or stale token re-renders the list.
    """
    viewer = cast("User", request.user)
    rows = inbox_rows(viewer)
    if request.GET.get("state") == inbox_state(rows):
        return HttpResponse(status=204)
    try:
        current_pk = UUID(request.GET.get("current", ""))
    except ValueError:
        current_pk = None
    context = _inbox_context(
        request, rows, current_pk=current_pk, recipient=_listed_recipient(request, rows)
    )
    context["has_recipients"] = request_has_recipients(request)
    body = render_to_string(
        "comms/partials/conversation_list.html#conversation-list", context, request
    )
    body += render_to_string(
        "comms/partials/inbox_state.html", {**context, "oob": True}, request
    )
    return HttpResponse(body)


def _listed_recipient(request: HttpRequest, rows: list[InboxRow]) -> User | None:
    """The person the list poll's ``recipient`` names, or None.

    Someone in one of the viewer's own rows is named whether or not the viewer
    may still start a conversation with them. Anyone else is named only when
    the sender is offered them.
    """
    try:
        pk = int(request.GET.get("recipient", ""))
    except ValueError:
        return None
    for row in rows:
        if row.other is not None and row.other.pk == pk:
            return row.other
    return _offered_recipients(request).filter(pk=pk).first()


def _quick_view_box_response(
    request: HttpRequest,
    result: SendResult,
    conversation: Conversation | None,
    draft: str,
    client_key: UUID,
    recipient: User | None,
) -> HttpResponse:
    """The answer to a send from the quick-view box: the box itself, replaced.

    A stored message answers 200 with the newest messages and a fresh composer,
    and tells the page the conversation changed. A refusal or body error answers
    422 with the box holding the draft and the reason. The request already
    targets the box, so no retarget header is needed and the drawer stays open.
    """
    viewer = cast("User", request.user)
    if result.message is not None:
        conversation = cast("Conversation", result.conversation)
        other = other_participant(conversation, viewer)
        context = message_box_context(
            conversation=conversation,
            other=other,
            client_key=uuid4(),
            email_pks=_email_pks(request, other),
        )
        response = HttpResponse(
            render_to_string("comms/partials/message_box.html", context, request)
        )
        response["HX-Trigger"] = CONVERSATION_CHANGED
        return response
    other = (
        recipient if conversation is None else other_participant(conversation, viewer)
    )
    email_pks = _email_pks(request, other)
    context = message_box_context(
        conversation=conversation,
        other=other,
        client_key=client_key,
        draft=draft,
        alert=result.body_error
        or refusal_alert_copy(result.refusal, other, email_pks=email_pks),
        recipient=recipient,
        email_pks=email_pks,
    )
    return HttpResponse(
        render_to_string("comms/partials/message_box.html", context, request),
        status=422,
    )


def unreachable_recipient_response(request: HttpRequest) -> HttpResponse:
    """A 422 for a recipient the sender isn't offered, the same whoever the pk is.

    Only the composer's alert is replaced, so the draft and the name already
    on screen stay put and nothing here says who the pk belongs to.
    """
    response = HttpResponse(
        render_to_string(
            "comms/partials/composer.html#error",
            {"composer": {"alert": unreachable_recipient_alert_copy()}},
            request,
        ),
        status=422,
    )
    response["HX-Retarget"] = "#composer-error"
    response["HX-Reswap"] = "outerHTML"
    return response


def _open_thread_response(
    request: HttpRequest, conversation: Conversation
) -> HttpResponse:
    """Take the browser to the conversation's thread: a redirect for a plain
    request, a 204 with HX-Redirect for htmx so the whole page loads. HX-Location
    only swaps the body, which skips the page setup a full load runs."""
    thread_url = reverse("conversations:thread", kwargs={"pk": conversation.pk})
    if request.headers.get("HX-Request") != "true":
        return redirect(thread_url)
    response = HttpResponse(status=204)
    response["HX-Redirect"] = thread_url
    return response


def _send_response(
    request: HttpRequest,
    result: SendResult,
    conversation: Conversation | None,
    draft: str,
    client_key: UUID,
    recipient: User | None = None,
) -> HttpResponse:
    """The answer to a send, shared by every view that posts a message.

    A stored message in an existing thread answers with every entry newer than
    the page's cursor (``after``), so a message that arrived since the last
    poll is not skipped, plus a fresh composer swapped in out of band. Without
    a cursor it answers with the new message's entry alone. A first message (``recipient`` set)
    answers by loading the new thread. A refusal or body error answers 422 with
    the composer holding the draft, the same key and the reason; the retarget
    headers point the global 422 swap at the composer instead of the log.
    """
    viewer = cast("User", request.user)
    is_htmx = request.headers.get("HX-Request") == "true"
    if is_htmx and request.headers.get("HX-Target") == QUICK_VIEW_BOX_ID:
        return _quick_view_box_response(
            request, result, conversation, draft, client_key, recipient
        )
    if result.message is not None:
        sent_to = cast("Conversation", result.conversation)
        if not is_htmx or recipient is not None:
            return _open_thread_response(request, sent_to)
        other = other_participant(sent_to, viewer)
        email_pks = _email_pks(request, other)
        cursor = decode_cursor(request.POST.get("after", ""))
        new = messages_after(sent_to, cursor) if cursor is not None else []
        if new:
            body, _ = _appended_entries(
                request, sent_to, new, cursor, email_pks=email_pks
            )
        else:
            body = render_to_string(
                "comms/partials/message_entry.html",
                {
                    "entry": entry_for_message(result.message),
                    "conversation": sent_to,
                    "email_pks": email_pks,
                },
                request,
            )
            body += render_to_string(
                "comms/partials/thread_cursor.html",
                {"thread_cursor": encode_cursor(result.message), "oob": True},
                request,
            )
        body += render_to_string(
            "comms/partials/composer.html",
            {
                "conversation": sent_to,
                "other": other,
                "email_pks": email_pks,
                "composer": composer_context(client_key=uuid4(), conversation=sent_to),
                "oob": True,
            },
            request,
        )
        response = HttpResponse(body)
        response["HX-Trigger"] = CONVERSATION_CHANGED
        return response

    other = (
        recipient if conversation is None else other_participant(conversation, viewer)
    )
    email_pks = _email_pks(request, other)
    alert = result.body_error or refusal_alert_copy(
        result.refusal, other, email_pks=email_pks
    )
    composer = composer_context(
        client_key=client_key,
        draft=draft,
        alert=alert,
        conversation=conversation,
        recipient=recipient,
    )
    if not is_htmx and conversation is None:
        return _selected_recipient_page(
            request, cast("User", recipient), composer, status=422
        )
    context = {
        "conversation": conversation,
        "other": other,
        "email_pks": email_pks,
        "recipient": recipient,
        "composer": composer,
    }
    if not is_htmx:
        conversation = cast("Conversation", conversation)
        return render(
            request,
            "comms/thread.html",
            {
                **thread_context(request, conversation, email_pks=email_pks),
                **context,
                # After ``context``: the list's answer covers every row.
                **_page_context(request, conversation),
                **_header_context(request, other),
            },
            status=422,
        )
    response = HttpResponse(
        render_to_string("comms/partials/composer.html", context, request),
        status=422,
    )
    response["HX-Retarget"] = "#composer"
    response["HX-Reswap"] = "outerHTML"
    return response


@messaging_view
@require_POST
def send(request: HttpRequest, pk: UUID) -> HttpResponse:
    conversation = participant_conversation(request, pk)
    client_key = posted_client_key(request)
    draft = request.POST.get("body", "")
    site = cast("Site", get_cached_site(request))
    result = send_message(
        sender=cast("User", request.user),
        body=draft,
        client_key=client_key,
        site=site,
        conversation=conversation,
    )
    return _send_response(request, result, conversation, draft, client_key)


def posted_client_key(request: HttpRequest) -> UUID:
    """The send's ``client_key`` from the POST body; a 400 when it is not a UUID."""
    try:
        return UUID(request.POST.get("client_key", ""))
    except ValueError:
        raise BadRequest("client_key must be a UUID") from None


def recipient_pk(raw: str | None) -> int:
    """A posted or queried recipient id; a 404 when it is not an integer."""
    try:
        return int(raw or "")
    except ValueError:
        raise Http404("recipient must be a user id") from None


def _offered_recipients(request: HttpRequest) -> QuerySet[User]:
    site = cast("Site", get_cached_site(request))
    return get_messaging_policy().recipients_for(
        sender=cast("User", request.user), site=site
    )


def _picker_context(request: HttpRequest, term: str) -> dict[str, object]:
    """What the picker partial needs: the search outcome and the URLs it links to.

    Only a sender who is messaging staff may search by email and see addresses,
    and only those the policy's ``email_condition`` covers.
    """
    site = cast("Site", get_cached_site(request))
    sender = cast("User", request.user)
    include_email = get_messaging_policy().is_messaging_staff(user=sender, site=site)
    search = search_recipients(
        sender=sender,
        site=site,
        term=term,
        include_email=include_email,
    )
    return {
        "search": search,
        "email_pks": search.email_pks,
        "term": term.strip(),
        "include_email": include_email,
        "search_url": reverse("conversations:recipient_search"),
        "choose_url": reverse("conversations:start"),
    }


def _new_message_dialog(request: HttpRequest) -> HttpResponse:
    """The recipient search: the dialog alone for htmx, otherwise the messages
    page with the dialog already open."""
    is_fragment = _is_fragment_request(request)
    context = {
        **_picker_context(request, request.GET.get("q", "")),
        # Where the close controls lead when the server renders the dialog
        # open. In the htmx fragment they are buttons.
        "close_url": "" if is_fragment else reverse("conversations:inbox"),
    }
    if is_fragment:
        return render(request, "comms/modal/new_message.html", context)
    dialog = render_to_string("comms/modal/new_message.html", context, request)
    return render(
        request,
        "comms/thread.html",
        # The framework's modal host draws this open, and the site header and
        # the page's columns become inert behind it.
        {**_page_context(request), "main": {"server_modal_html": dialog}},
    )


def _selected_recipient_page(
    request: HttpRequest,
    recipient: User,
    composer: dict[str, object],
    *,
    status: int = 200,
) -> HttpResponse:
    """The messages page with a person selected who has no conversation yet:
    an empty thread with them, which nothing stores until a message is sent."""
    context = {
        **_page_context(request, recipient=recipient),
        **_header_context(request, recipient),
        "recipient": recipient,
        "other": recipient,
        "decision": MessagingDecision.allow(),
        "composer": composer,
        "poll_url": f"{reverse('conversations:start_poll')}?recipient={recipient.pk}",
        "thread_poll_seconds": config.MESSAGE_THREAD_POLL_SECONDS,
        "back_url": reverse("conversations:inbox"),
    }
    return render(request, "comms/thread.html", context, status=status)


def _start_get(request: HttpRequest) -> HttpResponse:
    raw = request.GET.get("recipient")
    if raw is None:
        return _new_message_dialog(request)
    recipient = get_object_or_404(_offered_recipients(request), pk=recipient_pk(raw))
    site = cast("Site", get_cached_site(request))
    existing = conversation_between(cast("User", request.user), recipient, site)
    if existing is not None:
        # One conversation per pair: choosing the person again opens it.
        return _open_thread_response(request, existing)
    return _selected_recipient_page(
        request,
        recipient,
        composer_context(client_key=uuid4(), recipient=recipient),
    )


def _start_post(request: HttpRequest) -> HttpResponse:
    client_key = posted_client_key(request)
    draft = request.POST.get("body", "")
    site = cast("Site", get_cached_site(request))
    recipient = (
        _offered_recipients(request)
        .filter(pk=recipient_pk(request.POST.get("recipient")))
        .first()
    )
    if recipient is None:
        if request.headers.get("HX-Request") != "true":
            # A full page can't keep the draft without naming the person.
            raise Http404("recipient not offered")
        return unreachable_recipient_response(request)
    result = send_message(
        sender=cast("User", request.user),
        body=draft,
        client_key=client_key,
        site=site,
        recipient=recipient,
    )
    return _send_response(request, result, None, draft, client_key, recipient=recipient)


@messaging_view
@require_http_methods(["GET", "POST"])
def start(request: HttpRequest) -> HttpResponse:
    """A new message: the recipient search, or a chosen person's empty thread."""
    if request.method == "POST":
        return _start_post(request)
    return _start_get(request)


@messaging_view
def partial_recent_conversations(request: HttpRequest) -> HttpResponse:
    """The messages panel's content: the newest conversations, loaded when the panel opens."""
    viewer = cast("User", request.user)
    conversations = list(recent_conversations_for(viewer, RECENT_CONVERSATION_COUNT))
    rows = [
        (conversation, other_participant(conversation, viewer))
        for conversation in conversations
    ]
    return render(
        request,
        "comms/partials/messages_panel.html",
        {
            "rows": rows,
            "has_recipients": request_has_recipients(request),
            "email_pks": _email_pks(request, *(other for _, other in rows)),
        },
    )


@messaging_view
def partial_unread_badge(request: HttpRequest) -> HttpResponse:
    """The header Messages badge content: the sr-only label and the count."""
    return render(
        request,
        "comms/partials/unread_badge.html",
        {"unread_count": unread_conversation_count(cast("User", request.user))},
    )


@messaging_view
def partial_recipient_search(request: HttpRequest) -> HttpResponse:
    """The picker's result list for the typed term, without a page around it."""
    return render(
        request,
        "comms/partials/recipient_picker.html#results",
        _picker_context(request, request.GET.get("q", "")),
    )


def _boundary_message(
    conversation: Conversation, cursor: tuple[datetime, UUID] | None
) -> Message | None:
    """The message a cursor names, which new entries are laid out against."""
    if cursor is None:
        return None
    return cast(
        "Message | None",
        Message.objects.filter(
            conversation=conversation, pk=cursor[1], created_at=cursor[0]
        )
        .select_related("sender")
        .first(),
    )


def older_page_response(
    request: HttpRequest,
    conversation: Conversation,
    cursor: tuple[datetime, UUID],
    *,
    older_url: str | None = None,
    thread_id: str = "thread",
    email_pks: frozenset[int] = frozenset(),
) -> HttpResponse:
    """The page of messages older than ``cursor``, for prepending to the log.

    The first message already on screen is re-rendered out of band, because
    its day separator and sender line depend on what now sits above it. The
    load-earlier control is replaced out of band with the next cursor, or with
    nothing once no older message exists; ``older_url`` is the address that
    control fetches from when it is not the participant's own, and
    ``thread_id`` the id prefix of the pane it belongs to.
    """
    older, has_more = page_before(conversation, cursor)
    boundary_message = _boundary_message(conversation, cursor)
    body = ""
    for entry in render_message_entries(older, None):
        body += render_to_string(
            "comms/partials/message_entry.html",
            {"entry": entry, "email_pks": email_pks},
            request,
        )
    if older and boundary_message is not None:
        body += render_to_string(
            "comms/partials/message_entry.html",
            {
                "entry": render_message_entries([boundary_message], older[-1])[0],
                "email_pks": email_pks,
                "oob": True,
            },
            request,
        )
    body += render_to_string(
        "comms/partials/thread_older.html",
        {
            "conversation": conversation,
            "older_cursor": encode_cursor(older[0]) if has_more and older else "",
            "older_url": older_url,
            "thread_id": thread_id,
            "oob": True,
        },
        request,
    )
    return HttpResponse(body)


@messaging_view
def partial_thread_older(request: HttpRequest, pk: UUID) -> HttpResponse:
    """The page of messages older than ``?before=``, for prepending to the log."""
    conversation = participant_conversation(request, pk)
    cursor = decode_cursor(request.GET.get("before", ""))
    if cursor is None:
        return HttpResponseBadRequest("before must be a cursor")
    other = other_participant(conversation, cast("User", request.user))
    return older_page_response(
        request, conversation, cursor, email_pks=_email_pks(request, other)
    )


def _incoming_announcement(
    incoming: list[Message], *, email_pks: frozenset[int] = frozenset()
) -> str:
    sender = incoming[-1].sender
    name = (
        messaging_name(sender, email_visible=sender.pk in email_pks).in_sentence
        if sender is not None
        else "Deleted user"
    )
    return new_messages_announcement(len(incoming), name)


def _appended_entries(
    request: HttpRequest,
    conversation: Conversation,
    new: list[Message],
    cursor: tuple[datetime, UUID] | None,
    *,
    email_pks: frozenset[int] = frozenset(),
) -> tuple[str, bool]:
    """Log entries for ``new``, which follow the message ``cursor`` names.

    The cursor moves out of band to the last of them. When some came from the
    other participant, the thread is marked read up to the last one and the
    screen-reader announcement is swapped in; the flag says whether it was.
    """
    viewer = cast("User", request.user)
    body = ""
    for entry in render_message_entries(new, _boundary_message(conversation, cursor)):
        body += render_to_string(
            "comms/partials/message_entry.html",
            {"entry": entry, "email_pks": email_pks},
            request,
        )
    body += render_to_string(
        "comms/partials/thread_cursor.html",
        {"thread_cursor": encode_cursor(new[-1]), "oob": True},
        request,
    )
    incoming = [message for message in new if message.sender_id != viewer.pk]
    if not incoming:
        return body, False
    mark_conversation_read(
        user=viewer, conversation=conversation, up_to=new[-1].created_at
    )
    body += render_to_string(
        "comms/partials/thread_status.html",
        {
            "announcement": _incoming_announcement(incoming, email_pks=email_pks),
            "oob": True,
        },
        request,
    )
    return body, True


def _thread_poll_response(
    request: HttpRequest, conversation: Conversation
) -> HttpResponse:
    """What changed in the thread since the page's cursor, or 204 for nothing.

    The page sends its newest cursor, whether its composer is the form
    (``composer=open``) or the closed note, and whether the form holds typed
    text (``draft=1``). New messages answer as entries to append, with the
    cursor out of band. Incoming ones mark the thread read and carry the
    screen-reader announcement. When the policy's decision no longer matches
    the composer on screen, the other one is swapped in, unless a draft sits in
    the form: replacing it would throw the text away.
    """
    raw_cursor = request.GET.get("after", "")
    cursor = decode_cursor(raw_cursor)
    if raw_cursor and cursor is None:
        return HttpResponseBadRequest("after must be a cursor")
    viewer = cast("User", request.user)
    other = other_participant(conversation, viewer)
    new = messages_after(conversation, cursor)
    decision = reply_decision(viewer=viewer, conversation=conversation)
    flipped = decision.allowed != (request.GET.get("composer") == "open")
    if not new and not flipped:
        return HttpResponse(status=204)

    email_pks = _email_pks(request, other)
    body = ""
    announce = False
    if new:
        body, announce = _appended_entries(
            request, conversation, new, cursor, email_pks=email_pks
        )
    if flipped and request.GET.get("draft") == "0":
        if decision.allowed:
            body += render_to_string(
                "comms/partials/composer.html",
                {
                    "conversation": conversation,
                    "other": other,
                    "email_pks": email_pks,
                    "composer": composer_context(
                        client_key=uuid4(), conversation=conversation
                    ),
                    "oob": True,
                },
                request,
            )
        else:
            heading, note = closed_note_copy(
                decision.reason, other, email_pks=email_pks
            )
            body += render_to_string(
                "comms/partials/closed_note.html",
                {
                    "closed_heading": heading,
                    "closed_body": note,
                    "closed_refusal": closed_note_refusal(decision.reason, other),
                    "oob": True,
                },
                request,
            )
    response = HttpResponse(body)
    if announce:
        response["HX-Trigger"] = CONVERSATION_CHANGED
    return response


@messaging_view
def partial_thread_poll(request: HttpRequest, pk: UUID) -> HttpResponse:
    """The poll of an open thread."""
    return _thread_poll_response(request, participant_conversation(request, pk))


@messaging_view
def partial_start_poll(request: HttpRequest) -> HttpResponse:
    """The thread poll of a page opened before the pair had a conversation.

    204 until there is one, the same for every pk, so the answer never says
    whether a person exists.
    """
    other = User.objects.filter(pk=recipient_pk(request.GET.get("recipient"))).first()
    site = cast("Site", get_cached_site(request))
    conversation = (
        conversation_between(cast("User", request.user), other, site)
        if other is not None
        else None
    )
    if conversation is None:
        return HttpResponse(status=204)
    return _thread_poll_response(request, conversation)

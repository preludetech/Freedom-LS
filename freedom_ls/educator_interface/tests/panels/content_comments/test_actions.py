"""Replying to, resolving and reopening a comment from the Content comments quick view."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import cast

import pytest
from lxml import html

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.http import HttpResponse
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_comments.models import (
    ContentComment,
    ContentCommentReply,
    ContentCommentStatusChange,
)
from freedom_ls.content_comments.services import resolve_comment
from freedom_ls.educator_interface.events import CONTENT_COMMENTS_CHANGED
from freedom_ls.educator_interface.tests.helpers import _interface_url
from freedom_ls.form_engine.enums import FormStrategy
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_site_role

pytestmark = pytest.mark.django_db

HTMX = {"HTTP_HX_REQUEST": "true"}


def _client_with_role(
    role: str, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    user = UserFactory(staff=True)
    assign_site_role(user, role)
    return logged_in_client(user)


@pytest.fixture
def content_maintainer(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    return _client_with_role("content_maintainer", logged_in_client)


@pytest.fixture
def site_admin(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    return _client_with_role("site_admin", logged_in_client)


@pytest.fixture
def organisation() -> Organisation:
    return cast(Organisation, OrganisationFactory())


def _reply(
    client: Client,
    organisation: Organisation,
    comment: ContentComment,
    text: str,
    **headers: str,
) -> HttpResponse:
    url = _interface_url(
        organisation.slug, "content-comments/__actions/reply_to_content_comment"
    )
    return cast(
        HttpResponse,
        client.post(url, {"comment": str(comment.pk), "body": text}, **headers),
    )


def test_a_reply_is_saved_without_an_organisation_and_logged_once(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()

    response = _reply(content_maintainer, organisation, comment, "Fixed.", **HTMX)

    (reply,) = ContentCommentReply.objects.filter(comment=comment)
    entries = AuditLogEntry.objects.filter(action="content_comment.replied")
    assert [
        response.status_code,
        reply.text,
        reply.organisation,
        [entry.organisation for entry in entries],
    ] == [200, "Fixed.", None, [None]]


def test_the_answer_is_the_thread_with_the_new_reply(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()

    content = _reply(
        content_maintainer, organisation, comment, "Fixed.", **HTMX
    ).content.decode()

    assert ['id="quick-view-message-box"' in content, "Fixed." in content] == [
        True,
        True,
    ]


def test_the_answer_triggers_the_comments_changed_event(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()

    response = _reply(content_maintainer, organisation, comment, "Fixed.", **HTMX)

    assert json.loads(response["HX-Trigger"]) == {
        CONTENT_COMMENTS_CHANGED: {"ids": [str(comment.pk)]}
    }


@pytest.mark.parametrize("text", ["", "   "])
def test_an_empty_reply_is_refused_with_the_required_message_and_saves_nothing(
    content_maintainer: Client, organisation: Organisation, text: str
):
    comment = ContentCommentFactory()

    response = _reply(content_maintainer, organisation, comment, text, **HTMX)

    assert [
        response.status_code,
        response.context["box"].has_error("body", code="required"),
        ContentCommentReply.objects.count(),
    ] == [422, True, 0]


def test_a_reply_over_the_limit_is_refused_and_keeps_the_typed_text(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()

    response = _reply(content_maintainer, organisation, comment, "x" * 4001, **HTMX)

    assert [
        response.status_code,
        "x" * 4001 in response.content.decode(),
        ContentCommentReply.objects.count(),
    ] == [422, True, 0]


def test_a_reply_to_a_quiz_comment_by_a_site_admin_is_a_404(
    site_admin: Client, organisation: Organisation
):
    quiz = FormFactory(strategy=FormStrategy.QUIZ)
    comment = ContentCommentFactory(anchor=quiz, content_hash=content_hash(quiz))

    response = _reply(site_admin, organisation, comment, "Hello", **HTMX)

    assert [response.status_code, ContentCommentReply.objects.count()] == [404, 0]


def test_a_viewer_without_triage_gets_a_404(
    mock_site_context: Site,
    logged_in_client: Callable[[AbstractBaseUser], Client],
    organisation: Organisation,
):
    comment = ContentCommentFactory()
    client = logged_in_client(UserFactory(staff=True))

    response = _reply(client, organisation, comment, "Hello", **HTMX)

    assert [response.status_code, ContentCommentReply.objects.count()] == [404, 0]


def test_a_plain_post_saves_and_goes_back_to_the_list(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()

    response = _reply(content_maintainer, organisation, comment, "Fixed.")

    assert [
        response.status_code,
        response["Location"],
        ContentCommentReply.objects.count(),
    ] == [303, _interface_url(organisation.slug, "content-comments"), 1]


def _act(
    client: Client,
    organisation: Organisation,
    action: str,
    comment: ContentComment,
    text: str = "",
    **headers: str,
) -> HttpResponse:
    url = _interface_url(organisation.slug, f"content-comments/__actions/{action}")
    return cast(
        HttpResponse,
        client.post(url, {"comment": str(comment.pk), "body": text}, **headers),
    )


def _marked(response: HttpResponse, testid: str) -> list[html.HtmlElement]:
    """The elements of the answered thread that carry the hook `testid`."""
    document = html.fromstring(f"<div>{response.content.decode()}</div>")
    return list(document.cssselect(f"[data-testid='{testid}']"))


def _resolve(client: Client, organisation: Organisation, comment, text: str = ""):
    return _act(client, organisation, "resolve_content_comment", comment, text, **HTMX)


def _reopen(client: Client, organisation: Organisation, comment, text: str = ""):
    return _act(client, organisation, "reopen_content_comment", comment, text, **HTMX)


def test_reply_and_resolve_are_offered_together_under_an_open_comment(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()

    response = _reply(content_maintainer, organisation, comment, "Looking.", **HTMX)

    content = response.content.decode()
    assert [
        "reply_to_content_comment" in content,
        "resolve_content_comment" in content,
        "reopen_content_comment" in content,
    ] == [True, True, False]


def test_a_resolve_with_a_note_resolves_and_triggers_the_comments_changed_event(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()

    response = _resolve(content_maintainer, organisation, comment, "Fixed.")

    comment.refresh_from_db()
    assert [
        response.status_code,
        comment.status,
        ContentCommentStatusChange.objects.get().note,
        json.loads(response["HX-Trigger"]),
    ] == [
        200,
        ContentComment.Status.RESOLVED,
        "Fixed.",
        {CONTENT_COMMENTS_CHANGED: {"ids": [str(comment.pk)]}},
    ]


def test_a_resolve_with_an_empty_box_is_refused_and_saves_nothing(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()

    response = _resolve(content_maintainer, organisation, comment, "  ")

    comment.refresh_from_db()
    assert [
        response.status_code,
        response.context["box"].has_error("body", code="required"),
        comment.status,
        ContentCommentStatusChange.objects.count(),
    ] == [422, True, ContentComment.Status.OPEN, 0]


def test_a_resolve_note_over_the_limit_is_refused_and_keeps_the_typed_text(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()

    response = _resolve(content_maintainer, organisation, comment, "x" * 501)

    assert [
        response.status_code,
        response.context["box"].has_error("body", code="max_length"),
        "x" * 501 in response.content.decode(),
        ContentCommentStatusChange.objects.count(),
    ] == [422, True, True, 0]


def test_the_box_after_a_resolve_offers_only_reopen(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()

    content = _resolve(
        content_maintainer, organisation, comment, "Fixed."
    ).content.decode()

    assert [
        "reopen_content_comment" in content,
        "resolve_content_comment" in content.replace("reopen_content_comment", ""),
        "reply_to_content_comment" in content,
    ] == [True, False, False]


def test_a_resolve_after_a_resolve_is_refused(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()
    resolve_comment(comment=comment, note="Fixed.", changed_by=UserFactory())

    response = _resolve(content_maintainer, organisation, comment, "Again")

    assert response.status_code == 422


@pytest.mark.parametrize("note", ["", "It came back."])
def test_reopen_works_with_or_without_a_note(
    content_maintainer: Client, organisation: Organisation, note: str
):
    comment = ContentCommentFactory()
    resolve_comment(comment=comment, note="Fixed.", changed_by=UserFactory())

    response = _reopen(content_maintainer, organisation, comment, note)

    comment.refresh_from_db()
    assert [response.status_code, comment.status] == [200, ContentComment.Status.OPEN]


def test_the_box_after_a_reopen_offers_reply_and_resolve(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()
    resolve_comment(comment=comment, note="Fixed.", changed_by=UserFactory())

    content = _reopen(content_maintainer, organisation, comment).content.decode()

    assert [
        "reply_to_content_comment" in content,
        "resolve_content_comment" in content,
        "reopen_content_comment" in content,
    ] == [True, True, False]


def test_the_thread_shows_the_resolve_and_the_reopen_in_date_order(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()
    _resolve(content_maintainer, organisation, comment, "Fixed in v2.")

    response = _reopen(content_maintainer, organisation, comment, "Still wrong.")

    changes = _marked(response, "content-comment-status-change")
    content = response.content.decode()
    assert [
        [change.get("data-status") for change in changes],
        content.index("Fixed in v2.") < content.index("Still wrong."),
    ] == [[ContentComment.Status.RESOLVED, ContentComment.Status.OPEN], True]


def test_a_resolve_after_someone_else_resolved_is_refused_and_keeps_the_typed_text(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()
    resolve_comment(comment=comment, note="Their note.", changed_by=UserFactory())

    response = _resolve(content_maintainer, organisation, comment, "My note.")

    content = response.content.decode()
    assert [
        response.status_code,
        len(_marked(response, "content-comment-conflict")),
        "resolved" in response.context["conflict"],
        "Their note." in content,
        "My note." in content,
        ContentCommentStatusChange.objects.count(),
    ] == [422, 1, True, True, True, 1]


def test_a_reopen_after_someone_else_reopened_is_refused(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()

    response = _reopen(content_maintainer, organisation, comment, "My note.")

    content = response.content.decode()
    assert [
        response.status_code,
        len(_marked(response, "content-comment-conflict")),
        "reopened" in response.context["conflict"],
        "My note." in content,
    ] == [422, 1, True, True]


def test_a_reply_to_a_comment_resolved_in_the_meantime_is_handled_the_same_way(
    content_maintainer: Client, organisation: Organisation
):
    comment = ContentCommentFactory()
    resolve_comment(comment=comment, note="Their note.", changed_by=UserFactory())

    response = _reply(content_maintainer, organisation, comment, "My reply.", **HTMX)

    content = response.content.decode()
    assert [
        response.status_code,
        len(_marked(response, "content-comment-conflict")),
        "resolved" in response.context["conflict"],
        "My reply." in content,
        ContentCommentReply.objects.count(),
    ] == [422, 1, True, True, 0]


@pytest.mark.parametrize(
    ("resolved_first", "action", "status_code", "shown"),
    [
        (False, "resolve_content_comment", 200, ContentComment.Status.RESOLVED),
        (True, "reopen_content_comment", 200, ContentComment.Status.OPEN),
        (True, "resolve_content_comment", 422, ContentComment.Status.RESOLVED),
    ],
)
def test_the_answer_replaces_the_status_shown_above_the_thread(
    content_maintainer: Client,
    organisation: Organisation,
    resolved_first: bool,
    action: str,
    status_code: int,
    shown: ContentComment.Status,
):
    """The status in the quick view's facts sits outside the swapped thread
    and used to keep its old value."""
    comment = ContentCommentFactory()
    if resolved_first:
        resolve_comment(comment=comment, note="Their note.", changed_by=UserFactory())

    response = _act(
        content_maintainer, organisation, action, comment, "My note.", **HTMX
    )

    (status,) = html.fromstring(f"<div>{response.content.decode()}</div>").cssselect(
        "#content-comment-status[hx-swap-oob]"
    )
    assert [response.status_code, status.text_content().strip()] == [
        status_code,
        shown.label,
    ]


@pytest.mark.parametrize(
    "action", ["resolve_content_comment", "reopen_content_comment"]
)
def test_resolve_and_reopen_on_a_quiz_comment_by_a_site_admin_are_a_404(
    site_admin: Client, organisation: Organisation, action: str
):
    quiz = FormFactory(strategy=FormStrategy.QUIZ)
    comment = ContentCommentFactory(anchor=quiz, content_hash=content_hash(quiz))

    response = _act(site_admin, organisation, action, comment, "Note", **HTMX)

    assert [response.status_code, ContentCommentStatusChange.objects.count()] == [
        404,
        0,
    ]

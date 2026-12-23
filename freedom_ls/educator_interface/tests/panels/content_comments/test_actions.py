"""Replying to a comment from the Content comments quick view."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import cast

import pytest

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.http import HttpResponse
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_comments.models import ContentComment, ContentCommentReply
from freedom_ls.educator_interface.events import CONTENT_COMMENTS_CHANGED
from freedom_ls.educator_interface.tests.helpers import _interface_url
from freedom_ls.form_engine.enums import FormStrategy
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_site_role

pytestmark = pytest.mark.django_db

HTMX = {"HTTP_HX_REQUEST": "true"}
REQUIRED = "This field is required."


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
        client.post(url, {"comment": str(comment.pk), "text": text}, **headers),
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

    assert ['id="content-comment-thread"' in content, "Fixed." in content] == [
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
        REQUIRED in response.content.decode(),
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

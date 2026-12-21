"""Tests for the content comment admin."""

from __future__ import annotations

import pytest

from django.contrib import admin
from django.test import RequestFactory

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.factories import (
    ContentCommentFactory,
    ContentCommentReplyFactory,
)
from freedom_ls.content_comments.models import ContentComment, ContentCommentReply

pytestmark = pytest.mark.django_db


def test_the_admin_refuses_add_change_and_delete_even_for_a_superuser(
    mock_site_context,
):
    model_admin = admin.site._registry[ContentComment]
    request = RequestFactory().get("/")
    request.user = User(is_active=True, is_staff=True, is_superuser=True)
    comment = ContentCommentFactory()

    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request, comment)
    assert not model_admin.has_delete_permission(request, comment)
    assert model_admin.has_view_permission(request, comment)


def test_the_reply_admin_refuses_add_change_and_delete_even_for_a_superuser(
    mock_site_context,
):
    model_admin = admin.site._registry[ContentCommentReply]
    request = RequestFactory().get("/")
    request.user = User(is_active=True, is_staff=True, is_superuser=True)
    reply = ContentCommentReplyFactory()

    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request, reply)
    assert not model_admin.has_delete_permission(request, reply)
    assert model_admin.has_view_permission(request, reply)


def test_the_comment_admin_lists_its_replies_inline_without_edit_rights(
    mock_site_context,
):
    model_admin = admin.site._registry[ContentComment]
    request = RequestFactory().get("/")
    request.user = User(is_active=True, is_staff=True, is_superuser=True)
    comment = ContentCommentFactory()

    (inline,) = model_admin.get_inline_instances(request, comment)

    assert inline.model is ContentCommentReply
    assert not inline.has_add_permission(request, comment)
    assert not inline.has_change_permission(request, comment)
    assert not inline.has_delete_permission(request, comment)

"""Tests for the content comment admin."""

from __future__ import annotations

import pytest

from django.contrib import admin
from django.test import RequestFactory

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_comments.models import ContentComment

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

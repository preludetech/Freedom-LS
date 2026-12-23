"""The Content comments list: what its rows show and how they sort."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

import lxml.html
import pytest

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _interface_url,
    _visible_text,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_site_role

pytestmark = pytest.mark.django_db


@pytest.fixture
def content_maintainer(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    user = UserFactory(staff=True)
    assign_site_role(user, "content_maintainer")
    return logged_in_client(user)


def _document(client: Client, query: str = "") -> lxml.html.HtmlElement:
    organisation = OrganisationFactory()
    return _get_document(
        client, _interface_url(organisation.slug, "content-comments") + query
    )


def _rows(document: lxml.html.HtmlElement) -> list[str]:
    return [_visible_text(row) for row in document.cssselect("tbody tr")]


def test_the_newest_comment_is_listed_first(content_maintainer: Client):
    older = ContentCommentFactory(text="Older remark")
    newer = ContentCommentFactory(text="Newer remark")
    older.created_at = timezone.now() - timedelta(days=3)
    older.save(update_fields=["created_at"])
    assert newer.created_at > older.created_at

    rows = _rows(_document(content_maintainer))

    assert ["Newer remark" in rows[0], "Older remark" in rows[1]] == [True, True]


def test_a_course_wide_comment_shows_the_course_and_whole_course(
    content_maintainer: Client,
):
    ContentCommentFactory(course=CourseFactory(title="Algebra"), text="A remark")
    ContentCommentFactory(
        course=CourseFactory(title="Geometry"),
        anchor=TopicFactory(title="Triangles"),
        text="Another remark",
    )

    rows = _rows(_document(content_maintainer))

    assert [
        "Whole course" in next(row for row in rows if "A remark" in row),
        "Whole course" in next(row for row in rows if "Another remark" in row),
        "Triangles" in next(row for row in rows if "Another remark" in row),
    ] == [True, False, True]


def test_the_course_column_sorts_by_course_title(content_maintainer: Client):
    ContentCommentFactory(course=CourseFactory(title="Zoology"), text="Zed")
    ContentCommentFactory(course=CourseFactory(title="Algebra"), text="Aye")

    ascending = _rows(
        _document(content_maintainer, "?content_comments-sort=course__title")
    )

    assert "Aye" in ascending[0]


def test_the_age_column_sorts_oldest_first_when_ascending(content_maintainer: Client):
    old = ContentCommentFactory(text="Ancient remark")
    ContentCommentFactory(text="Fresh remark")
    old.created_at = timezone.now() - timedelta(days=40)
    old.save(update_fields=["created_at"])

    ascending = _rows(
        _document(content_maintainer, "?content_comments-sort=created_at")
    )

    assert "Ancient remark" in ascending[0]

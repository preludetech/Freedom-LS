"""The Content comments list's CSV export."""

from __future__ import annotations

import csv
import io
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
import time_machine

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.factories import (
    ContentCommentFactory,
    ContentCommentStatusChangeFactory,
)
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Topic
from freedom_ls.educator_interface.tests.helpers import _interface_url
from freedom_ls.form_engine.enums import FormStrategy
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_site_role
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.site_context import (
    site_context,
    streamed_without_ambient_request,
)

pytestmark = pytest.mark.django_db

QUIZ_NOTICE = "Needs permission to view quiz questions"


def _client_with_role(
    role: str,
    mock_site_context: Site,
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> Client:
    user = UserFactory(staff=True)
    assign_site_role(user, role)
    return logged_in_client(user)


@pytest.fixture
def content_maintainer(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    return _client_with_role("content_maintainer", mock_site_context, logged_in_client)


@pytest.fixture
def site_admin(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    return _client_with_role("site_admin", mock_site_context, logged_in_client)


def _export(
    client: Client, filters: dict[str, str] | None = None
) -> tuple[list[str], list[dict[str, str]], str]:
    organisation = OrganisationFactory()
    response = client.get(
        _interface_url(organisation.slug, "content-comments"),
        {"content_comments-export": "csv", **(filters or {})},
    )
    assert response.status_code == 200
    body = streamed_without_ambient_request(response)
    header, *rows = list(csv.reader(io.StringIO(body, newline="")))
    return (
        header,
        [dict(zip(header, row, strict=True)) for row in rows],
        response["Content-Disposition"],
    )


def test_the_export_has_the_documented_columns(content_maintainer: Client):
    header, _rows, _disposition = _export(content_maintainer)

    assert header == [
        "Content title",
        "Content type",
        "Course",
        "Source file",
        "Tags",
        "Status",
        "Date",
        "Author",
        "Text",
        "Quote",
        "Content changed",
        "Content retired",
        "Latest resolve note",
        "Latest resolve person",
        "Latest resolve date",
    ]


def test_the_export_follows_the_status_filter(content_maintainer: Client):
    ContentCommentFactory(text="Still open")
    resolved = ContentCommentFactory(text="Settled", status="resolved")
    ContentCommentStatusChangeFactory(comment=resolved)

    _header, rows, _disposition = _export(
        content_maintainer, {"content_comments-status": "resolved"}
    )

    assert [row["Text"] for row in rows] == ["Settled"]


def test_the_export_follows_the_tag_filter(content_maintainer: Client):
    ContentCommentFactory(text="Wrong", tags=["error"])
    ContentCommentFactory(text="Fine", tags=["unclear"])

    _header, rows, _disposition = _export(
        content_maintainer, {"content_comments-tag": "error"}
    )

    assert [row["Text"] for row in rows] == ["Wrong"]


def test_the_export_is_named_for_the_site(content_maintainer: Client):
    _header, _rows, disposition = _export(content_maintainer)

    assert disposition.startswith('attachment; filename="content_comments-')


def test_the_export_holds_this_sites_rows_only(content_maintainer: Client):
    ContentCommentFactory(text="Mine")
    with site_context(SiteFactory()):
        ContentCommentFactory(text="Theirs")

    _header, rows, _disposition = _export(content_maintainer)

    assert [row["Text"] for row in rows] == ["Mine"]


def test_a_topic_comments_source_file_is_the_topics(content_maintainer: Client):
    ContentCommentFactory(anchor=TopicFactory(file_path="maths/topic.md"))

    _header, rows, _disposition = _export(content_maintainer)

    assert rows[0]["Source file"] == "maths/topic.md"


def test_a_course_wide_comments_source_file_is_the_courses(content_maintainer: Client):
    ContentCommentFactory(course=CourseFactory(file_path="maths/course.md"))

    _header, rows, _disposition = _export(content_maintainer)

    assert rows[0]["Source file"] == "maths/course.md"


def test_a_deleted_anchors_source_file_is_empty(content_maintainer: Client):
    topic = TopicFactory(file_path="gone/topic.md")
    ContentCommentFactory(anchor=topic)
    Topic._base_manager.filter(pk=topic.pk).delete()

    _header, rows, _disposition = _export(content_maintainer)

    assert (rows[0]["Source file"], rows[0]["Content retired"]) == ("", "Yes")


def _quiz_comment() -> None:
    quiz = FormFactory(strategy=FormStrategy.QUIZ)
    comment = ContentCommentFactory(
        anchor=quiz,
        text="The answer is B",
        quote="Question three",
        content_hash=content_hash(quiz),
    )
    ContentCommentStatusChangeFactory(comment=comment, note="Checked answer B")


def test_a_site_admin_gets_the_notice_for_a_quiz_comment(site_admin: Client):
    _quiz_comment()

    _header, rows, _disposition = _export(site_admin)

    assert (
        rows[0]["Text"],
        rows[0]["Quote"],
        rows[0]["Latest resolve note"],
    ) == (QUIZ_NOTICE, QUIZ_NOTICE, QUIZ_NOTICE)


def test_a_content_maintainer_gets_a_quiz_comments_text(content_maintainer: Client):
    _quiz_comment()

    _header, rows, _disposition = _export(content_maintainer)

    assert (
        rows[0]["Text"],
        rows[0]["Quote"],
        rows[0]["Latest resolve note"],
    ) == ("The answer is B", "Question three", "Checked answer B")


@time_machine.travel(datetime(2026, 3, 4, 10, 0, tzinfo=UTC), tick=False)
def test_the_latest_resolve_gives_its_note_person_and_date(content_maintainer: Client):
    comment = ContentCommentFactory()
    ContentCommentStatusChangeFactory(comment=comment, note="First note")
    ContentCommentStatusChangeFactory(comment=comment, status="open", note="")
    later = ContentCommentStatusChangeFactory(
        comment=comment,
        note="Second note",
        changed_by__first_name="Rae",
        changed_by__last_name="Resolver",
    )

    _header, rows, _disposition = _export(content_maintainer)

    assert (
        rows[0]["Latest resolve note"],
        rows[0]["Latest resolve person"],
        rows[0]["Latest resolve date"],
    ) == ("Second note", later.changed_by.display_name, "2026-03-04T10:00:00+00:00")


def test_a_comment_never_resolved_has_no_resolve_columns(content_maintainer: Client):
    ContentCommentFactory()

    _header, rows, _disposition = _export(content_maintainer)

    assert (
        rows[0]["Latest resolve note"],
        rows[0]["Latest resolve person"],
        rows[0]["Latest resolve date"],
    ) == ("", "", "")


def test_an_export_writes_one_entry_with_the_count_and_filters(
    content_maintainer: Client,
):
    ContentCommentFactory(tags=["error"])
    ContentCommentFactory(tags=["error"])
    ContentCommentFactory(tags=["unclear"])

    _export(content_maintainer, {"content_comments-tag": "error"})

    entry = AuditLogEntry.objects.get(action="content_comment.exported")
    assert (entry.details["count"], "Error" in entry.details["filters"]) == (2, True)


def test_the_export_query_count_does_not_grow_with_the_rows(
    content_maintainer: Client,
):
    ContentCommentFactory.create_batch(2)
    with CaptureQueriesContext(connection) as few:
        _export(content_maintainer)

    ContentCommentFactory.create_batch(8)
    with CaptureQueriesContext(connection) as many:
        _export(content_maintainer)

    assert len(many) <= len(few) + 1

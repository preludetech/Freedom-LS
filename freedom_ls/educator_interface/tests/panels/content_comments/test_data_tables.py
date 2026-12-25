"""The Content comments list: what its rows show, how they sort and what its CSV export holds."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import lxml.html
import pytest
import time_machine

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_comments.factories import (
    ContentCommentFactory,
    ContentCommentStatusChangeFactory,
)
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Topic
from freedom_ls.educator_interface.panels.content_comments.data_tables import (
    WITHHELD_EXPORT_TEXT,
)
from freedom_ls.educator_interface.tests.helpers import (
    _export_content_comments,
    _get_document,
    _interface_url,
    _visible_text,
)
from freedom_ls.form_engine.enums import FormStrategy
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.learner_management.role_assignment import assign_role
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


@pytest.fixture
def site_admin(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    user = UserFactory(staff=True)
    assign_site_role(user, "site_admin")
    return logged_in_client(user)


def _document(client: Client, query: str = "") -> lxml.html.HtmlElement:
    organisation = OrganisationFactory()
    return _get_document(
        client, _interface_url(organisation.slug, "content-comments") + query
    )


def _rows(document: lxml.html.HtmlElement) -> list[str]:
    return [_visible_text(row) for row in document.cssselect("tbody tr")]


def _row_elements(document: lxml.html.HtmlElement) -> list[lxml.html.HtmlElement]:
    return list(document.cssselect("tbody tr"))


def _hooked(element: lxml.html.HtmlElement, testid: str) -> list[lxml.html.HtmlElement]:
    return list(element.cssselect(f"[data-testid='{testid}']"))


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

    rows = _row_elements(_document(content_maintainer))

    (course_wide,) = [row for row in rows if "A remark" in _visible_text(row)]
    (on_topic,) = [row for row in rows if "Another remark" in _visible_text(row)]
    assert [
        len(_hooked(course_wide, "whole-course")),
        len(_hooked(on_topic, "whole-course")),
        "Triangles" in _visible_text(on_topic),
    ] == [1, 0, True]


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


def test_the_age_gives_the_date_the_comment_was_made_as_help_text(
    content_maintainer: Client,
):
    """The elapsed time was shown with nothing to say which day it counted from."""
    comment = ContentCommentFactory()
    comment.created_at = datetime(2026, 11, 3, 12, 0, tzinfo=UTC)
    comment.save(update_fields=["created_at"])

    document = _document(content_maintainer)

    assert document.xpath("//tbody//td//*[@title][.//time]/@title") == ["3 Nov 2026"]


def test_a_narrow_card_links_the_course_and_dates_the_age_as_the_table_does(
    content_maintainer: Client,
):
    """The card showed the course as plain text and the age as a date and time."""
    course = CourseFactory(title="Algebra")
    comment = ContentCommentFactory(course=course)
    comment.created_at = datetime(2026, 11, 3, 12, 0, tzinfo=UTC)
    comment.save(update_fields=["created_at"])
    organisation = OrganisationFactory()

    document = _get_document(
        content_maintainer, _interface_url(organisation.slug, "content-comments")
    )

    [card] = document.cssselect(".panel-data-table-card")
    course_url = _interface_url(organisation.slug, f"courses/{course.pk}")
    assert [
        card.xpath(".//dd//a[normalize-space()='Algebra']/@href"),
        card.xpath(".//dd//*[@title][.//time]/@title"),
    ] == [[course_url], ["3 Nov 2026"]]


def _quiz_comment() -> None:
    quiz = FormFactory(strategy=FormStrategy.QUIZ)
    ContentCommentFactory(
        anchor=quiz,
        text="The answer to question three is B",
        content_hash=content_hash(quiz),
    )


def test_a_deleted_anchor_shows_deleted_content_and_no_source_file(
    content_maintainer: Client,
):
    topic = TopicFactory(file_path="gone/topic.md")
    ContentCommentFactory(anchor=topic, text="Remark on a gone topic")
    Topic._base_manager.filter(pk=topic.pk).delete()

    (row,) = _row_elements(_document(content_maintainer))

    assert (
        len(_hooked(row, "deleted-content")),
        "gone/topic.md" in _visible_text(row),
    ) == (1, False)


def test_a_comment_on_a_topic_shows_the_topics_source_file(content_maintainer: Client):
    ContentCommentFactory(anchor=TopicFactory(file_path="maths/topic.md"))

    (row,) = _rows(_document(content_maintainer))

    assert "maths/topic.md" in row


def test_a_course_wide_comment_shows_the_courses_source_file(
    content_maintainer: Client,
):
    ContentCommentFactory(course=CourseFactory(file_path="maths/course.md"))

    (row,) = _rows(_document(content_maintainer))

    assert "maths/course.md" in row


def test_a_comments_tags_show_as_chips(content_maintainer: Client):
    ContentCommentFactory(tags=["unclear", "urgent"])

    (row,) = _rows(_document(content_maintainer))

    assert (
        ContentComment.Tag.UNCLEAR.label in row,
        ContentComment.Tag.URGENT.label in row,
    ) == (True, True)


def test_a_changed_anchor_shows_content_changed(content_maintainer: Client):
    topic = TopicFactory()
    ContentCommentFactory(anchor=topic, content_hash="1" * 64)

    (row,) = _row_elements(_document(content_maintainer))

    assert len(_hooked(row, "content-changed")) == 1


def test_a_retired_anchor_shows_content_retired(content_maintainer: Client):
    topic = TopicFactory(retired_at=timezone.now())
    ContentCommentFactory(anchor=topic, content_hash=content_hash(topic))

    (row,) = _row_elements(_document(content_maintainer))

    assert len(_hooked(row, "content-retired")) == 1


def test_a_quiz_comments_text_is_withheld_from_a_site_admin(site_admin: Client):
    _quiz_comment()

    (row,) = _row_elements(_document(site_admin))

    assert (
        len(_hooked(row, "content-comment-withheld")),
        "answer to question three" in _visible_text(row),
    ) == (1, False)


def test_a_quiz_comments_text_is_withheld_from_an_organisation_question_bank_viewer_who_is_a_site_admin(
    mock_site_context: Site,
    logged_in_client: Callable[[AbstractBaseUser], Client],
):
    organisation = OrganisationFactory()
    user = UserFactory(staff=True)
    assign_site_role(user, "site_admin")
    assign_role(UserFactory(superuser=True), user, "question_bank_viewer", organisation)
    _quiz_comment()

    (row,) = _row_elements(
        _get_document(
            logged_in_client(user),
            _interface_url(organisation.slug, "content-comments"),
        )
    )

    assert (
        len(_hooked(row, "content-comment-withheld")),
        "answer to question three" in _visible_text(row),
    ) == (1, False)


def test_a_quiz_comments_text_shows_to_a_content_maintainer(content_maintainer: Client):
    _quiz_comment()

    (row,) = _row_elements(_document(content_maintainer))

    assert (
        len(_hooked(row, "content-comment-withheld")),
        "answer to question three" in _visible_text(row),
    ) == (0, True)


def test_the_pages_query_count_stays_bounded_as_rows_grow(
    content_maintainer: Client, django_assert_max_num_queries
):
    topic = TopicFactory()
    for _ in range(9):
        ContentCommentFactory(anchor=topic, content_hash=content_hash(topic))
    _quiz_comment()
    document = _document(content_maintainer)
    assert len(document.cssselect("tbody tr")) == 10

    with django_assert_max_num_queries(45):
        _document(content_maintainer)


def test_the_export_has_the_documented_columns(content_maintainer: Client):
    header, _rows, _disposition = _export_content_comments(content_maintainer)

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


def test_a_topic_comments_source_file_is_the_topics(content_maintainer: Client):
    ContentCommentFactory(anchor=TopicFactory(file_path="maths/topic.md"))

    _header, rows, _disposition = _export_content_comments(content_maintainer)

    assert rows[0]["Source file"] == "maths/topic.md"


def test_a_course_wide_comments_source_file_is_the_courses(content_maintainer: Client):
    ContentCommentFactory(course=CourseFactory(file_path="maths/course.md"))

    _header, rows, _disposition = _export_content_comments(content_maintainer)

    assert rows[0]["Source file"] == "maths/course.md"


def test_a_deleted_anchors_source_file_is_empty(content_maintainer: Client):
    topic = TopicFactory(file_path="gone/topic.md")
    ContentCommentFactory(anchor=topic)
    Topic._base_manager.filter(pk=topic.pk).delete()

    _header, rows, _disposition = _export_content_comments(content_maintainer)

    assert (rows[0]["Source file"], rows[0]["Content retired"]) == ("", "Yes")


def _resolved_quiz_comment() -> None:
    quiz = FormFactory(strategy=FormStrategy.QUIZ)
    comment = ContentCommentFactory(
        anchor=quiz,
        text="The answer is B",
        quote="Question three",
        content_hash=content_hash(quiz),
    )
    ContentCommentStatusChangeFactory(comment=comment, note="Checked answer B")


def test_a_site_admin_gets_the_notice_for_a_quiz_comment(site_admin: Client):
    _resolved_quiz_comment()

    _header, rows, _disposition = _export_content_comments(site_admin)

    assert (
        rows[0]["Text"],
        rows[0]["Quote"],
        rows[0]["Latest resolve note"],
    ) == (WITHHELD_EXPORT_TEXT,) * 3


def test_a_content_maintainer_gets_a_quiz_comments_text(content_maintainer: Client):
    _resolved_quiz_comment()

    _header, rows, _disposition = _export_content_comments(content_maintainer)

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

    _header, rows, _disposition = _export_content_comments(content_maintainer)

    assert (
        rows[0]["Latest resolve note"],
        rows[0]["Latest resolve person"],
        rows[0]["Latest resolve date"],
    ) == ("Second note", later.changed_by.display_name, "2026-03-04T10:00:00+00:00")


def test_a_comment_never_resolved_has_no_resolve_columns(content_maintainer: Client):
    ContentCommentFactory()

    _header, rows, _disposition = _export_content_comments(content_maintainer)

    assert (
        rows[0]["Latest resolve note"],
        rows[0]["Latest resolve person"],
        rows[0]["Latest resolve date"],
    ) == ("", "", "")

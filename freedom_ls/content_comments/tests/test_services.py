"""Tests for writing content comments."""

from __future__ import annotations

import pytest

from django.core.exceptions import ValidationError

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_comments.models import ContentComment, ContentCommentReply
from freedom_ls.content_comments.services import add_comment, add_reply
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.site_context import drop_ambient_request

pytestmark = pytest.mark.django_db


def _add(**overrides):
    values = {
        "course": CourseFactory(),
        "anchor": TopicFactory(),
        "text": "A typo in the second paragraph.",
        "author": UserFactory(),
        "organisation": OrganisationFactory(),
    }
    return add_comment(**{**values, **overrides})


def test_add_comment_writes_one_comment_and_one_audit_entry(mock_site_context):
    organisation = OrganisationFactory()
    course = CourseFactory()
    topic = TopicFactory()

    comment = _add(course=course, anchor=topic, organisation=organisation)

    assert ContentComment.objects.get() == comment
    assert comment.anchor == topic
    assert comment.organisation == organisation
    assert comment.content_hash == content_hash(topic)
    entry = AuditLogEntry.objects.get(action="content_comment.created")
    assert entry.target_object_id == str(course.pk)
    assert entry.organisation == organisation


def test_add_comment_keeps_the_quote_its_context_and_the_tags(mock_site_context):
    comment = _add(
        quote="second paragraph",
        quote_prefix="In the ",
        quote_suffix=" we",
        tags=["urgent"],
    )

    comment.refresh_from_db()
    assert (comment.quote, comment.quote_prefix, comment.quote_suffix) == (
        "second paragraph",
        "In the ",
        " we",
    )
    assert comment.tags == ["urgent"]


def test_a_course_wide_comment_has_no_anchor_and_hashes_the_course(mock_site_context):
    course = CourseFactory()

    comment = _add(course=course, anchor=None)

    assert comment.anchor is None
    assert comment.content_hash == content_hash(course)


def test_add_comment_writes_nothing_when_validation_fails(mock_site_context):
    with pytest.raises(ValidationError):
        _add(text="x" * 4001)

    assert ContentComment.objects.count() == 0
    assert AuditLogEntry.objects.filter(action="content_comment.created").count() == 0


def test_add_comment_rolls_back_the_comment_when_the_audit_entry_fails(
    mock_site_context, mocker
):
    mocker.patch(
        "freedom_ls.content_comments.services.record_comment_created",
        side_effect=RuntimeError,
    )

    with pytest.raises(RuntimeError):
        _add()

    assert ContentComment.objects.count() == 0


def test_add_comment_sets_the_courses_site_with_no_request(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    author = UserFactory()
    organisation = OrganisationFactory()
    drop_ambient_request()

    comment = add_comment(
        course=course,
        anchor=topic,
        text="Broken.",
        author=author,
        organisation=organisation,
    )

    assert comment.site_id == course.site_id


def test_add_reply_writes_one_reply_and_one_audit_entry(mock_site_context):
    topic = TopicFactory(title="Intro")
    comment = ContentCommentFactory(anchor=topic)
    organisation = OrganisationFactory()
    author = UserFactory()

    reply = add_reply(
        comment=comment, text="Fixed.", author=author, organisation=organisation
    )

    assert ContentCommentReply.objects.get() == reply
    assert (reply.comment, reply.author, reply.organisation) == (
        comment,
        author,
        organisation,
    )
    entry = AuditLogEntry.objects.get(action="content_comment.replied")
    assert entry.target_object_id == str(comment.course.pk)
    assert entry.actor == author
    assert entry.organisation == organisation
    assert entry.details["reply"] == str(reply.pk)
    assert entry.details["anchor"]["title"] == "Intro"
    assert "Fixed." not in str(entry.details)


def test_add_reply_on_a_course_wide_comment_names_the_course(mock_site_context):
    comment = ContentCommentFactory()

    add_reply(comment=comment, text="Noted.", author=UserFactory(), organisation=None)

    entry = AuditLogEntry.objects.get(action="content_comment.replied")
    assert entry.details["anchor"]["type"] == "course"
    assert entry.details["anchor"]["id"] == str(comment.course.pk)


def test_add_reply_writes_nothing_when_a_field_is_invalid(mock_site_context):
    comment = ContentCommentFactory()

    with pytest.raises(ValidationError):
        add_reply(comment=comment, text="", author=UserFactory(), organisation=None)

    assert not ContentCommentReply.objects.exists()
    assert not AuditLogEntry.objects.filter(action="content_comment.replied").exists()


def test_add_reply_sets_the_site_from_the_course_with_no_request(mock_site_context):
    comment = ContentCommentFactory()
    author = UserFactory()
    drop_ambient_request()

    reply = add_reply(comment=comment, text="Noted.", author=author, organisation=None)

    assert reply.site_id == comment.course.site_id

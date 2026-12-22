"""Tests for the content comment audit entry."""

from __future__ import annotations

import pytest

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.audit import record_comment_created
from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_engine.factories import TopicFactory
from freedom_ls.organisations.factories import OrganisationFactory

pytestmark = pytest.mark.django_db


def test_the_entry_targets_the_course_and_names_the_anchor(mock_site_context):
    topic = TopicFactory(title="Intro")
    comment = ContentCommentFactory(
        anchor=topic,
        organisation=OrganisationFactory(),
        text="Secret detail",
        tags=["error"],
    )

    record_comment_created(comment, topic)

    entry = AuditLogEntry.objects.get(action="content_comment.created")
    assert entry.target_object_id == str(comment.course.pk)
    assert entry.actor == comment.author
    assert entry.organisation == comment.organisation
    assert entry.details == {
        "comment": str(comment.pk),
        "anchor": {"type": "topic", "id": str(topic.pk), "title": "Intro"},
        "tags": ["error"],
    }
    assert "Secret detail" not in str(entry.details)


def test_the_entry_reads_as_a_line_naming_the_anchor(mock_site_context):
    topic = TopicFactory(title="Intro")
    comment = ContentCommentFactory(anchor=topic)

    record_comment_created(comment, topic)

    from freedom_ls.audit_log.actions import audit_actions

    entry = AuditLogEntry.objects.get(action="content_comment.created")
    assert audit_actions()["content_comment.created"].describe(entry) == "On Intro"


def test_the_reply_entry_names_the_anchor_and_the_reply_and_leaves_out_the_text(
    mock_site_context,
):
    from freedom_ls.content_comments.audit import record_comment_replied
    from freedom_ls.content_comments.factories import ContentCommentReplyFactory

    topic = TopicFactory(title="Intro")
    reply = ContentCommentReplyFactory(
        comment__anchor=topic,
        organisation=OrganisationFactory(),
        text="Secret detail",
        comment__tags=["error"],
    )

    record_comment_replied(reply, topic)

    entry = AuditLogEntry.objects.get(action="content_comment.replied")
    assert entry.target_object_id == str(reply.comment.course.pk)
    assert entry.actor == reply.author
    assert entry.organisation == reply.organisation
    assert entry.details == {
        "comment": str(reply.comment.pk),
        "anchor": {"type": "topic", "id": str(topic.pk), "title": "Intro"},
        "tags": ["error"],
        "reply": str(reply.pk),
    }
    assert "Secret detail" not in str(entry.details)

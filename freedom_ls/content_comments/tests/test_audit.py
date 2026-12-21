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
        anchor=topic, organisation=OrganisationFactory(), text="Secret detail"
    )

    record_comment_created(comment, topic)

    entry = AuditLogEntry.objects.get(action="content_comment.created")
    assert entry.target_object_id == str(comment.course.pk)
    assert entry.actor == comment.author
    assert entry.organisation == comment.organisation
    assert entry.details == {
        "comment": str(comment.pk),
        "anchor": {"type": "topic", "id": str(topic.pk), "title": "Intro"},
        "kind": "problem",
        "reason": "error",
    }
    assert "Secret detail" not in str(entry.details)


def test_the_entry_reads_as_a_line_naming_the_anchor(mock_site_context):
    topic = TopicFactory(title="Intro")
    comment = ContentCommentFactory(anchor=topic)

    record_comment_created(comment, topic)

    from freedom_ls.audit_log.actions import audit_actions

    entry = AuditLogEntry.objects.get(action="content_comment.created")
    assert audit_actions()["content_comment.created"].describe(entry) == "On Intro"

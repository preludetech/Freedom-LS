"""Tests for the content comment audit entry."""

from __future__ import annotations

import pytest

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.audit import (
    record_comment_created,
    record_comment_status_changed,
    record_comments_exported,
)
from freedom_ls.content_comments.factories import (
    ContentCommentFactory,
    ContentCommentStatusChangeFactory,
)
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_engine.factories import TopicFactory
from freedom_ls.form_engine.enums import FormStrategy
from freedom_ls.form_engine.factories import FormFactory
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


def test_the_resolved_entry_has_the_note_as_its_reason_and_targets_the_course(
    mock_site_context,
):
    topic = TopicFactory(title="Intro")
    change = ContentCommentFactory(anchor=topic, organisation=OrganisationFactory())
    change = ContentCommentStatusChangeFactory(comment=change, note="Fixed it.")

    record_comment_status_changed(change)

    entry = AuditLogEntry.objects.get(action="content_comment.resolved")
    assert [
        entry.target_object_id,
        entry.actor,
        entry.organisation,
        entry.reason,
        entry.details["status_change"],
        entry.details["anchor"],
    ] == [
        str(change.comment.course.pk),
        change.changed_by,
        None,
        "Fixed it.",
        str(change.pk),
        {"type": "topic", "id": str(topic.pk), "title": "Intro"},
    ]


def test_the_reopened_entry_has_the_optional_note_as_its_reason(mock_site_context):
    change = ContentCommentStatusChangeFactory(status="open", note="")

    record_comment_status_changed(change)

    entry = AuditLogEntry.objects.get(action="content_comment.reopened")
    assert entry.reason == ""


def test_the_entry_for_a_quiz_comment_leaves_the_reason_empty(mock_site_context):
    quiz = FormFactory(strategy=FormStrategy.QUIZ)
    comment = ContentCommentFactory(anchor=quiz, content_hash=content_hash(quiz))
    change = ContentCommentStatusChangeFactory(comment=comment, note="Q3 is wrong.")

    record_comment_status_changed(change)

    assert AuditLogEntry.objects.get(action="content_comment.resolved").reason == ""


def test_the_entry_for_a_comment_on_a_deleted_form_leaves_the_reason_empty(
    mock_site_context,
):
    form = FormFactory()
    comment = ContentCommentFactory(anchor=form, content_hash=content_hash(form))
    form.delete()
    change = ContentCommentStatusChangeFactory(comment=comment, note="Gone.")

    record_comment_status_changed(change)

    assert AuditLogEntry.objects.get(action="content_comment.resolved").reason == ""


def test_the_export_entry_targets_the_site_and_names_no_organisation(
    mock_site_context,
):
    actor = UserFactory()

    record_comments_exported(
        actor=actor, site=mock_site_context, count=3, filters="Status: Open"
    )

    entry = AuditLogEntry.objects.get(action="content_comment.exported")
    assert (
        entry.target_object_id,
        entry.target_label,
        entry.organisation,
        entry.actor,
        entry.details,
    ) == (
        str(mock_site_context.pk),
        mock_site_context.name,
        None,
        actor,
        {"count": 3, "filters": "Status: Open"},
    )


def test_the_export_entry_reads_as_a_count_and_the_filters(mock_site_context):
    from freedom_ls.audit_log.actions import audit_actions

    record_comments_exported(
        actor=UserFactory(), site=mock_site_context, count=1, filters="Status: Open"
    )

    entry = AuditLogEntry.objects.get(action="content_comment.exported")
    assert (
        audit_actions()["content_comment.exported"].describe(entry)
        == "1 comment, filtered by Status: Open"
    )

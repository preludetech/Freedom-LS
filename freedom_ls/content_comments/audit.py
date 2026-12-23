"""The audit entries content comments write."""

from __future__ import annotations

from freedom_ls.audit_log.types import JSONValue
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.content_comments.models import (
    Anchor,
    ContentComment,
    ContentCommentReply,
    ContentCommentStatusChange,
)
from freedom_ls.content_comments.queries import attach_anchor_facts
from freedom_ls.content_engine.models import Course


def _comment_details(
    comment: ContentComment, anchor: Anchor | Course
) -> dict[str, JSONValue]:
    return {
        "comment": str(comment.pk),
        "anchor": {
            "type": anchor._meta.model_name,
            "id": str(anchor.pk),
            "title": str(getattr(anchor, "title", "")),
        },
        "tags": list(comment.tags),
    }


def record_comment_created(comment: ContentComment, anchor: Anchor | Course) -> None:
    """Write the entry for one new comment, targeting its course. The
    comment's own text is not copied into the log: it may quote question
    detail, which the log's readers may not be allowed to see."""
    course = comment.course
    record_entry(
        action="content_comment.created",
        actor=comment.author,
        target=course,
        target_label=course.title,
        organisation=comment.organisation,
        details=_comment_details(comment, anchor),
    )


def record_comment_replied(reply: ContentCommentReply, anchor: Anchor | Course) -> None:
    """Write the entry for one new reply, targeting the comment's course. As
    for a comment, the reply's text is not copied into the log."""
    comment = reply.comment
    course = comment.course
    record_entry(
        action="content_comment.replied",
        actor=reply.author,
        target=course,
        target_label=course.title,
        organisation=reply.organisation,
        details={**_comment_details(comment, anchor), "reply": str(reply.pk)},
    )


def record_comment_status_changed(change: ContentCommentStatusChange) -> None:
    """Write the entry for one resolve or reopen, targeting the comment's
    course and naming no organisation, because the list that makes the change
    spans them all. The note is the entry's reason, except on a quiz comment:
    a note may quote question detail the log's readers may not see."""
    comment = change.comment
    course = comment.course
    attach_anchor_facts([comment])
    anchor = course if comment.anchor_row is None else comment.anchor_row
    resolved = change.status == ContentComment.Status.RESOLVED
    record_entry(
        action="content_comment.resolved" if resolved else "content_comment.reopened",
        actor=change.changed_by,
        target=course,
        target_label=course.title,
        organisation=None,
        reason="" if comment.is_quiz_comment else change.note,
        details={
            **_comment_details(comment, anchor),
            "status_change": str(change.pk),
        },
    )

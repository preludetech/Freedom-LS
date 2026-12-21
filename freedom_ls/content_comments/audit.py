"""The audit entries content comments write."""

from __future__ import annotations

from freedom_ls.audit_log.types import JSONValue
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.content_comments.models import (
    Anchor,
    ContentComment,
    ContentCommentReply,
)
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
        "kind": comment.kind,
        "reason": comment.reason,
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

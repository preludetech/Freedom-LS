"""Writing content comments."""

from __future__ import annotations

from collections.abc import Sequence

from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.audit import (
    record_comment_created,
    record_comment_replied,
    record_comment_status_changed,
)
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_comments.models import (
    Anchor,
    ContentComment,
    ContentCommentReply,
    ContentCommentStatusChange,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.organisations.models import Organisation


def add_comment(
    *,
    course: Course,
    anchor: Anchor | None,
    text: str,
    author: User | None,
    organisation: Organisation | None,
    tags: Sequence[str] = (),
    quote: str = "",
    quote_prefix: str = "",
    quote_suffix: str = "",
) -> ContentComment:
    """Write one comment and its audit entry together. `anchor` is None for
    a comment on the course itself. Raises ValidationError, writing nothing,
    when a field is invalid."""
    content = course if anchor is None else anchor
    with transaction.atomic():
        comment = ContentComment(
            # Set here, not from the request: this also runs where there is none.
            site=course.site,
            course=course,
            content_type=(
                None if anchor is None else ContentType.objects.get_for_model(anchor)
            ),
            object_id=None if anchor is None else anchor.pk,
            text=text,
            tags=list(tags),
            quote=quote,
            quote_prefix=quote_prefix,
            quote_suffix=quote_suffix,
            author=author,
            organisation=organisation,
            content_hash=content_hash(content),
        )
        comment.full_clean()
        comment.save()
        record_comment_created(comment, content)
    return comment


class CommentStatusConflict(Exception):  # noqa: N818 - names the situation, not a fault
    """The comment is not in the status the caller expected: someone else
    resolved or reopened it first."""


def add_reply(
    *,
    comment: ContentComment,
    text: str,
    author: User | None,
    organisation: Organisation | None,
) -> ContentCommentReply:
    """Write one reply and its audit entry together, and move the comment's
    `updated_at`. Raises ValidationError, writing nothing, when a field is
    invalid, and CommentStatusConflict when the comment is resolved."""
    with transaction.atomic():
        locked = ContentComment.objects.select_for_update().get(pk=comment.pk)
        if locked.status == ContentComment.Status.RESOLVED:
            comment.status = locked.status
            raise CommentStatusConflict
        anchor = locked.anchor
        reply = ContentCommentReply(
            # Set here, not from the request: this also runs where there is none.
            site=locked.course.site,
            comment=locked,
            text=text,
            author=author,
            organisation=organisation,
        )
        reply.full_clean()
        reply.save()
        locked.save(update_fields=["updated_at"])
        record_comment_replied(reply, locked.course if anchor is None else anchor)
    return reply


def resolve_comment(
    *, comment: ContentComment, note: str, changed_by: User | None
) -> ContentCommentStatusChange:
    """Mark `comment` resolved with `note`. Raises ValidationError, writing
    nothing, for an empty or overlong note, and CommentStatusConflict when the
    comment is already resolved."""
    return _change_status(comment, ContentComment.Status.RESOLVED, note, changed_by)


def reopen_comment(
    *, comment: ContentComment, changed_by: User | None, note: str = ""
) -> ContentCommentStatusChange:
    """Set `comment` open again, with an optional `note`. Raises
    CommentStatusConflict when the comment is already open."""
    return _change_status(comment, ContentComment.Status.OPEN, note, changed_by)


def _change_status(
    comment: ContentComment,
    status: ContentComment.Status,
    note: str,
    changed_by: User | None,
) -> ContentCommentStatusChange:
    with transaction.atomic():
        locked = ContentComment.objects.select_for_update().get(pk=comment.pk)
        if locked.status == status:
            comment.status = locked.status
            raise CommentStatusConflict
        change = ContentCommentStatusChange(
            # Set here, not from the request: this also runs where there is none.
            site_id=locked.site_id,
            comment=locked,
            status=status,
            note=note.strip(),
            changed_by=changed_by,
        )
        change.full_clean()
        locked.status = status
        locked.save(update_fields=["status", "updated_at"])
        change.save()
        record_comment_status_changed(change)
    comment.status = status
    return change

"""Reading content comments."""

from __future__ import annotations

from uuid import UUID

from django.contrib.contenttypes.models import ContentType
from django.db.models import Count, Prefetch, QuerySet

from freedom_ls.content_comments.models import (
    Anchor,
    ContentComment,
    ContentCommentReply,
)
from freedom_ls.content_engine.models import Course

#: A comment anchor's content type id and primary key.
type AnchorKey = tuple[int, UUID]


def anchor_key(anchor: Anchor) -> AnchorKey:
    return ContentType.objects.get_for_model(anchor).pk, anchor.pk


def open_comment_counts(course: Course) -> dict[AnchorKey | None, int]:
    """The open comments on each anchor of `course`, in one query. The key
    `None` counts the comments on the course itself."""
    rows = (
        ContentComment.objects.filter(course=course, status=ContentComment.Status.OPEN)
        .order_by()
        .values_list("content_type_id", "object_id")
        .annotate(n=Count("pk"))
    )
    return {
        None if type_id is None or pk is None else (type_id, pk): count
        for type_id, pk, count in rows
    }


def comments_on(course: Course, anchor: Anchor | None) -> QuerySet[ContentComment]:
    """The comments on one anchor of `course`, newest first, each with its replies oldest
    first. `None` is the course itself. The same content in another course has its own comments,
    which are never listed here."""
    replies = ContentCommentReply.objects.select_related("author", "organisation")
    comments = (
        ContentComment.objects.filter(course=course)
        .select_related("author", "organisation")
        .prefetch_related(Prefetch("replies", queryset=replies))
    )
    if anchor is None:
        return comments.filter(content_type__isnull=True, object_id__isnull=True)
    type_id, pk = anchor_key(anchor)
    return comments.filter(content_type_id=type_id, object_id=pk)

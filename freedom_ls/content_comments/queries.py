"""Reading content comments."""

from __future__ import annotations

from uuid import UUID

from django.contrib.contenttypes.models import ContentType
from django.db.models import Count

from freedom_ls.content_comments.models import Anchor, ContentComment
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

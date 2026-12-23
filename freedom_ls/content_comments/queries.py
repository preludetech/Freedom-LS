"""Reading content comments."""

from __future__ import annotations

from uuid import UUID

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db.models import Count, Prefetch, QuerySet

from freedom_ls.content_comments.hashing import content_hash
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


def comments_on_site(site: Site) -> QuerySet[ContentComment]:
    """Every comment on `site`, whichever organisation's course it is on.
    The site is named, not taken from the request, because the CSV streams
    after the request's site is cleared."""
    return (
        ContentComment.objects.filter(site=site)
        .select_related("course", "author", "content_type")
        .prefetch_related("course__organisations")
    )


def _current_anchor(course: Course, anchor: Anchor | None) -> Anchor | Course | None:
    """The row the comments are on, read again by primary key so a deleted row
    is seen as gone and no children memoised on `anchor` are hashed. A comment
    on the course itself is compared with the course."""
    model = Course if anchor is None else type(anchor)
    pk = course.pk if anchor is None else anchor.pk
    return model._base_manager.filter(pk=pk).first()


def comments_about(course: Course, anchor: Anchor | None) -> QuerySet[ContentComment]:
    """The comments on one anchor of `course`; `None` is the course itself. The same content in
    another course has its own comments, which are never among these."""
    if anchor is None:
        return ContentComment.objects.filter(
            course=course, content_type__isnull=True, object_id__isnull=True
        )
    type_id, pk = anchor_key(anchor)
    return ContentComment.objects.filter(
        course=course, content_type_id=type_id, object_id=pk
    )


def comments_on(course: Course, anchor: Anchor | None) -> list[ContentComment]:
    """The comments on one anchor of `course`, newest first, each with its replies oldest
    first, as `comments_about` narrows them.

    Each comment's `content_changed` says the anchor's content no longer hashes to what it did
    when the comment was written, and `content_retired` says the anchor was retired or is gone.
    A gone anchor is retired, not changed. The anchor is read and hashed once for the call,
    and not at all when there are no comments.
    """
    replies = ContentCommentReply.objects.select_related("author")
    comments = list(
        comments_about(course, anchor)
        .select_related("author")
        .prefetch_related(Prefetch("replies", queryset=replies))
    )
    if not comments:
        return comments

    current = _current_anchor(course, anchor)
    retired = current is None or (
        not isinstance(current, Course) and current.retired_at is not None
    )
    current_hash = None if current is None else content_hash(current)
    for comment in comments:
        comment.content_retired = retired
        comment.content_changed = (
            current_hash is not None and comment.content_hash != current_hash
        )
    return comments

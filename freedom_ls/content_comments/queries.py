"""Reading content comments."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from typing import cast
from uuid import UUID

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db.models import Count, Prefetch, QuerySet

from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_comments.models import (
    Anchor,
    ContentComment,
    ContentCommentReply,
    ContentCommentStatusChange,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.models import Form, FormPage, is_quiz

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


def attach_anchor_facts(comments: Sequence[ContentComment]) -> None:
    """Set each comment's `anchor_row` (None when the row is gone),
    `content_changed`, `content_retired` and `is_quiz_comment`, reading and
    hashing each distinct anchor once, so the queries grow with the models
    the anchors are of and not with the rows.

    Anchors are looked up by the primary keys on comments already narrowed
    to one site, so no other site's row can be read. `_base_manager` finds
    retired rows and needs no request. Each row is read again by primary key,
    so a deleted row is seen as gone and no children memoised on a row the
    caller holds are hashed. A gone anchor is retired, not changed. A comment
    on a form or form page that is gone counts as a quiz comment, because
    what it quotes can no longer be checked.
    """
    wanted: dict[type[Anchor | Course], set[UUID]] = defaultdict(set)
    for comment in comments:
        model = _anchor_model(comment)
        pk = comment.course_id if comment.content_type_id is None else comment.object_id
        if pk is not None:
            wanted[model].add(pk)

    rows: dict[tuple[type[Anchor | Course], UUID], Anchor | Course] = {}
    hashes: dict[tuple[type[Anchor | Course], UUID], str] = {}
    for model, pks in wanted.items():
        for found in _read_rows(model, pks):
            rows[model, found.pk] = found
            hashes[model, found.pk] = content_hash(found)

    for comment in comments:
        model = _anchor_model(comment)
        pk = comment.course_id if comment.content_type_id is None else comment.object_id
        current = rows.get((model, pk)) if pk is not None else None
        comment.anchor_row = current
        comment.content_retired = current is None or (
            not isinstance(current, Course) and current.retired_at is not None
        )
        comment.content_changed = (
            current is not None and comment.content_hash != hashes[model, current.pk]
        )
        comment.is_quiz_comment = _is_quiz_anchor(model, current)


def _read_rows(
    model: type[Anchor | Course], pks: set[UUID]
) -> Iterable[Anchor | Course]:
    if model is FormPage:
        return FormPage._base_manager.filter(pk__in=pks).select_related("form")
    return model._base_manager.filter(pk__in=pks)


def _anchor_model(comment: ContentComment) -> type[Anchor | Course]:
    if comment.content_type_id is None:
        return Course
    model = ContentType.objects.get_for_id(comment.content_type_id).model_class()
    if model is None:
        raise LookupError(f"No model for content type {comment.content_type_id}")
    return cast(type[Anchor | Course], model)


def _is_quiz_anchor(model: type[Anchor | Course], row: Anchor | Course | None) -> bool:
    if row is None:
        return model in (Form, FormPage)
    return is_quiz(row.form if isinstance(row, FormPage) else row)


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


def with_thread(comments: QuerySet[ContentComment]) -> QuerySet[ContentComment]:
    """`comments` with each one's replies and status changes read, oldest
    first, so `comment_thread` reads no more rows."""
    return comments.prefetch_related(
        Prefetch(
            "replies",
            queryset=ContentCommentReply.objects.select_related("author").order_by(
                "created_at"
            ),
        ),
        Prefetch(
            "status_changes",
            queryset=ContentCommentStatusChange.objects.select_related(
                "changed_by"
            ).order_by("created_at"),
        ),
    )


def comment_thread(
    comment: ContentComment,
) -> list[ContentCommentReply | ContentCommentStatusChange]:
    """The replies and status changes of `comment` in the order they happened,
    from the rows `with_thread` read."""
    return sorted(
        [*comment.replies.all(), *comment.status_changes.all()],
        key=lambda item: item.created_at,
    )


def comments_on(course: Course, anchor: Anchor | None) -> list[ContentComment]:
    """The comments on one anchor of `course`, newest first, each with its replies and status
    changes oldest first, as `comments_about` narrows them.

    Each comment's `content_changed` says the anchor's content no longer hashes to what it did
    when the comment was written, and `content_retired` says the anchor was retired or is gone,
    both as `attach_anchor_facts` sets them.
    """
    comments = list(
        with_thread(comments_about(course, anchor).select_related("author"))
    )
    attach_anchor_facts(comments)
    return comments

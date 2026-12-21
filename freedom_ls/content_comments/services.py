"""Writing content comments."""

from __future__ import annotations

from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.audit import record_comment_created
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_comments.models import Anchor, ContentComment
from freedom_ls.content_engine.models import Course
from freedom_ls.organisations.models import Organisation


def add_comment(
    *,
    course: Course,
    anchor: Anchor | None,
    kind: str,
    reason: str,
    text: str,
    quote: str,
    author: User | None,
    organisation: Organisation | None,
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
            kind=kind,
            reason=reason,
            text=text,
            quote=quote,
            author=author,
            organisation=organisation,
            content_hash=content_hash(content),
        )
        comment.full_clean()
        comment.save()
        record_comment_created(comment, content)
    return comment

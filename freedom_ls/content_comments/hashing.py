"""The hash of what an anchor shows, stored with each comment."""

from __future__ import annotations

import hashlib
import json

from freedom_ls.content_comments.models import Anchor
from freedom_ls.content_engine.models import Course, CoursePart, Topic


def _source(anchor: Anchor | Course) -> dict[str, str]:
    if isinstance(anchor, CoursePart):
        return {
            "title": anchor.title,
            "subtitle": anchor.subtitle,
            "description": anchor.description,
        }
    if isinstance(anchor, Course | Topic):
        return {
            "title": anchor.title,
            "subtitle": anchor.subtitle,
            "description": anchor.description,
            "content": anchor.content,
        }
    raise TypeError(f"Cannot hash a {type(anchor).__name__}.")


def content_hash(anchor: Anchor | Course) -> str:
    """The sha256 of the anchor's source fields, as a hex digest.

    The fields are serialised as JSON with sorted keys, never concatenated,
    so moving text from one field to another changes the hash. Slugs, file
    paths, timestamps and `meta` are left out: a re-import can change them
    without changing what an educator reads.
    """
    payload = json.dumps(_source(anchor), sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()

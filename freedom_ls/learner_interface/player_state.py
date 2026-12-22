from __future__ import annotations

import hashlib
import json
from urllib.parse import urlsplit

from django.http import HttpRequest
from django.urls import Resolver404, resolve

from freedom_ls.content_engine.models import Course, CoursePart
from freedom_ls.content_engine.models.courses import live_collection_items
from freedom_ls.learner_progress.models import CourseProgress

from .utils import OutlineMode

PLAYER_STATE_HEADER = "FLS-Player-State"


def _outline_fingerprint(course: Course) -> str:
    """A short digest of the outline's rows in order. A step's rows replace the ones at the
    same positions, so a page rendered before a row was added, moved or retired must not
    take them."""
    placements: list[str] = []
    for item in live_collection_items(course):
        placements.append(str(item.pk))
        if isinstance(item.child, CoursePart):
            placements.extend(
                f"{item.pk}/{part_item.pk}"
                for part_item in live_collection_items(item.child)
            )
    return hashlib.sha256(",".join(placements).encode()).hexdigest()[:16]


def player_state(
    course: Course, course_progress: CourseProgress, outline_mode: OutlineMode
) -> str:
    """The value a page sends back on a boosted step: the record, the outline mode and the
    outline's rows it was rendered with. A step whose value no longer matches gets the full
    page."""
    return f"{course_progress.pk}:{outline_mode.value}:{_outline_fingerprint(course)}"


def player_state_headers(
    course: Course, course_progress: CourseProgress, outline_mode: OutlineMode
) -> str:
    """The hx-headers JSON a player page renders on its boosted controls."""
    return json.dumps(
        {PLAYER_STATE_HEADER: player_state(course, course_progress, outline_mode)}
    )


def step_from_index(
    request: HttpRequest,
    course: Course,
    index: int,
    course_progress: CourseProgress | None,
    outline_mode: OutlineMode,
) -> int | None:
    """The index of the item a boosted step leaves, when the request can be answered with the
    changed rows only; None means render the full page."""
    if request.method != "GET" or request.headers.get("HX-Request") != "true":
        return None
    if (
        request.headers.get("HX-History-Restore-Request") == "true"
        or course_progress is None
    ):
        return None
    if request.headers.get(PLAYER_STATE_HEADER) != player_state(
        course, course_progress, outline_mode
    ):
        return None
    try:
        match = resolve(urlsplit(request.headers.get("HX-Current-URL", "")).path)
    except Resolver404:
        return None
    if (
        match.view_name != "learner_interface:view_course_item"
        or match.kwargs["course_slug"] != course.slug
    ):
        return None
    left: int = match.kwargs["index"]
    return left if left != index else None

"""Lookups over the two lists a course places content in, shared by the
outline and the actions that act on one of its rows."""

from __future__ import annotations

from typing import Literal, cast
from uuid import UUID

from panel_framework.context import PanelContext

from django.http import Http404, HttpRequest

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.models import Anchor
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    CourseReferencePart,
    Topic,
)
from freedom_ls.educator_interface.panels.common.ids import uuid_or_404
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.form_engine.models import Form, FormStrategy
from freedom_ls.learner_management.capabilities import can_view_course_questions

__all__ = [
    "CourseList",
    "all_collection_items",
    "course_list_items",
    "find_placement",
    "is_quiz",
    "may_view_questions",
    "reference_parts",
    "request_param",
    "resolve_anchor",
]

CourseList = Literal["learning_path", "reference"]


def is_quiz(child: object) -> bool:
    return isinstance(child, Form) and child.strategy == FormStrategy.QUIZ


def all_collection_items(
    items: list[ContentCollectionItem],
) -> list[ContentCollectionItem]:
    """The items and everything inside their parts, at any depth, in order."""
    flattened: list[ContentCollectionItem] = []
    for item in items:
        flattened.append(item)
        if isinstance(item.child, CoursePart):
            flattened.extend(all_collection_items(item.child.collection_items()))
    return flattened


def reference_parts(course: Course) -> list[CourseReferencePart]:
    """The course's own reference parts in order, each with its part."""
    return list(
        course.reference_parts.select_related("course_part").order_by("order", "pk")
    )


def course_list_items(
    course: Course, course_list: CourseList
) -> list[ContentCollectionItem]:
    """The collection items one list of the course places, at any depth.
    Reference parts are reached through the course's own reference parts,
    so a part the course does not list is never searched."""
    if course_list == "learning_path":
        return all_collection_items(course.collection_items())
    return [
        item
        for reference_part in reference_parts(course)
        for item in all_collection_items(reference_part.course_part.collection_items())
    ]


def may_view_questions(request: HttpRequest) -> bool:
    """Whether the viewer may see question detail in the request's organisation."""
    return can_view_course_questions(
        cast(User, request.user), cast(OrganisationScopedRequest, request).organisation
    )


def find_placement(
    course: Course, course_list: CourseList, pk: UUID
) -> ContentCollectionItem:
    """The collection item `pk` among the placements of one list of `course`.
    An id from any other course is as missing as a made-up one: a 404."""
    placement = next(
        (item for item in course_list_items(course, course_list) if item.pk == pk),
        None,
    )
    if placement is None:
        raise Http404
    return placement


def request_param(request: HttpRequest, name: str) -> str | None:
    """A parameter from the body of a POST, else the query string."""
    if request.method == "POST" and name in request.POST:
        return request.POST[name]
    return request.GET.get(name)


def resolve_anchor(ctx: PanelContext, course_list: CourseList) -> Anchor:
    """What a comment action acts on: the row its `item` parameter names,
    found among the course's own placements. A missing, malformed or foreign
    id, or a placement that is not a topic, is a 404."""
    course = cast(Course, ctx.instance)
    raw = request_param(ctx.request, "item")

    def load() -> Anchor:
        placement = find_placement(course, course_list, uuid_or_404(raw))
        child = placement.child
        if not isinstance(child, Topic):
            raise Http404
        return child

    return ctx.once(("comment_anchor", course.pk, course_list, raw), load)

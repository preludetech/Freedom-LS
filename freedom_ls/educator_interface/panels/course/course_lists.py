"""Lookups over the two lists a course places content in, shared by the
outline and the actions that act on one of its rows."""

from __future__ import annotations

from typing import Literal, cast
from uuid import UUID

from panel_framework.context import PanelContext

from django.http import Http404, HttpRequest

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.models import Anchor, ContentComment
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
from freedom_ls.form_engine.models import Form, FormPage, FormStrategy
from freedom_ls.learner_management.capabilities import can_view_course_questions

__all__ = [
    "CourseList",
    "all_collection_items",
    "anchor_withheld",
    "comment_withheld",
    "course_list_items",
    "find_part",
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


def anchor_withheld(request: HttpRequest, anchor: Anchor | None) -> bool:
    """Whether `anchor` belongs to a quiz the viewer may not see the questions
    of. Its comments may quote question detail, so they stay out of reach."""
    form = anchor.form if isinstance(anchor, FormPage) else anchor
    return is_quiz(form) and not may_view_questions(request)


def comment_withheld(request: HttpRequest, comment: ContentComment) -> bool:
    """Whether `comment` is on a quiz the viewer may not see the questions
    of, judged from the comment's own anchor. An anchor row that is gone can
    no longer be shown not to be a quiz, so a form or form page that is gone
    counts as one."""
    content_type = comment.content_type
    if content_type is None:
        return False
    anchor = comment.anchor
    if anchor is None:
        return content_type.model in {"form", "formpage"} and not may_view_questions(
            request
        )
    return anchor_withheld(request, anchor)


def find_part(course: Course, course_list: CourseList, pk: UUID) -> CoursePart:
    """The part `pk` among the parts of one list of `course`: a part inside
    the list at any depth or, for the reference list, a reference part's own
    part. Any other part is as missing as a made-up id: a 404."""
    parts = [
        item.child
        for item in course_list_items(course, course_list)
        if isinstance(item.child, CoursePart)
    ]
    if course_list == "reference":
        parts.extend(
            reference_part.course_part for reference_part in reference_parts(course)
        )
    found = next((part for part in parts if part.pk == pk), None)
    if found is None:
        raise Http404
    return found


def _find_anchor(
    course: Course,
    course_list: CourseList,
    item: str | None,
    page: str | None,
    part: str | None,
) -> Anchor | None:
    if part is not None:
        if item is not None or page is not None:
            raise Http404
        return find_part(course, course_list, uuid_or_404(part))
    if item is None:
        if page is not None:
            raise Http404
        return None
    child = find_placement(course, course_list, uuid_or_404(item)).child
    if page is None:
        if not isinstance(child, Topic | Form):
            raise Http404
        return child
    if not isinstance(child, Form):
        raise Http404
    page_pk = uuid_or_404(page)
    found = next(
        (form_page for form_page in child.pages.all() if form_page.pk == page_pk), None
    )
    if found is None:
        raise Http404
    return found


def resolve_anchor(ctx: PanelContext, course_list: CourseList) -> Anchor | None:
    """What a comment action acts on, from the request's `item` and `page`
    parameters: none of them is the course itself (None), `item` is the topic
    or form of that placement, `item` with `page` is a page of that form.
    `part` alone is a part of this list. A malformed or foreign id, a `part`
    with `item` or `page`, a page on a topic and a quiz the viewer may not
    see the questions of are all a 404."""
    course = cast(Course, ctx.instance)
    part = request_param(ctx.request, "part")
    item = request_param(ctx.request, "item")
    page = request_param(ctx.request, "page")

    def load() -> Anchor | None:
        anchor = _find_anchor(course, course_list, item, page, part)
        if anchor_withheld(ctx.request, anchor):
            raise Http404
        return anchor

    return ctx.once(("comment_anchor", course.pk, course_list, item, page, part), load)

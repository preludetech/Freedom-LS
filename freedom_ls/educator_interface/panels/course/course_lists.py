"""Lookups over the two lists a course places content in, shared by the
outline and the actions that act on one of its rows."""

from __future__ import annotations

from typing import Literal, cast
from urllib.parse import urlencode
from uuid import UUID

from panel_framework.context import PanelContext

from django.contrib.contenttypes.models import ContentType
from django.db.models import Model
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
from freedom_ls.educator_interface.panels.common.content_comment_access import (
    may_view_quiz_comments,
)
from freedom_ls.educator_interface.panels.common.ids import uuid_or_404
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.paths import interface_path
from freedom_ls.form_engine.models import Form, FormPage, is_quiz
from freedom_ls.learner_management.capabilities import can_view_course_questions
from freedom_ls.learner_management.queries import is_course_available_to_organisation
from freedom_ls.organisations.models import Organisation

__all__ = [
    "LINKED_COMMENT_PARAM",
    "CourseList",
    "all_collection_items",
    "anchor_withheld",
    "audit_organisation",
    "comment_in_context_url",
    "content_preview_url",
    "course_list_items",
    "find_placement",
    "is_quiz",
    "may_view_questions",
    "reference_parts",
    "request_param",
    "resolve_anchor",
]

CourseList = Literal["learning_path", "reference"]

#: Names the comment a link is to: on the Content tab, whose Preview opens, and
#: on the Preview, which starts at that comment.
LINKED_COMMENT_PARAM = "linked_comment"

#: The two lists a course places content in, in the order a preview link
#: looks for the content: the learning path first.
_COURSE_LISTS: tuple[CourseList, ...] = ("learning_path", "reference")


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


def may_view_questions(request: HttpRequest, course: Course) -> bool:
    """Whether the viewer may see the question detail of `course`. A course
    the organisation in view cannot use opens only through triage, so a grant
    held in that organisation opens nothing there: the site is asked."""
    organisation = cast(OrganisationScopedRequest, request).organisation
    if is_course_available_to_organisation(course, organisation):
        return can_view_course_questions(cast(User, request.user), organisation)
    return may_view_quiz_comments(request)


def audit_organisation(request: HttpRequest, course: Course) -> Organisation | None:
    """The organisation an entry about `course` belongs to. A course the
    organisation in view cannot use is someone else's, and naming the
    organisation would show its title in that organisation's log."""
    organisation = cast(OrganisationScopedRequest, request).organisation
    return (
        organisation
        if is_course_available_to_organisation(course, organisation)
        else None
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


def anchor_withheld(
    request: HttpRequest, course: Course, anchor: Anchor | None
) -> bool:
    """Whether `anchor` belongs to a quiz of `course` the viewer may not see
    the questions of. Its comments may quote question detail, so they stay
    out of reach."""
    form = anchor.form if isinstance(anchor, FormPage) else anchor
    return is_quiz(form) and not may_view_questions(request, course)


def _find_anchor(
    course: Course,
    course_list: CourseList,
    item: str | None,
    page: str | None,
) -> Anchor | None:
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
    or form of that placement, `item` with `page` is a page of that form. A
    malformed or foreign id, a course part, a page on a topic and a quiz the
    viewer may not see the questions of are all a 404."""
    course = cast(Course, ctx.instance)
    item = request_param(ctx.request, "item")
    page = request_param(ctx.request, "page")

    def load() -> Anchor | None:
        anchor = _find_anchor(course, course_list, item, page)
        if anchor_withheld(ctx.request, course, anchor):
            raise Http404
        return anchor

    return ctx.once(("comment_anchor", course.pk, course_list, item, page), load)


def _placement(
    course: Course, course_list: CourseList, content: Model
) -> ContentCollectionItem | None:
    content_type_id = ContentType.objects.get_for_model(content).pk
    return next(
        (
            item
            for item in course_list_items(course, course_list)
            if item.child_type_id == content_type_id and item.child_id == content.pk
        ),
        None,
    )


def content_preview_url(organisation: Organisation, comment: ContentComment) -> str:
    """The Preview of what `comment` is on, or an empty string when the
    content is no longer placed in its course. The learning path is searched
    before the reference list. A comment on the course itself opens the
    course details preview. The comment is named, so the Preview opens on it."""
    course_path = f"courses/{comment.course_id}/__tabs/content"
    if comment.content_type_id is None:
        path = interface_path(
            organisation,
            f"{course_path}/__panels/content/__actions/preview_course_details",
        )
        return f"{path}?{urlencode({LINKED_COMMENT_PARAM: str(comment.pk)})}"
    anchor = comment.anchor_row
    if anchor is None:
        return ""
    form = anchor.form if isinstance(anchor, FormPage) else anchor
    for course_list in _COURSE_LISTS:
        placement = _placement(comment.course, course_list, form)
        if placement is None:
            continue
        params = {"item": str(placement.pk)}
        if isinstance(anchor, FormPage):
            params["page"] = str(anchor.pk)
        params[LINKED_COMMENT_PARAM] = str(comment.pk)
        panel = "content" if course_list == "learning_path" else "reference"
        path = interface_path(
            organisation, f"{course_path}/__panels/{panel}/__actions/preview_content"
        )
        return f"{path}?{urlencode(params)}"
    return ""


def comment_in_context_url(organisation: Organisation, comment: ContentComment) -> str:
    """The course's Content tab, which opens the Preview of what `comment` is
    on over itself, at that comment. Empty when the content is no longer
    placed in the course."""
    if not content_preview_url(organisation, comment):
        return ""
    path = interface_path(organisation, f"courses/{comment.course_id}/__tabs/content")
    return f"{path}?{urlencode({LINKED_COMMENT_PARAM: str(comment.pk)})}"

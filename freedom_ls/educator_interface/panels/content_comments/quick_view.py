"""The quick view of one comment on the Content comments table."""

from __future__ import annotations

from typing import cast
from urllib.parse import urlencode
from uuid import UUID

from panel_framework.quick_view import QuickView

from django.contrib.contenttypes.models import ContentType
from django.db.models import Model
from django.http import HttpRequest

from freedom_ls.content_comments.models import (
    ContentComment,
    ContentCommentStatusChange,
)
from freedom_ls.content_comments.queries import (
    attach_anchor_facts,
    comment_thread,
    comments_on_site,
    with_thread,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.educator_interface.events import CONTENT_COMMENTS_CHANGED
from freedom_ls.educator_interface.forms import TriageBoxForm
from freedom_ls.educator_interface.panels.common.content_comment_access import (
    is_withheld,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.course.course_lists import (
    CourseList,
    course_list_items,
)
from freedom_ls.educator_interface.paths import interface_path
from freedom_ls.form_engine.models import FormPage
from freedom_ls.organisations.models import Organisation

__all__ = [
    "ContentCommentQuickView",
    "comment_thread_context",
    "content_preview_url",
    "read_comment_thread",
]

#: The two lists a course places content in, in the order a preview link
#: looks for the content: the learning path first.
_COURSE_LISTS: tuple[CourseList, ...] = ("learning_path", "reference")


def read_comment_thread(request: HttpRequest, pk: UUID) -> ContentComment:
    """The comment `pk` on the request's site with its replies and status
    changes, oldest first, and the facts `attach_anchor_facts` sets."""
    organisation = cast(OrganisationScopedRequest, request).organisation
    comment = with_thread(comments_on_site(organisation.site)).get(pk=pk)
    attach_anchor_facts([comment])
    return comment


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
    course details preview."""
    course_path = f"courses/{comment.course_id}/__tabs/content"
    if comment.content_type_id is None:
        return interface_path(
            organisation,
            f"{course_path}/__panels/content/__actions/preview_course_details",
        )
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
        panel = "content" if course_list == "learning_path" else "reference"
        path = interface_path(
            organisation, f"{course_path}/__panels/{panel}/__actions/preview_content"
        )
        return f"{path}?{urlencode(params)}"
    return ""


def comment_thread_context(
    request: HttpRequest,
    comment: ContentComment,
    *,
    form: TriageBoxForm | None = None,
    conflict: str = "",
) -> dict[str, object]:
    """What `partials/content_comment_thread.html` reads. `comment` comes from
    `read_comment_thread`, read after any write so the thread includes it;
    `form` is a bound box coming back with its errors, and `conflict` the
    message shown above the box when someone else changed the comment first.

    `thread` is the replies and status changes in date order. A comment the
    viewer may not read keeps its status changes, whose notes the template
    withholds, and drops its replies."""
    organisation = cast(OrganisationScopedRequest, request).organisation
    withheld = is_withheld(request, comment)
    thread = comment_thread(comment)
    if withheld:
        thread = [
            item for item in thread if isinstance(item, ContentCommentStatusChange)
        ]
    box = form or TriageBoxForm()
    resolved = comment.status == ContentComment.Status.RESOLVED
    box.fields["text"].widget.attrs["placeholder"] = (
        "Write a note to reopen with (optional)"
        if resolved
        else "Write a reply, or a note to resolve with"
    )
    actions_path = "content-comments/__actions"
    return {
        "comment": comment,
        "thread": thread,
        "withheld": withheld,
        "preview_url": content_preview_url(organisation, comment),
        "reply_url": interface_path(
            organisation, f"{actions_path}/reply_to_content_comment"
        ),
        "resolve_url": interface_path(
            organisation, f"{actions_path}/resolve_content_comment"
        ),
        "reopen_url": interface_path(
            organisation, f"{actions_path}/reopen_content_comment"
        ),
        "course_url": interface_path(organisation, f"courses/{comment.course_id}"),
        "source_file": comment.anchor_row.file_path if comment.anchor_row else "",
        "box": box,
        "box_label": "Note" if resolved else "Reply or note",
        "conflict": conflict,
    }


class ContentCommentQuickView(QuickView):
    """One comment with its replies and the box to answer it. The thread is
    its own partial because the actions answer with it alone."""

    template_name = "educator_interface/quick_views/content_comment.html"
    refresh_events = (CONTENT_COMMENTS_CHANGED,)

    def _comment(self) -> ContentComment:
        cached = self.__dict__.get("_thread")
        if cached is None:
            cached = read_comment_thread(self.request, self.instance.pk)
            self.__dict__["_thread"] = cached
        return cast(ContentComment, cached)

    def get_title(self) -> str:
        comment = self._comment()
        if comment.content_type_id is None:
            return str(comment.course.title)
        if comment.anchor_row is None:
            return "Deleted content"
        return str(comment.anchor_row.title)

    def get_subtitle(self) -> str:
        organisation = cast(OrganisationScopedRequest, self.request).organisation
        course = self._comment().course
        subtitle = str(course.title)
        shared_by = course.shared_by(organisation)
        return f"{subtitle} · Shared by {shared_by}" if shared_by else subtitle

    def get_context_data(self) -> dict[str, object]:
        return comment_thread_context(self.request, self._comment())

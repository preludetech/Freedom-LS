"""The actions that add to the comments on a course's content."""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast
from urllib.parse import urlencode

from panel_framework.actions import FormPanelAction, ModalPanelAction, changed_response
from panel_framework.context import PanelContext

from django import forms
from django.db.models import QuerySet
from django.http import Http404, HttpResponse
from django.shortcuts import render

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.models import ContentComment, kind_of
from freedom_ls.content_comments.queries import comments_on
from freedom_ls.content_comments.services import add_comment, add_reply
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.events import CONTENT_COMMENTS_CHANGED
from freedom_ls.educator_interface.forms import (
    ContentCommentForm,
    ContentCommentReplyForm,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.course.course_lists import (
    CourseList,
    comment_withheld,
    request_param,
    resolve_anchor,
)

__all__ = [
    "COMMENTS_LIST_ID",
    "AddContentCommentAction",
    "ContentCommentsAction",
    "ReplyToContentCommentAction",
    "comment_section_context",
]

#: The parameters that name the row a comment action acts on.
ANCHOR_PARAMS = ("item", "page", "part")

#: The element a Preview or dialog loads the comment list into.
COMMENTS_LIST_ID = "content-comments-list"


class _ContentCommentFormAction(FormPanelAction):
    """A form that opens from an outline row or a Preview. It resolves the
    row it acts on from the request, so a made-up or foreign id is a 404 on
    both the GET and the POST."""

    capability = None
    renders_in_footer = False
    stacked = True
    success_events = (CONTENT_COMMENTS_CHANGED,)

    def __init__(self, course_list: CourseList = "learning_path") -> None:
        self.course_list = course_list

    @property
    def is_inline(self) -> bool:
        # The form always opens in a dialog, though no footer holds its
        # trigger. Treated as inline, a post without htmx would answer with a
        # redirect and lose what was typed.
        return False


class AddContentCommentAction(_ContentCommentFormAction):
    """Leaves a comment on one row of the course, from its outline row."""

    action_name = "add_content_comment"
    label = "Comment"
    form_class = ContentCommentForm
    submit_buttons = [{"label": "Comment", "variant": "primary"}]

    def get_hidden_fields(self, ctx: PanelContext) -> dict[str, str]:
        resolve_anchor(ctx, self.course_list)
        params = {name: request_param(ctx.request, name) for name in ANCHOR_PARAMS}
        return {name: value for name, value in params.items() if value is not None}

    def get_form_title(self, ctx: PanelContext, form: forms.BaseForm) -> str:
        anchor = resolve_anchor(ctx, self.course_list)
        title = cast(Course, ctx.instance).title if anchor is None else anchor.title
        return f"Comment on {title}"

    def form_valid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        course = cast(Course, ctx.instance)
        data = cast(ContentCommentForm, form).cleaned_data
        request = cast(OrganisationScopedRequest, ctx.request)
        add_comment(
            course=course,
            anchor=resolve_anchor(ctx, self.course_list),
            kind=kind_of(data["reason"]),
            reason=data["reason"],
            text=data["text"],
            quote=data["quote"],
            author=cast(User, request.user),
            organisation=request.organisation,
        )
        return changed_response(self.get_success_events(course))


class ReplyToContentCommentAction(_ContentCommentFormAction):
    """Replies to one comment of the course, from the comment in a list. The
    comment is the row; its own anchor, not the request's, decides whether the
    viewer may reach it."""

    action_name = "reply_to_content_comment"
    label = "Reply"
    form_class = ContentCommentReplyForm
    row_param = "comment"
    submit_buttons = [{"label": "Reply", "variant": "primary"}]

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[ContentComment]:
        return ContentComment.objects.filter(course=cast(Course, ctx.instance))

    def get_row_object(self, ctx: PanelContext) -> ContentComment:
        comment = cast(ContentComment, super().get_row_object(ctx))
        if comment_withheld(ctx.request, comment):
            raise Http404
        return comment

    def get_form_title(self, ctx: PanelContext, form: forms.BaseForm) -> str:
        return "Reply to comment"

    def form_valid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        course = cast(Course, ctx.instance)
        request = cast(OrganisationScopedRequest, ctx.request)
        add_reply(
            comment=cast(ContentComment, self.get_row_object(ctx)),
            text=cast(ContentCommentReplyForm, form).cleaned_data["text"],
            author=cast(User, request.user),
            organisation=request.organisation,
        )
        return changed_response(self.get_success_events(course))


def comment_section_context(
    ctx: PanelContext, course_list: CourseList, anchor_query: Mapping[str, str]
) -> dict[str, str]:
    """The URLs the Comments section needs for one anchor: the Comment form's
    and the list's. `anchor_query` names the anchor as the actions read it,
    empty for the course itself."""
    query = f"?{urlencode(anchor_query)}" if anchor_query else ""
    return {
        "comment_url": AddContentCommentAction(course_list).get_action_url(ctx) + query,
        "comments_url": ContentCommentsAction(course_list).get_action_url(ctx) + query,
    }


class ContentCommentsAction(ModalPanelAction):
    """The comments on one row of the course. Fetched into the list element of
    a Preview it renders the list alone; any other request renders the whole
    dialog. Opening is a read, so there is nothing to submit."""

    action_name = "content_comments"
    label = "Comments"
    capability = None
    renders_in_footer = False
    stacked = False
    template_name = "educator_interface/modal/content_comments.html"
    list_template_name = "educator_interface/partials/content_comments_list.html"

    def __init__(self, course_list: CourseList = "learning_path") -> None:
        self.course_list = course_list

    @staticmethod
    def reply_url(ctx: PanelContext) -> str:
        """The reply form's URL, to which each comment adds its own pk."""
        return ReplyToContentCommentAction().get_action_url(ctx)

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        if ctx.request.headers.get("HX-Target") == COMMENTS_LIST_ID:
            anchor = resolve_anchor(ctx, self.course_list)
            return render(
                ctx.request,
                self.list_template_name,
                {
                    "comments": comments_on(cast(Course, ctx.instance), anchor),
                    "reply_url": self.reply_url(ctx),
                },
            )
        return super().render_fragment(ctx)

    def get_context_data(self, ctx: PanelContext) -> dict[str, object]:
        course = cast(Course, ctx.instance)
        anchor = resolve_anchor(ctx, self.course_list)
        params = {name: request_param(ctx.request, name) for name in ANCHOR_PARAMS}
        anchor_query = {name: value for name, value in params.items() if value}
        return {
            **super().get_context_data(ctx),
            **comment_section_context(ctx, self.course_list, anchor_query),
            "title": course.title if anchor is None else anchor.title,
            "comments": comments_on(course, anchor),
            "reply_url": self.reply_url(ctx),
        }

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        # Opening is a read; there is nothing to submit.
        raise Http404

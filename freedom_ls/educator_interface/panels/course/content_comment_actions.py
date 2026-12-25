"""The comments column of a content preview, and the actions that add to it."""

from __future__ import annotations

from typing import cast
from urllib.parse import urlencode

from panel_framework.actions import PanelAction
from panel_framework.context import PanelContext
from panel_framework.events import build_hx_trigger
from panel_framework.return_url import RETURN_URL_PARAM

from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import render

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.models import (
    QUOTE_LENGTH,
    TEXT_LENGTH,
    Anchor,
    ContentComment,
)
from freedom_ls.content_comments.queries import (
    comments_about,
    comments_on,
    with_thread,
)
from freedom_ls.content_comments.services import (
    CommentStatusConflict,
    add_comment,
    add_reply,
)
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
    LINKED_COMMENT_PARAM,
    CourseList,
    audit_organisation,
    request_param,
    resolve_anchor,
)

__all__ = [
    "PREVIEW_CONTENT",
    "PREVIEW_COURSE_DETAILS",
    "AddContentCommentAction",
    "ReplyToContentCommentAction",
    "comments_column_context",
]

#: The action names of the previews that hold the column, for the way back to
#: one after a save with JavaScript off.
PREVIEW_CONTENT = "preview_content"
PREVIEW_COURSE_DETAILS = "preview_course_details"


def _anchor_params(ctx: PanelContext) -> dict[str, str]:
    """The request's own `item` and `page`, which name what it comments on."""
    params = {name: request_param(ctx.request, name) for name in ("item", "page")}
    return {name: value for name, value in params.items() if value}


def _is_htmx(ctx: PanelContext) -> bool:
    return ctx.request.headers.get("HX-Request") == "true"


def _anchor_title(ctx: PanelContext, anchor: Anchor | None) -> str:
    return str(cast(Course, ctx.instance).title if anchor is None else anchor.title)


def comments_column_context(
    ctx: PanelContext,
    course_list: CourseList,
    *,
    comment_form: ContentCommentForm | None = None,
    reply_form: ContentCommentReplyForm | None = None,
    reply_to: ContentComment | None = None,
    added: ContentComment | None = None,
) -> dict[str, object]:
    """What `partials/content_comments_column.html` reads, for the content the
    request names. A bound form comes back with its text and errors, open;
    `reply_to` is the comment a bound `reply_form` answers. `added` is the
    comment just written or just replied to. `show_resolved` is the state of
    the "Show resolved" tick box, which rides on every post so a swap of the
    column keeps it. `linked` is the comment a link opened the preview at; a
    resolved one starts with the box ticked, so it shows."""
    comments = comments_on(cast(Course, ctx.instance), resolve_anchor(ctx, course_list))
    linked_pk = request_param(ctx.request, LINKED_COMMENT_PARAM)
    linked = next((c for c in comments if str(c.pk) == linked_pk), None)
    return {
        "comments": comments,
        "resolved_count": sum(
            comment.status == ContentComment.Status.RESOLVED for comment in comments
        ),
        "show_resolved": request_param(ctx.request, "show_resolved") == "1"
        or (linked is not None and linked.status == ContentComment.Status.RESOLVED),
        "linked": linked,
        "comment_form": comment_form or ContentCommentForm(),
        "reply_form": reply_form,
        "reply_to": reply_to,
        "added": added,
        "anchor_params": _anchor_params(ctx),
        "comment_url": AddContentCommentAction(course_list).get_action_url(ctx),
        "reply_url": ReplyToContentCommentAction(course_list).get_action_url(ctx),
        "quote_limit": QUOTE_LENGTH,
        "text_limit": TEXT_LENGTH,
        # Without JavaScript nothing can open the boxes, so they start open.
        "boxes_closed": _is_htmx(ctx),
    }


class _CommentsColumnAction(PanelAction):
    """A form in the comments column. It answers with the column alone, so
    the content beside it is never rendered, or logged as viewed, again. Only
    a POST is answered: the form is already in the preview."""

    capability = None
    renders_in_footer = False
    template_name = None
    success_events = (CONTENT_COMMENTS_CHANGED,)
    column_template_name = "educator_interface/partials/content_comments_column.html"
    dialog_template_name = "educator_interface/modal/content_comments.html"

    def __init__(self, course_list: CourseList = "learning_path") -> None:
        self.course_list = course_list

    def saved_response(self, ctx: PanelContext, added: ContentComment) -> HttpResponse:
        """The column with the new text in it, or, with JavaScript off, the
        way back to the preview."""
        if not _is_htmx(ctx):
            return HttpResponseRedirect(self._preview_url(ctx), status=303)
        context = comments_column_context(ctx, self.course_list, added=added)
        response = render(ctx.request, self.column_template_name, context)
        response["HX-Trigger"] = build_hx_trigger(
            self.get_success_events(cast(Course, ctx.instance))
        )
        return response

    def refused_response(
        self, ctx: PanelContext, context: dict[str, object]
    ) -> HttpResponse:
        """The column with the errors and the typed text; with JavaScript off,
        the same in a dialog over the page."""
        template = (
            self.column_template_name if _is_htmx(ctx) else self.dialog_template_name
        )
        anchor = resolve_anchor(ctx, self.course_list)
        return render(
            ctx.request,
            template,
            {**context, "title": _anchor_title(ctx, anchor)},
            status=422,
        )

    @staticmethod
    def _preview_url(ctx: PanelContext) -> str:
        params = _anchor_params(ctx)
        name = PREVIEW_CONTENT if params else PREVIEW_COURSE_DETAILS
        if return_url := ctx.request.POST.get(RETURN_URL_PARAM):
            params[RETURN_URL_PARAM] = return_url
        query = f"?{urlencode(params)}" if params else ""
        return f"{ctx.base_url}/__actions/{name}{query}"


class AddContentCommentAction(_CommentsColumnAction):
    """Leaves a comment on what a preview shows, on the text the educator
    selected or on the whole page."""

    action_name = "add_content_comment"
    label = "Comment"

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        anchor = resolve_anchor(ctx, self.course_list)
        form = ContentCommentForm(ctx.request.POST)
        if not form.is_valid():
            return self.refused_response(
                ctx, comments_column_context(ctx, self.course_list, comment_form=form)
            )
        request = cast(OrganisationScopedRequest, ctx.request)
        comment = add_comment(
            course=cast(Course, ctx.instance),
            anchor=anchor,
            author=cast(User, request.user),
            organisation=audit_organisation(request, cast(Course, ctx.instance)),
            **form.cleaned_data,
        )
        return self.saved_response(ctx, comment)


class ReplyToContentCommentAction(_CommentsColumnAction):
    """Replies to one comment on what a preview shows. A comment on anything
    else is a 404, so a reply passes the same gate as the preview."""

    action_name = "reply_to_content_comment"
    label = "Reply"
    row_param = "comment"

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[ContentComment]:
        return with_thread(
            comments_about(
                cast(Course, ctx.instance), resolve_anchor(ctx, self.course_list)
            )
        )

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        comment = cast(ContentComment, self.get_row_object(ctx))
        form = ContentCommentReplyForm(ctx.request.POST)
        if not form.is_valid():
            return self.refused_response(
                ctx,
                comments_column_context(
                    ctx, self.course_list, reply_form=form, reply_to=comment
                ),
            )
        request = cast(OrganisationScopedRequest, ctx.request)
        try:
            add_reply(
                comment=comment,
                text=form.cleaned_data["text"],
                author=cast(User, request.user),
                organisation=audit_organisation(request, cast(Course, ctx.instance)),
            )
        except CommentStatusConflict:
            form.add_error(
                "text",
                ValidationError(
                    "This comment was resolved since you opened the preview.",
                    code="comment_resolved",
                ),
            )
            return self.refused_response(
                ctx,
                comments_column_context(
                    ctx, self.course_list, reply_form=form, reply_to=comment
                ),
            )
        return self.saved_response(ctx, comment)

"""The buttons under a comment thread in the Content comments quick view."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from panel_framework.actions import PanelAction
from panel_framework.context import PanelContext
from panel_framework.events import build_hx_trigger

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import Http404, HttpResponse, HttpResponseRedirect
from django.shortcuts import render

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_comments.queries import attach_anchor_facts, comments_on_site
from freedom_ls.content_comments.services import (
    CommentStatusConflict,
    add_reply,
    reopen_comment,
    resolve_comment,
)
from freedom_ls.educator_interface.events import CONTENT_COMMENTS_CHANGED
from freedom_ls.educator_interface.forms import TriageBoxForm
from freedom_ls.educator_interface.panels.common.content_comment_access import (
    TRIAGE_CONTENT_COMMENTS,
    is_withheld,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.content_comments.quick_view import (
    comment_thread_context,
    read_comment_thread,
)
from freedom_ls.educator_interface.paths import interface_path

__all__ = [
    "ReopenCommentAction",
    "ReplyToCommentFromListAction",
    "ResolveCommentAction",
]

THREAD_TEMPLATE = "educator_interface/partials/content_comment_thread.html"


def _is_htmx(ctx: PanelContext) -> bool:
    return ctx.request.headers.get("HX-Request") == "true"


class _CommentThreadAction(PanelAction):
    """A button under a comment thread in the quick view. It answers with
    the comment thread alone, because the quick view does not refetch
    while its box holds text."""

    capability = TRIAGE_CONTENT_COMMENTS
    renders_in_footer = False
    template_name = None
    row_param = "comment"
    success_events = (CONTENT_COMMENTS_CHANGED,)

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[ContentComment]:
        organisation = cast(OrganisationScopedRequest, ctx.request).organisation
        return comments_on_site(organisation.site)

    def get_row_object(self, ctx: PanelContext) -> ContentComment:
        """The comment the request names. One the viewer may not read is a
        404, so a hand-built POST for a withheld quiz comment finds nothing."""
        comment = cast(ContentComment, super().get_row_object(ctx))
        attach_anchor_facts([comment])
        if is_withheld(ctx.request, comment):
            raise Http404
        return comment

    def thread_response(
        self,
        ctx: PanelContext,
        comment: ContentComment,
        *,
        form: TriageBoxForm | None = None,
        conflict: str = "",
        status: int = 200,
    ) -> HttpResponse:
        """The comment thread as it now stands; with JavaScript off, the way
        back to the list, with what happened as a flash message."""
        if not _is_htmx(ctx):
            return self._list_redirect(ctx, form, conflict)
        context = comment_thread_context(
            ctx.request,
            read_comment_thread(ctx.request, comment.pk),
            form=form,
            conflict=conflict,
        )
        response = render(
            ctx.request,
            THREAD_TEMPLATE,
            {**context, "status_oob": True},
            status=status,
        )
        if status == 200:
            response["HX-Trigger"] = build_hx_trigger(self.get_success_events(comment))
        return response

    @staticmethod
    def _list_redirect(
        ctx: PanelContext, form: TriageBoxForm | None, conflict: str
    ) -> HttpResponse:
        organisation = cast(OrganisationScopedRequest, ctx.request).organisation
        if conflict:
            messages.error(ctx.request, conflict)
        elif form is not None:
            for errors in form.errors.values():
                for error in errors:
                    messages.error(ctx.request, str(error))
        else:
            messages.success(ctx.request, "Saved")
        return HttpResponseRedirect(
            interface_path(organisation, "content-comments"), status=303
        )

    def conflict_response(
        self, ctx: PanelContext, comment: ContentComment, form: TriageBoxForm
    ) -> HttpResponse:
        """The answer when someone else moved the comment first: the thread as
        it now stands with what they did named above the box, and the typed
        text kept. `comment.status` is the status the service found."""
        what = (
            "resolved"
            if comment.status == ContentComment.Status.RESOLVED
            else "reopened"
        )
        return self.thread_response(
            ctx,
            comment,
            form=form,
            conflict=f"Someone else has already {what} this comment.",
            status=422,
        )

    def change_status(
        self,
        ctx: PanelContext,
        comment: ContentComment,
        form: TriageBoxForm,
        change: Callable[[], object],
    ) -> HttpResponse:
        """Runs `change`, answering with the thread. A refused note or a
        status someone else already set is a 422 that keeps the typed text."""
        try:
            change()
        except CommentStatusConflict:
            return self.conflict_response(ctx, comment, form)
        except ValidationError as error:
            # The errors themselves, not their messages, so their codes survive.
            form.add_error(
                "body",
                [each for errors in error.error_dict.values() for each in errors],
            )
            return self.thread_response(ctx, comment, form=form, status=422)
        return self.thread_response(ctx, comment)


class ReplyToCommentFromListAction(_CommentThreadAction):
    """Replies to a comment from the quick view. The reply is a site-level
    entry: it names no organisation, because the list spans them all."""

    action_name = "reply_to_content_comment"
    label = "Reply"

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        comment = self.get_row_object(ctx)
        form = TriageBoxForm(ctx.request.POST)
        text = form.cleaned_data["body"] if form.is_valid() else ""
        if form.is_valid() and not text:
            form.add_error(
                "body",
                ValidationError(
                    form.fields["body"].error_messages["required"], code="required"
                ),
            )
        if form.errors:
            return self.thread_response(ctx, comment, form=form, status=422)
        return self.change_status(
            ctx,
            comment,
            form,
            lambda: add_reply(
                comment=comment,
                text=text,
                author=cast(User, ctx.request.user),
                organisation=None,
            ),
        )


class ResolveCommentAction(_CommentThreadAction):
    """Resolves a comment with the note in the box, which a resolve requires."""

    action_name = "resolve_content_comment"
    label = "Resolve"

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        comment = self.get_row_object(ctx)
        form = TriageBoxForm(ctx.request.POST)
        note = form.cleaned_data["body"] if form.is_valid() else ""
        if form.is_valid() and not note:
            form.add_error(
                "body",
                ValidationError(
                    "Write a note to resolve this comment.", code="required"
                ),
            )
        if form.errors:
            return self.thread_response(ctx, comment, form=form, status=422)
        return self.change_status(
            ctx,
            comment,
            form,
            lambda: resolve_comment(
                comment=comment,
                note=note,
                changed_by=cast(User, ctx.request.user),
            ),
        )


class ReopenCommentAction(_CommentThreadAction):
    """Reopens a resolved comment, with the box's text as an optional note."""

    action_name = "reopen_content_comment"
    label = "Reopen"

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        comment = self.get_row_object(ctx)
        form = TriageBoxForm(ctx.request.POST)
        if not form.is_valid():
            return self.thread_response(ctx, comment, form=form, status=422)
        return self.change_status(
            ctx,
            comment,
            form,
            lambda: reopen_comment(
                comment=comment,
                changed_by=cast(User, ctx.request.user),
                note=form.cleaned_data["body"],
            ),
        )

"""The actions that add to the comments on a course's content."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import FormPanelAction, changed_response
from panel_framework.context import PanelContext

from django import forms
from django.http import HttpResponse

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.models import kind_of
from freedom_ls.content_comments.services import add_comment
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.events import CONTENT_COMMENTS_CHANGED
from freedom_ls.educator_interface.forms import ContentCommentForm
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.course.course_lists import (
    CourseList,
    request_param,
    resolve_anchor,
)

__all__ = ["AddContentCommentAction"]

#: The parameters that name the row a comment action acts on.
ANCHOR_PARAMS = ("item", "page", "part")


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

    def get_hidden_fields(self, ctx: PanelContext) -> dict[str, str]:
        resolve_anchor(ctx, self.course_list)
        params = {name: request_param(ctx.request, name) for name in ANCHOR_PARAMS}
        return {name: value for name, value in params.items() if value is not None}


class AddContentCommentAction(_ContentCommentFormAction):
    """Leaves a comment on one row of the course, from its outline row."""

    action_name = "add_content_comment"
    label = "Comment"
    form_class = ContentCommentForm
    submit_buttons = [{"label": "Comment", "variant": "primary"}]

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

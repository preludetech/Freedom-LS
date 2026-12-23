"""The content comments section: every comment on the site, for the people who triage them."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import PanelAction
from panel_framework.scoping import ScopeDenied
from panel_framework.views import ListViewConfig

from django.db.models import Model
from django.http import HttpRequest

from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_comments.queries import comments_on_site
from freedom_ls.educator_interface.events import CONTENT_COMMENTS_CHANGED
from freedom_ls.educator_interface.panels.common.content_comment_access import (
    TRIAGE_CONTENT_COMMENTS,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
    OrganisationSectionConfig,
)
from freedom_ls.educator_interface.panels.content_comments.actions import (
    ReopenCommentAction,
    ReplyToCommentFromListAction,
    ResolveCommentAction,
)
from freedom_ls.educator_interface.panels.content_comments.data_tables import (
    ContentCommentTable,
)
from freedom_ls.educator_interface.panels.content_comments.quick_view import (
    ContentCommentQuickView,
)
from freedom_ls.educator_interface.paths import interface_path

__all__ = ["ContentCommentConfig"]


class ContentCommentConfig(OrganisationSectionConfig, ListViewConfig):
    url_name = "content-comments"
    menu_label = "Content comments"
    icon = "comment"
    model = ContentComment
    list_view = ContentCommentTable
    table_key = "content_comments"
    view_capability = TRIAGE_CONTENT_COMMENTS
    intro_template_name = "educator_interface/panels/content_comments_intro.html"
    quick_view = ContentCommentQuickView
    refresh_events = (CONTENT_COMMENTS_CHANGED,)

    @classmethod
    def get_actions(cls, request: HttpRequest) -> list[PanelAction]:
        return [
            ReplyToCommentFromListAction(),
            ResolveCommentAction(),
            ReopenCommentAction(),
        ]

    @classmethod
    def get_cell_context(cls, request: HttpRequest) -> dict[str, object]:
        organisation = cast(OrganisationScopedRequest, request).organisation
        return {"comments_url": interface_path(organisation, "content-comments")}

    @classmethod
    def authorise_instance(cls, request: HttpRequest, instance: Model) -> None:
        organisation = cast(OrganisationScopedRequest, request).organisation
        if not comments_on_site(organisation.site).filter(pk=instance.pk).exists():
            raise ScopeDenied

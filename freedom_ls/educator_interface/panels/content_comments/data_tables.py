"""The content comments table."""

from __future__ import annotations

from dataclasses import replace
from typing import cast

from panel_framework.tables import Column, DataTable

from django.db.models import QuerySet
from django.http import HttpRequest

from freedom_ls.content_comments.queries import comments_on_site
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.common.tables import _course_title_column

__all__ = ["ContentCommentTable"]


class ContentCommentTable(DataTable):
    """Every comment on the site, newest first, whichever organisation's
    course it is on."""

    default_sort = "-created_at"
    noun = "comments"
    noun_singular = "comment"
    empty_message = "No one has commented on a course yet."
    empty_no_results = "No comments match these filters."

    @staticmethod
    def get_queryset(request: HttpRequest) -> QuerySet:
        organisation = cast(OrganisationScopedRequest, request).organisation
        return comments_on_site(organisation.site).prefetch_related("anchor")

    @staticmethod
    def get_columns() -> list[Column]:
        return [
            Column(
                header="Content",
                template_name="educator_interface/data-table-cells/content_comment_content.html",
                card="primary",
            ),
            replace(
                _course_title_column(
                    "Course", "course.title", "courses/{course.pk}", attr="course"
                ),
                sortable=True,
                sort_field="course__title",
            ),
            Column(
                header="Status",
                template_name="cotton/data-table-cells/text.html",
                attr="get_status_display",
                sortable=True,
                sort_field="status",
            ),
            Column(
                header="Age",
                template_name="cotton/data-table-cells/time_since.html",
                attr="created_at",
                sortable=True,
            ),
        ]

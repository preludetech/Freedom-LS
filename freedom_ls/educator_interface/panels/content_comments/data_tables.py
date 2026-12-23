"""The content comments table."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import cast

from panel_framework.filters import TableFilter
from panel_framework.tables import Column, DataTable, TableQuery

from django.core.paginator import Page
from django.db.models import QuerySet
from django.http import HttpRequest

from freedom_ls.content_comments.queries import attach_anchor_facts, comments_on_site
from freedom_ls.educator_interface.panels.common.content_comment_access import (
    is_withheld,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.common.tables import _course_title_column
from freedom_ls.educator_interface.panels.content_comments.filters import (
    STATUS_FILTER,
    CommentAgeFilter,
    CommentCourseFilter,
    CommentTagFilter,
)

__all__ = ["ContentCommentTable"]


class ContentCommentTable(DataTable):
    """Every comment on the site, newest first, whichever organisation's
    course it is on."""

    default_sort = "-created_at"
    noun = "comments"
    noun_singular = "comment"
    empty_message = "No one has commented on a course yet."
    empty_no_results = "No comments match these filters."
    card_template_name = "educator_interface/partials/content_comment_card.html"
    cards_when_narrow = True

    @staticmethod
    def get_queryset(request: HttpRequest) -> QuerySet:
        organisation = cast(OrganisationScopedRequest, request).organisation
        return comments_on_site(organisation.site)

    @classmethod
    def get_rows(
        cls,
        request: HttpRequest,
        queryset: QuerySet | Sequence[object],
        query: TableQuery,
    ) -> Page:
        page_obj = super().get_rows(request, queryset, query)
        comments = list(page_obj.object_list)
        attach_anchor_facts(comments)
        for comment in comments:
            comment.withheld = is_withheld(request, comment)
            comment.source_file = (
                comment.anchor_row.file_path if comment.anchor_row else ""
            )
        return page_obj

    @staticmethod
    def get_filters() -> list[TableFilter]:
        return [
            CommentCourseFilter("course", "Course", lookup="course"),
            CommentTagFilter("tag", "Tag"),
            STATUS_FILTER,
            CommentAgeFilter("age", "Age"),
        ]

    @staticmethod
    def get_columns() -> list[Column]:
        return [
            Column(
                header="Content",
                template_name="educator_interface/data-table-cells/content_comment_content.html",
                card="primary",
            ),
            Column(
                header="Tags",
                template_name="educator_interface/data-table-cells/content_comment_tags.html",
                card="md_only",
            ),
            Column(
                header="Source file",
                template_name="cotton/data-table-cells/text.html",
                attr="source_file",
                card="md_only",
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

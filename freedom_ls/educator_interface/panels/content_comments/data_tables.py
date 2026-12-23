"""The content comments table."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from typing import Protocol, cast

from panel_framework.filters import TableFilter
from panel_framework.tables import Column, DataTable, ExportColumn, TableQuery

from django.core.paginator import Page
from django.db.models import Model, QuerySet
from django.http import HttpRequest
from django.utils import timezone

from freedom_ls.content_comments.models import (
    ContentComment,
    ContentCommentStatusChange,
)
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

__all__ = ["ContentCommentTable", "ExportRequest"]

#: What a withheld quiz comment's text, quote and resolve note read in the CSV.
WITHHELD_EXPORT_TEXT = "Needs permission to view quiz questions"


class ExportRequest(HttpRequest):
    """A request that carries the export's quiz answer, stored while the site
    and the viewer's roles are still known, because the CSV streams after
    the request's site is cleared."""

    may_view_quiz_comments: bool


class _ExportComment(Protocol):
    """A comment with the facts `prepare_export_rows` sets on it."""

    withheld: bool
    source_file: str
    latest_resolve: ContentCommentStatusChange | None


def _when(moment: datetime) -> str:
    return timezone.localtime(moment).isoformat()


def _comment(row: Model) -> ContentComment:
    return cast(ContentComment, row)


def _facts(row: Model) -> _ExportComment:
    return cast(_ExportComment, row)


def _withholdable(row: Model, value: str) -> str:
    return WITHHELD_EXPORT_TEXT if _facts(row).withheld else value


def _export_content_title(row: Model) -> str:
    anchor = _comment(row).anchor_row
    return str(getattr(anchor, "title", "")) if anchor else ""


def _export_content_type(row: Model) -> str:
    content_type = _comment(row).content_type
    return "Course" if content_type is None else str(content_type.name).capitalize()


def _export_tags(row: Model) -> str:
    return ", ".join(_comment(row).tag_labels)


def _export_date(row: Model) -> str:
    return _when(_comment(row).created_at)


def _export_author(row: Model) -> str:
    author = _comment(row).author
    return "" if author is None else author.display_name


def _export_text(row: Model) -> str:
    return _withholdable(row, _comment(row).text)


def _export_quote(row: Model) -> str:
    return _withholdable(row, _comment(row).quote)


def _export_changed(row: Model) -> str:
    return "Yes" if _comment(row).content_changed else "No"


def _export_retired(row: Model) -> str:
    return "Yes" if _comment(row).content_retired else "No"


def _export_resolve_note(row: Model) -> str:
    latest = _facts(row).latest_resolve
    return "" if latest is None else _withholdable(row, latest.note)


def _export_resolve_person(row: Model) -> str:
    latest = _facts(row).latest_resolve
    if latest is None:
        return ""
    if latest.changed_by is not None:
        return latest.changed_by.display_name
    return latest.api_key_name


def _export_resolve_date(row: Model) -> str:
    latest = _facts(row).latest_resolve
    return "" if latest is None else _when(latest.created_at)


def _latest_resolves(
    comments: Sequence[ContentComment],
) -> dict[object, ContentCommentStatusChange]:
    """The newest resolve of each comment, in one query. The site is named
    from the comments, because the managers no longer filter by it once the
    CSV streams."""
    latest: dict[object, ContentCommentStatusChange] = {}
    changes = (
        ContentCommentStatusChange.objects.filter(
            site_id=comments[0].site_id,
            comment_id__in=[comment.pk for comment in comments],
            status=ContentComment.Status.RESOLVED,
        )
        .select_related("changed_by")
        .order_by("created_at")
    )
    for change in changes:
        latest[change.comment_id] = change
    return latest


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
    def get_export_columns() -> list[ExportColumn]:
        return [
            ExportColumn("Content title", _export_content_title),
            ExportColumn("Content type", _export_content_type),
            ExportColumn("Course", "course.title"),
            ExportColumn("Source file", "source_file"),
            ExportColumn("Tags", _export_tags),
            ExportColumn("Status", "get_status_display"),
            ExportColumn("Date", _export_date),
            ExportColumn("Author", _export_author),
            ExportColumn("Text", _export_text),
            ExportColumn("Quote", _export_quote),
            ExportColumn("Content changed", _export_changed),
            ExportColumn("Content retired", _export_retired),
            ExportColumn("Latest resolve note", _export_resolve_note),
            ExportColumn("Latest resolve person", _export_resolve_person),
            ExportColumn("Latest resolve date", _export_resolve_date),
        ]

    @classmethod
    def prepare_export_rows(cls, request: HttpRequest, rows: list[Model]) -> None:
        comments = cast(list[ContentComment], rows)
        if not comments:
            return
        attach_anchor_facts(comments)
        latest = _latest_resolves(comments)
        may_view_quiz = cast(ExportRequest, request).may_view_quiz_comments
        for comment in comments:
            facts = _facts(comment)
            facts.withheld = comment.is_quiz_comment and not may_view_quiz
            facts.source_file = (
                comment.anchor_row.file_path if comment.anchor_row else ""
            )
            facts.latest_resolve = latest.get(comment.pk)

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
            replace(
                _course_title_column(
                    "Course", "course.title", "courses/{course.pk}", attr="course"
                ),
                sortable=True,
                sort_field="course__title",
            ),
            Column(
                header="Tags",
                template_name="educator_interface/data-table-cells/content_comment_tags.html",
                card="md_only",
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
                template_name="educator_interface/data-table-cells/age.html",
                attr="created_at",
                sortable=True,
            ),
            Column(
                header="Source file",
                template_name="cotton/data-table-cells/text.html",
                attr="source_file",
                card="md_only",
            ),
        ]

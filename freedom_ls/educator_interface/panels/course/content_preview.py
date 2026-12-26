"""The course outline table and the educator's content previews."""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from types import MappingProxyType
from typing import Literal, TypedDict, cast
from uuid import UUID

from panel_framework.actions import (
    PanelAction,
    count_phrase,
    denied_response,
)
from panel_framework.context import PanelContext
from panel_framework.panels import DataTablePanel
from panel_framework.tables import Column, DataTable, TableQuery

from django.core.exceptions import PermissionDenied
from django.core.paginator import Page, Paginator
from django.db.models import Model, QuerySet, prefetch_related_objects
from django.http import Http404, HttpRequest, HttpResponse
from django.utils.html import strip_tags

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.models import Anchor
from freedom_ls.content_comments.queries import (
    AnchorKey,
    anchor_key,
    attach_anchor_facts,
    comments_on_site,
    open_comment_counts,
)
from freedom_ls.content_engine.course_details import course_details_context
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.educator_interface.events import CONTENT_COMMENTS_CHANGED
from freedom_ls.educator_interface.panels.common.content_comment_access import (
    may_triage_content_comments,
)
from freedom_ls.educator_interface.panels.common.ids import uuid_or_404
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.course.content_comment_actions import (
    PREVIEW_CONTENT,
    PREVIEW_COURSE_DETAILS,
    AddContentCommentAction,
    ReplyToContentCommentAction,
    comments_column_context,
)
from freedom_ls.educator_interface.panels.course.course_lists import (
    LINKED_COMMENT_PARAM,
    CourseList,
    all_collection_items,
    audit_organisation,
    content_preview_url,
    find_placement,
    is_quiz,
    may_view_questions,
    reference_parts,
)
from freedom_ls.form_engine.conditions import full_path
from freedom_ls.form_engine.models import Form, FormPage, FormStrategy
from freedom_ls.form_engine.queries import (
    count_sitting_questions,
    drawing_page_counts,
    format_quiz_time_limit,
)
from freedom_ls.learner_management.capabilities import (
    record_question_view,
)
from freedom_ls.learner_management.queries import is_course_available_to_organisation
from freedom_ls.role_based_permissions.loader import get_role_config

__all__ = [
    "COURSE_DETAILS_TITLE",
    "CourseContentPanel",
    "CourseOutlineTable",
    "CourseReferencePanel",
    "OutlineRow",
    "PreviewContentAction",
    "PreviewCourseDetailsAction",
    "ReferenceOutlineTable",
    "_condition_question_text",
    "_form_page_rows",
    "_form_preview_context",
    "_outline_content_count",
    "_outline_item_rows",
    "_preview_available",
    "outline_rows",
    "preview_sequence",
    "reference_rows",
]


COURSE_DETAILS_TITLE = "Course details"


@dataclass(frozen=True)
class OutlineRow:
    """One row of the course outline table: the course details, a part, a
    topic, a form or one page of a multi-page form. A group row (a part, a
    multi-page form) holds its rows in `children`. `preview_query` is the
    Preview trigger's query string, empty for a part, which has nothing to
    show. A `note` row carries only that text. A quiz or quiz page row the
    viewer may not preview is withheld: its `preview_query` is empty, and the
    quiz's own row says its questions are hidden."""

    number: str
    title: str
    kind: Literal["course", "part", "topic", "form", "quiz", "page"]
    preview_query: str = ""
    children: tuple[OutlineRow, ...] = ()
    note: str = ""
    # The form a page row belongs to, so its Preview names both.
    form_title: str = ""
    # The collection item and form page this row previews, for finding it in
    # its preview sequence. None for a part, a note and the course row.
    item_pk: UUID | None = None
    page_pk: UUID | None = None
    retired: bool = False
    preview_withheld: bool = False
    # The content type and pk comments on this row are stored under. None for
    # the course row, a part, a note, and a placement whose child no longer exists.
    anchor_type: int | None = None
    anchor_pk: UUID | None = None
    open_comments: int = 0
    # The pks of the rows that put this row in the outline, from the top level
    # down: each collection item, under the reference part that lists it in the
    # reference outline. It tells apart two placements of one part or form.
    outline_path: tuple[UUID, ...] = ()

    @property
    def open_comments_inside(self) -> int:
        """The open comments on every row inside this one, at any depth."""
        return sum(child.open_comments_total for child in self.children)

    @property
    def open_comments_total(self) -> int:
        return self.open_comments + self.open_comments_inside

    @property
    def has_preview(self) -> bool:
        return not self.note and (self.kind == "course" or bool(self.preview_query))

    @property
    def kind_label(self) -> str:
        return {
            "course": "Course",
            "part": "Part",
            "topic": "Topic",
            "form": "Form",
            "quiz": "Quiz",
            "page": "Page",
        }[self.kind]

    @property
    def icon(self) -> str:
        return {"part": "folder", "form": "form", "quiz": "form", "page": "form"}.get(
            self.kind, "topic"
        )


OpenCounts = Mapping[AnchorKey | None, int]
NO_OPEN_COMMENTS: OpenCounts = MappingProxyType({})


class _AnchorFields(TypedDict, total=False):
    anchor_type: int
    anchor_pk: UUID
    open_comments: int


def _anchor_fields(anchor: Model | None, open_counts: OpenCounts) -> _AnchorFields:
    """The `OutlineRow` fields that tie a row to the comments on `anchor`. A
    row with no anchor shows no count, so it never picks up the course-wide
    one."""
    if anchor is None:
        return {}
    key = anchor_key(cast(Anchor, anchor))
    return {
        "anchor_type": key[0],
        "anchor_pk": key[1],
        "open_comments": open_counts.get(key, 0),
    }


def _form_page_rows(
    item: ContentCollectionItem,
    form: Form,
    number: str,
    *,
    withheld: bool,
    open_counts: OpenCounts = NO_OPEN_COMMENTS,
) -> tuple[OutlineRow, ...]:
    """One row per page of a form, each previewing that page alone, or
    withheld when the form is a quiz the viewer may not preview."""
    return tuple(
        OutlineRow(
            number=f"{number}.{position}",
            title=page.title or f"Page {position}",
            kind="page",
            preview_query="" if withheld else f"item={item.pk}&page={page.pk}",
            form_title=form.title,
            item_pk=item.pk,
            page_pk=page.pk,
            retired=page.is_retired,
            preview_withheld=withheld,
            **_anchor_fields(page, open_counts),
        )
        for position, page in enumerate(form.pages.all(), start=1)
    )


def _part_row(
    part: CoursePart,
    number: str,
    *,
    nested: bool,
    may_view_questions: bool,
    open_counts: OpenCounts,
    path: tuple[UUID, ...],
) -> OutlineRow:
    """A part's group row holding a row for each of its collection items,
    or a note when it has none."""
    children = tuple(
        _outline_item_rows(
            item,
            f"{number}.{position}",
            nested=True,
            may_view_questions=may_view_questions,
            open_counts=open_counts,
            parent_path=path,
        )
        for position, item in enumerate(part.collection_items(), start=1)
    )
    return OutlineRow(
        number=number if nested else f"{number}.",
        title=part.title,
        kind="part",
        retired=part.is_retired,
        outline_path=path,
        children=children
        or (
            OutlineRow(number="", title="", kind="part", note="No items in this part."),
        ),
    )


def _outline_item_rows(
    item: ContentCollectionItem,
    number: str,
    *,
    nested: bool,
    may_view_questions: bool,
    open_counts: OpenCounts,
    parent_path: tuple[UUID, ...] = (),
) -> OutlineRow:
    """The row for one collection item, with its children set. A part holds
    its items (or a note when it has none) and a form with more than one page
    holds its pages; a form with one page is a single row that previews intro
    and page together. A quiz the viewer may not preview keeps its rows with
    the preview withheld."""
    child = item.child
    label = number if nested else f"{number}."
    path = (*parent_path, item.pk)
    if isinstance(child, CoursePart):
        return _part_row(
            child,
            number,
            nested=nested,
            may_view_questions=may_view_questions,
            open_counts=open_counts,
            path=path,
        )
    quiz = is_quiz(child)
    withheld = quiz and not may_view_questions
    preview_query = "" if withheld else f"item={item.pk}"
    if isinstance(child, Form):
        form_kind: Literal["form", "quiz"] = "quiz" if quiz else "form"
        pages = _form_page_rows(
            item, child, number, withheld=withheld, open_counts=open_counts
        )
        if len(pages) > 1:
            return OutlineRow(
                number=label,
                title=child.title,
                kind=form_kind,
                preview_query=preview_query,
                item_pk=item.pk,
                outline_path=path,
                children=pages,
                retired=child.is_retired,
                preview_withheld=withheld,
                **_anchor_fields(child, open_counts),
            )
        kind: Literal["form", "quiz", "topic"] = form_kind
    else:
        kind = "topic"
    return OutlineRow(
        number=label,
        title=str(getattr(child, "title", "")),
        kind=kind,
        preview_query=preview_query,
        item_pk=item.pk,
        retired=child is not None and child.is_retired,
        preview_withheld=withheld,
        **_anchor_fields(child, open_counts),
    )


def _prefetch_form_pages(items: list[ContentCollectionItem]) -> None:
    """One pages query covers every form among the items at any depth, so
    the count stays flat as forms grow."""
    forms = [
        item.child
        for item in all_collection_items(items)
        if isinstance(item.child, Form)
    ]
    prefetch_related_objects(forms, "pages")


def outline_rows(
    course: Course,
    *,
    may_view_questions: bool,
    open_counts: OpenCounts = NO_OPEN_COMMENTS,
) -> list[OutlineRow]:
    """The top-level rows of the course outline: the course details first,
    then every collection item in order, numbered as the learner outline
    numbers them, each holding its own child rows."""
    items = course.collection_items()
    _prefetch_form_pages(items)
    rows = [
        OutlineRow(
            number="",
            title=COURSE_DETAILS_TITLE,
            kind="course",
            open_comments=open_counts.get(None, 0),
        )
    ]
    rows.extend(
        _outline_item_rows(
            item,
            str(position),
            nested=False,
            may_view_questions=may_view_questions,
            open_counts=open_counts,
        )
        for position, item in enumerate(items, start=1)
    )
    if not items:
        rows.append(
            OutlineRow(
                number="",
                title="",
                kind="course",
                note="No content in this course yet.",
            )
        )
    return rows


def preview_sequence(rows: Sequence[OutlineRow]) -> list[OutlineRow]:
    """The rows of one outline list a preview can step through, depth first:
    the course details row and every topic, form and form page. Parts and
    notes have nothing to show. A part placed twice repeats its rows with the
    same preview address, which is stepped through once, where it first
    comes."""
    sequence: list[OutlineRow] = []
    for row in rows:
        if row.has_preview:
            sequence.append(row)
        sequence.extend(preview_sequence(row.children))
    # The open preview is found by its address, so a repeat would send Next
    # back round to itself.
    return list({(row.item_pk, row.page_pk): row for row in sequence}.values())


def _stepping_urls(
    ctx: PanelContext,
    sequence: list[OutlineRow],
    index: int,
    course_list: CourseList,
) -> dict[str, str]:
    """The URLs of the rows either side of `index`, empty at either end. The
    course row opens the course details preview; any other row opens this
    list's content preview."""

    def url(row: OutlineRow) -> str:
        if row.kind == "course":
            return PreviewCourseDetailsAction().get_action_url(ctx)
        content = PreviewContentAction(course_list=course_list).get_action_url(ctx)
        return f"{content}?{row.preview_query}"

    return {
        "previous_url": url(sequence[index - 1]) if index > 0 else "",
        "next_url": url(sequence[index + 1]) if index + 1 < len(sequence) else "",
    }


def reference_rows(
    course: Course,
    *,
    may_view_questions: bool,
    open_counts: OpenCounts = NO_OPEN_COMMENTS,
) -> list[OutlineRow]:
    """One group row per reference part of the course, in order, numbered
    within the reference list. There is no course details row: the course
    content outline already carries it."""
    listed = reference_parts(course)
    _prefetch_form_pages(
        [
            item
            for reference_part in listed
            for item in reference_part.course_part.collection_items()
        ]
    )
    rows = [
        _part_row(
            reference_part.course_part,
            str(position),
            nested=False,
            may_view_questions=may_view_questions,
            open_counts=open_counts,
            path=(reference_part.pk,),
        )
        for position, reference_part in enumerate(listed, start=1)
    ]
    return rows or [
        OutlineRow(
            number="",
            title="",
            kind="course",
            note="No reference material in this course yet.",
        )
    ]


def _preview_available(request: HttpRequest, course: Course) -> bool:
    """Content previews are for courses available to the organisation in
    view; a course listed only because the organisation holds a
    registration on it shows its details but not its content. A viewer who
    triages content comments previews any course on the site, since the
    comments are written against the preview."""
    organisation = cast(OrganisationScopedRequest, request).organisation
    return is_course_available_to_organisation(
        course, organisation
    ) or may_triage_content_comments(request)


def _outline_content_count(rows: Sequence[OutlineRow]) -> int:
    """The outline's items at every depth: neither the course details row
    nor a note is one."""
    return sum(
        (0 if row.kind == "course" or row.note else 1)
        + _outline_content_count(row.children)
        for row in rows
    )


def _withholds_a_preview(rows: Sequence[OutlineRow]) -> bool:
    """At any depth, so a quiz inside a closed part counts."""
    return any(
        row.preview_withheld or _withholds_a_preview(row.children) for row in rows
    )


class CourseOutlineTable(DataTable):
    has_child_rows = True
    child_rows_collapsed = True
    child_rows_on_open = True
    compact = True
    noun = "course outline items"
    noun_singular = "course outline item"
    empty_message = "This course has no content yet."
    card_template_name = "educator_interface/partials/course_outline_card.html"
    cards_when_narrow = True

    @staticmethod
    def get_columns() -> list[Column]:
        return [
            Column(
                header="#",
                template_name="educator_interface/partials/course_outline_number.html",
                header_class="w-24 min-w-24 max-w-24 whitespace-nowrap",
                cell_class="w-24 min-w-24 max-w-24 whitespace-nowrap text-muted tabular-nums",
            ),
            Column(
                header="Title",
                template_name="educator_interface/partials/course_outline_title.html",
                card="primary",
                header_class="w-full",
                cell_class="w-full",
            ),
            Column(
                header="Type",
                template_name="educator_interface/partials/course_outline_type.html",
                header_class="w-36 min-w-36 max-w-36",
                cell_class="w-36 min-w-36 max-w-36 text-muted",
                card="md_only",
            ),
            Column(
                header="Actions",
                template_name="educator_interface/partials/course_outline_actions.html",
                header_class="w-60 min-w-60 max-w-60",
                header_hidden=True,
                cell_class="w-60 min-w-60 max-w-60",
            ),
        ]

    @classmethod
    def get_rows(
        cls,
        request: HttpRequest,
        queryset: QuerySet | Sequence[object],
        query: TableQuery,
    ) -> Page:
        """Every row on one page. Paging counts top-level rows only, so a
        page of them could hold any number of nested rows."""
        return Paginator(queryset, max(len(queryset), 1)).get_page(1)

    @staticmethod
    def get_child_rows(row: object) -> Sequence[object]:
        return cast(OutlineRow, row).children

    @staticmethod
    def get_group_key(row: object) -> str:
        return "/".join(str(pk) for pk in cast(OutlineRow, row).outline_path)

    @staticmethod
    def get_row_label(row: object) -> str:
        return cast(OutlineRow, row).title

    @staticmethod
    def get_row_template_name(row: object) -> str | None:
        if cast(OutlineRow, row).note:
            return "educator_interface/partials/course_outline_note.html"
        return None


class CourseContentPanel(DataTablePanel):
    model = Course
    title = "Course content"
    template_name = "educator_interface/panels/course_content.html"
    data_table = CourseOutlineTable
    table_key = "outline"
    refresh_events = (CONTENT_COMMENTS_CHANGED,)
    #: One panel of the tab opens the Preview a link to a comment asks for.
    opens_linked_comment = True

    @cached_property
    def outline(self) -> list[OutlineRow]:
        if not self.preview_available:
            return []
        return self.build_rows(cast(Course, self.instance))

    def open_counts(self, course: Course) -> OpenCounts:
        """The open comments per anchor, read once for every panel of the
        request."""
        return self.ctx.once(
            ("open_comment_counts", course.pk), lambda: open_comment_counts(course)
        )

    def build_rows(self, course: Course) -> list[OutlineRow]:
        return outline_rows(
            course,
            may_view_questions=may_view_questions(self.request, course),
            open_counts=self.open_counts(course),
        )

    def preview_actions(self) -> list[PanelAction]:
        return [
            PreviewContentAction(),
            PreviewCourseDetailsAction(),
            AddContentCommentAction(),
            ReplyToContentCommentAction(),
        ]

    def get_row_sequence(self, request: HttpRequest) -> Sequence[object]:
        return self.outline

    def entry_count(self, request: HttpRequest, page_obj: Page) -> str:
        count = _outline_content_count(self.outline)
        if count == 0:
            return ""
        return count_phrase(count, self.noun_singular(request), self.noun(request))

    @cached_property
    def preview_available(self) -> bool:
        return _preview_available(self.request, cast(Course, self.instance))

    def get_context_data(self) -> dict[str, object]:
        return {
            **super().get_context_data(),
            "course": cast(Course, self.instance),
            "preview_available": self.preview_available,
            "linked_preview_url": self.linked_preview_url(),
            "end_note": self.withheld_quiz_note(),
        }

    def withheld_quiz_note(self) -> str:
        """Which role shows the quiz questions this table hides. Empty when it
        hides none, and on a course the organisation cannot use: a role held in
        the organisation opens nothing there."""
        if not _withholds_a_preview(self.outline):
            return ""
        course = cast(Course, self.instance)
        organisation = cast(OrganisationScopedRequest, self.request).organisation
        if not is_course_available_to_organisation(course, organisation):
            return ""
        role = get_role_config(organisation.site.name).get("question_bank_viewer")
        if role is None:
            return ""
        return f"To see quiz questions, you need the {role.display_name} role."

    def linked_preview_url(self) -> str:
        """The Preview to open over the page, at the comment its URL names.
        Only a full page load opens one: a refresh of the panel would put it
        back after it was closed. A comment that is gone, on another course or
        withheld from the viewer opens nothing."""
        named = self.request.GET.get(LINKED_COMMENT_PARAM)
        if (
            named is None
            or not self.opens_linked_comment
            or not self.preview_available
            or self.request.headers.get("HX-Request") == "true"
        ):
            return ""
        organisation = cast(OrganisationScopedRequest, self.request).organisation
        comment = (
            comments_on_site(organisation.site)
            .filter(pk=uuid_or_404(named), course=cast(Course, self.instance))
            .first()
        )
        if comment is None:
            return ""
        attach_anchor_facts([comment])
        if comment.is_quiz_comment and not may_view_questions(
            self.request, cast(Course, self.instance)
        ):
            return ""
        return content_preview_url(organisation, comment)

    def get_actions(self) -> list[PanelAction]:
        # Actions resolve only from this list, so withholding them is what
        # makes a preview URL 404 for a course not available here.
        if not self.preview_available:
            return []
        return self.preview_actions()


class ReferenceOutlineTable(CourseOutlineTable):
    noun = "reference outline items"
    noun_singular = "reference outline item"
    empty_message = "This course has no reference content yet."


class CourseReferencePanel(CourseContentPanel):
    title = "Reference"
    template_name = "educator_interface/panels/course_reference.html"
    data_table = ReferenceOutlineTable
    table_key = "reference"
    opens_linked_comment = False

    def build_rows(self, course: Course) -> list[OutlineRow]:
        return reference_rows(
            course,
            may_view_questions=may_view_questions(self.request, course),
            open_counts=self.open_counts(course),
        )

    def preview_actions(self) -> list[PanelAction]:
        return [
            PreviewContentAction(course_list="reference"),
            AddContentCommentAction(course_list="reference"),
            ReplyToContentCommentAction(course_list="reference"),
        ]


def _condition_question_text(page: FormPage) -> str:
    """The question a page's condition is on, as the learner reads it but
    without its markup, so it can sit inside a sentence."""
    if page.condition_option is None:
        return ""
    rendered = page.condition_option.question.rendered_question()
    return html.unescape(strip_tags(rendered)).strip()


def _form_preview_context(form: Form, page_pk: UUID | None) -> dict[str, object]:
    """One page of the form, on or off any condition, laid out the way the
    form page partial expects, with no sitting behind it. Without a page, a
    one-page form shows its page and a longer form its start page."""
    # A conditional page's heading names the question its condition is on.
    prefetch_related_objects([form], "pages__condition_option__question")
    path = full_path(form)
    preview_page: FormPage | None = None
    if page_pk is not None:
        preview_page = next((page for page in path.pages if page.pk == page_pk), None)
        if preview_page is None:
            raise Http404
    pages = (
        [preview_page]
        if preview_page
        else path.pages[: 1 if path.page_count == 1 else 0]
    )
    position = path.pages.index(preview_page) + 1 if preview_page else None
    return {
        "form": form,
        "preview_page": preview_page,
        "preview_title": (preview_page.title or f"Page {position}")
        if preview_page
        else "",
        "preview_pages": [
            {
                "page": page,
                "page_children": path.children_of(page),
                "condition_question": _condition_question_text(page),
                "drawing": drawing_page_counts(page),
            }
            for page in pages
        ],
        "page_position": position,
        "total_pages": path.page_count,
        "question_count": count_sitting_questions(form),
        "question_positions": path.question_positions(),
        "existing_answers": {},
        "rejected_answers": {},
        "read_only": True,
        "show_answer_key": True,
        "show_retired": True,
    }


def _quiz_facts(
    form: Form, total_pages: int, question_count: int
) -> list[tuple[str, str, str]]:
    """What an educator checks about a quiz before learners sit it: each
    fact's name, its label and its value."""

    def yes_no(value: bool | None) -> str:
        return "Yes" if value else "No"

    pass_mark = (
        "None set"
        if form.quiz_pass_percentage is None
        else f"{form.quiz_pass_percentage}%"
    )
    time_limit = (
        "None set"
        if form.time_limit_minutes is None
        else format_quiz_time_limit(form.time_limit_minutes)
    )
    attempts_allowed = str(form.max_attempts) if form.max_attempts else "No limit"
    waits = form.retry_wait_minutes
    waits_text = (
        f"{', '.join(str(wait) for wait in waits)} minute{'' if waits == [1] else 's'}"
        if waits
        else "None"
    )
    return [
        ("pages", "Pages", str(total_pages)),
        ("questions", "Questions", str(question_count)),
        ("pass-mark", "Pass mark", pass_mark),
        ("time-limit", "Time limit", time_limit),
        ("attempts-allowed", "Attempts allowed", attempts_allowed),
        ("waits", "Waits after a failed attempt", waits_text),
        (
            "shows-incorrect",
            "Shows incorrect answers",
            yes_no(form.quiz_show_incorrect),
        ),
        ("submits-on-exit", "Submits on exit", yes_no(form.submit_on_exit)),
        ("disturbance", "Disturbance", form.get_disturbance_display()),
        ("shuffle-pages", "Shuffle pages", yes_no(form.shuffle_pages)),
        ("shuffle-questions", "Shuffle questions", yes_no(form.shuffle_questions)),
        ("shuffle-options", "Shuffle options", yes_no(form.shuffle_options)),
    ]


class _QuestionDetailWithheld(PermissionDenied):
    """The viewer asked for a quiz preview without the permission to see
    question detail."""


class PreviewContentAction(PanelAction):
    """Shows one child of the course read-only in the app modal. The
    target is found among the authorised course's own collection items,
    so an id from any other course is as missing as a made-up one. A quiz
    shows question detail, so it needs the permission to see it and each
    preview of a quiz page is recorded in the audit log."""

    action_name = PREVIEW_CONTENT
    label = "Preview"
    capability = None
    renders_in_footer = False
    template_name = "educator_interface/modal/content_preview.html"

    def __init__(self, course_list: CourseList = "learning_path") -> None:
        self.course_list = course_list

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        try:
            return super().render_fragment(ctx)
        except _QuestionDetailWithheld:
            return denied_response(ctx, self)

    def get_context_data(self, ctx: PanelContext) -> dict[str, object]:
        course = cast(Course, ctx.instance)
        pk = uuid_or_404(ctx.request.GET.get("item"))
        collection_item = find_placement(course, self.course_list, pk)
        if isinstance(collection_item.child, CoursePart):
            raise Http404
        quiz = is_quiz(collection_item.child)
        may_view = may_view_questions(ctx.request, course)
        if quiz and not may_view:
            # Refused from the target itself, so a hand-built URL fares no
            # better than the row, which offers no preview.
            raise _QuestionDetailWithheld
        page_param = ctx.request.GET.get("page")
        page_pk = uuid_or_404(page_param) if page_param is not None else None
        context: dict[str, object] = {
            "collection_item": collection_item,
            "child": collection_item.child,
            "quiz": quiz,
        }
        if isinstance(collection_item.child, Topic | Form):
            context.update(comments_column_context(ctx, self.course_list))
        sequence = preview_sequence(
            outline_rows(course, may_view_questions=may_view)
            if self.course_list == "learning_path"
            else reference_rows(course, may_view_questions=may_view)
        )
        index = next(
            (
                position
                for position, row in enumerate(sequence)
                if (row.item_pk, row.page_pk) == (collection_item.pk, page_pk)
            ),
            None,
        )
        if index is not None:
            context.update(_stepping_urls(ctx, sequence, index, self.course_list))
        if isinstance(collection_item.child, Form):
            form = collection_item.child
            form_context = _form_preview_context(form, page_pk)
            context.update(form_context)
            if quiz and form_context["preview_pages"]:
                self._record_view(ctx, course, form, form_context)
            if form.strategy == FormStrategy.QUIZ and page_pk is None:
                context["quiz_facts"] = _quiz_facts(
                    form,
                    cast(int, form_context["total_pages"]),
                    cast(int, form_context["question_count"]),
                )
        elif page_pk is not None:
            # Only a form has pages.
            raise Http404
        return context

    @staticmethod
    def _record_view(
        ctx: PanelContext, course: Course, form: Form, form_context: dict[str, object]
    ) -> None:
        """Log one view of a quiz page. The intro of a multi-page quiz shows
        no page and writes nothing; a one-page quiz's form row shows its only
        page, as page 1."""
        (shown,) = cast(list[dict[str, FormPage]], form_context["preview_pages"])
        record_question_view(
            actor=cast(User, ctx.request.user),
            target=course,
            target_label=course.title,
            organisation=audit_organisation(ctx.request, course),
            details={
                "surface": "preview",
                "forms": [{"id": str(form.pk), "title": form.title}],
                "page": {
                    "id": str(shown["page"].pk),
                    "number": cast(int | None, form_context["page_position"]) or 1,
                },
            },
        )

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        # Opening is a read; there is nothing to submit.
        raise Http404


class PreviewCourseDetailsAction(PanelAction):
    """Shows the course's learner-facing details page, without its sign-up
    elements or content outline, in the app modal."""

    action_name = PREVIEW_COURSE_DETAILS
    capability = None
    renders_in_footer = False
    template_name = "educator_interface/modal/course_details_preview.html"

    def get_context_data(self, ctx: PanelContext) -> dict[str, object]:
        course = cast(Course, ctx.instance)
        return {
            **course_details_context(course),
            **_stepping_urls(
                ctx,
                preview_sequence(
                    outline_rows(
                        course,
                        may_view_questions=may_view_questions(ctx.request, course),
                    )
                ),
                0,
                "learning_path",
            ),
            **comments_column_context(ctx, "learning_path"),
            "course": course,
            "in_modal": True,
            "extra_stats": [],
        }

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        # Opening is a read; there is nothing to submit.
        raise Http404

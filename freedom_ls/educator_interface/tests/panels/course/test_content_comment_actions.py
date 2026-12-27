"""Tests for commenting and replying in the comments column of a preview."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import TYPE_CHECKING, cast

import lxml.html
import pytest

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.factories import (
    ContentCommentFactory,
    ContentCommentReplyFactory,
    ContentCommentStatusChangeFactory,
)
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_comments.queries import anchor_key, open_comment_counts
from freedom_ls.content_comments.services import reopen_comment, resolve_comment
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    CourseReferencePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, CourseAudience, Topic
from freedom_ls.educator_interface.tests.helpers import (
    PREVIEW_AVAILABLE,
    _content_action_url,
    _interface_url,
    course_per_reach_row,
    organisation_admin_viewer,
)
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
)
from freedom_ls.form_engine.models import Form, FormPage, FormStrategy
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_site_role

if TYPE_CHECKING:
    from django.test.client import _MonkeyPatchedWSGIResponse

pytestmark = pytest.mark.django_db

HTMX = {"HTTP_HX_REQUEST": "true"}


def _topic_course(title: str = "Intro") -> tuple[Course, uuid.UUID]:
    course = cast(Course, CourseFactory())
    item = ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(title=title), order=0
    )
    return course, cast(uuid.UUID, item.pk)


def _url(course: Course, panel: str = "content") -> str:
    return _content_action_url(
        OrganisationFactory(), course, "add_content_comment", panel=panel
    )


def _valid(item: uuid.UUID | str, **overrides: object) -> dict[str, object]:
    return {
        "item": str(item),
        "text": "A typo in the intro.",
        **overrides,
    }


def _document(response: _MonkeyPatchedWSGIResponse) -> lxml.html.HtmlElement:
    return lxml.html.fromstring(response.content.decode())


def _entries(response: _MonkeyPatchedWSGIResponse) -> list[lxml.html.HtmlElement]:
    return list(_document(response).cssselect("[data-testid=content-comment]"))


def _preview(
    client: Client, course: Course, item: uuid.UUID, panel: str = "content"
) -> _MonkeyPatchedWSGIResponse:
    url = _content_action_url(
        OrganisationFactory(), course, "preview_content", panel=panel
    )
    response = client.get(f"{url}?item={item}", **HTMX)
    assert response.status_code == 200
    return response


# ── Adding a comment ─────────────────────────────────────────────────────


def test_a_comment_answers_with_the_column_and_fires_the_event(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, item = _topic_course()

    response = staff_client.post(_url(course), _valid(item), **HTMX)

    assert response.status_code == 200
    assert "contentCommentsChanged" in response["HX-Trigger"]
    assert "closeModal" not in response["HX-Trigger"]
    (entry,) = _entries(response)
    assert "A typo in the intro." in entry.text_content()
    assert "data-comment-added" in entry.attrib
    (box,) = _document(response).cssselect("[data-comment-box]")
    assert "hidden" in box.attrib
    assert box.cssselect("textarea")[0].text_content().strip() == ""


def test_a_comment_stores_the_selection_the_text_around_it_and_the_tags(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, item = _topic_course()

    staff_client.post(
        _url(course),
        _valid(
            item,
            quote="the intro",
            quote_prefix="Read ",
            quote_suffix=" first.",
            tags=["unclear", "urgent"],
        ),
        **HTMX,
    )

    comment = ContentComment.objects.get()
    assert (comment.course, comment.anchor.title) == (course, "Intro")
    assert (comment.quote_prefix, comment.quote, comment.quote_suffix) == (
        "Read ",
        "the intro",
        " first.",
    )
    assert comment.tags == ["unclear", "urgent"]
    assert AuditLogEntry.objects.filter(action="content_comment.created").count() == 1


def test_a_refused_comment_answers_422_and_keeps_the_text_the_quote_and_the_tags(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, item = _topic_course()

    response = staff_client.post(
        _url(course),
        _valid(item, text="x" * 4001, quote="the intro", tags=["error"]),
        **HTMX,
    )

    assert response.status_code == 422
    assert ContentComment.objects.count() == 0
    (box,) = _document(response).cssselect("[data-comment-box]")
    assert "hidden" not in box.attrib
    assert "x" * 4001 in box.cssselect("textarea")[0].text_content()
    assert box.cssselect("input[name=quote]")[0].get("value") == "the intro"
    assert [i.get("value") for i in box.cssselect("input[checked]")] == ["error"]


def test_without_javascript_a_saved_comment_leads_back_to_the_preview(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, item = _topic_course()

    response = staff_client.post(_url(course), _valid(item))

    assert response.status_code == 303
    assert "/__actions/preview_content?" in response["Location"]
    shown = staff_client.get(response["Location"])
    assert shown.status_code == 200
    assert "A typo in the intro." in shown.content.decode()
    # Nothing can open a box without a script, so they are open already.
    (box,) = _document(shown).cssselect("[data-comment-box]")
    assert "hidden" not in box.attrib


def test_without_javascript_a_course_comment_leads_back_to_the_course_details(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, _item = _topic_course()

    response = staff_client.post(_url(course), {"text": "Wrong dates."})

    assert response["Location"].endswith("/__actions/preview_course_details")


def test_without_javascript_a_refused_comment_shows_the_typed_text_again(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, item = _topic_course()

    response = staff_client.post(_url(course), _valid(item, text="y" * 4001))

    assert response.status_code == 422
    assert "y" * 4001 in response.content.decode()


def test_the_reference_panel_comments_on_a_topic_in_a_reference_part(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course = cast(Course, CourseFactory())
    part = CoursePartFactory()
    CourseReferencePartFactory(course=course, course_part=part, order=0)
    item = ContentCollectionItemFactory(
        collection_object=part, child_object=TopicFactory(), order=0
    )

    response = staff_client.post(
        _url(course, panel="reference"), _valid(item.pk), **HTMX
    )

    assert response.status_code == 200
    assert ContentComment.objects.get().course == course


# ── What a comment may be on ─────────────────────────────────────────────


@pytest.mark.parametrize("item", ["not-a-uuid", "6f1f2c1e-8d0a-4c53-9a53-0d6f0d1c2b3a"])
def test_a_malformed_or_unknown_item_is_a_404(
    mock_site_context: Site, staff_client: Client, item: str
) -> None:
    course, _item = _topic_course()

    response = staff_client.post(_url(course), _valid(item), **HTMX)

    assert response.status_code == 404
    assert ContentComment.objects.count() == 0


def test_a_placement_in_another_course_is_a_404(
    mock_site_context: Site, staff_client: Client
) -> None:
    course, _item = _topic_course()
    _other, foreign_item = _topic_course("Elsewhere")

    response = staff_client.post(_url(course), _valid(foreign_item), **HTMX)

    assert response.status_code == 404
    assert ContentComment.objects.count() == 0


def test_a_course_part_takes_no_comments(
    mock_site_context: Site, staff_client: Client
) -> None:
    course = cast(Course, CourseFactory())
    part_item = ContentCollectionItemFactory(
        collection_object=course, child_object=CoursePartFactory(), order=0
    )

    response = staff_client.post(_url(course), _valid(part_item.pk), **HTMX)

    assert response.status_code == 404


def _form_course(
    *, pages: int = 2, strategy: str = FormStrategy.CATEGORY_VALUE_SUM
) -> tuple[Course, Form, uuid.UUID, list[FormPage]]:
    course = cast(Course, CourseFactory())
    form = cast(
        Form, FormFactory(title="Survey", strategy=strategy, slug=uuid.uuid4().hex)
    )
    form_pages = [
        cast(FormPage, FormPageFactory(form=form, title=f"Page {n}", order=n))
        for n in range(pages)
    ]
    for page in form_pages:
        FormQuestionFactory(form_page=page)
    item = ContentCollectionItemFactory(
        collection_object=course, child_object=form, order=0
    )
    return course, form, cast(uuid.UUID, item.pk), form_pages


def _stored_anchor(comment: ContentComment) -> tuple[int | None, uuid.UUID | None]:
    return comment.content_type_id, comment.object_id


def test_a_comment_with_no_item_is_on_the_course_itself(
    mock_site_context: Site, staff_client: Client
) -> None:
    course, _item = _topic_course()

    response = staff_client.post(_url(course), {"text": "Wrong dates."}, **HTMX)

    assert response.status_code == 200
    comment = ContentComment.objects.get()
    assert (comment.course, _stored_anchor(comment)) == (course, (None, None))


def test_a_comment_on_a_form_is_stored_on_the_form_and_on_a_page_on_the_page(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, form, item, pages = _form_course()

    staff_client.post(_url(course), _valid(item, text="Form"), **HTMX)
    staff_client.post(
        _url(course), _valid(item, text="Page", page=str(pages[1].pk)), **HTMX
    )

    on_form = ContentComment.objects.get(text="Form")
    on_page = ContentComment.objects.get(text="Page")
    types = ContentType.objects
    assert _stored_anchor(on_form) == (types.get_for_model(Form).pk, form.pk)
    assert _stored_anchor(on_page) == (types.get_for_model(FormPage).pk, pages[1].pk)


def test_a_page_the_item_does_not_hold_is_a_404(
    mock_site_context: Site, staff_client: Client
) -> None:
    course, _form, item, pages = _form_course()
    _other_course, _other_form, _other_item, other_pages = _form_course()
    topic_course, topic_item = _topic_course()

    foreign = _valid(item, page=str(other_pages[0].pk))
    no_item = {"page": str(pages[0].pk), "text": "Hi"}
    on_topic = _valid(topic_item, page=str(uuid.uuid4()))

    assert staff_client.post(_url(course), foreign, **HTMX).status_code == 404
    assert staff_client.post(_url(course), no_item, **HTMX).status_code == 404
    assert staff_client.post(_url(topic_course), on_topic, **HTMX).status_code == 404
    assert ContentComment.objects.count() == 0


@pytest.mark.parametrize(("row", "available"), PREVIEW_AVAILABLE)
def test_commenting_and_replying_answer_only_for_an_available_course(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    row: str,
    available: bool,
) -> None:
    organisation = OrganisationFactory()
    course = course_per_reach_row(organisation)[row]
    comment = ContentCommentFactory(course=course)
    educator = organisation_admin_viewer(organisation)
    client = logged_in_client(educator)
    add_url = _content_action_url(organisation, course, "add_content_comment")
    reply_url = _content_action_url(organisation, course, "reply_to_content_comment")

    added = client.post(add_url, {"text": "Added."}, **HTMX)
    replied = client.post(
        reply_url, {"comment": str(comment.pk), "text": "Replied."}, **HTMX
    )

    expected = 200 if available else 404
    assert (added.status_code, replied.status_code) == (expected, expected)
    written = [
        (row.author, row.organisation)
        for row in (
            *ContentComment.objects.filter(text="Added."),
            *comment.replies.all(),
        )
    ]
    assert written == ([(educator, organisation)] * 2 if available else [])


def _quiz_client(
    organisation: Organisation,
    logged_in_client: Callable[[User], Client],
    *,
    holds_role: bool,
) -> Client:
    user = cast(User, UserFactory(staff=True))
    grantor = cast(User, UserFactory(superuser=True))
    assign_role(grantor, user, "organisation_admin", organisation)
    if holds_role:
        assign_role(grantor, user, "question_bank_viewer", organisation)
    return logged_in_client(user)


def _quiz_in_available_course(
    organisation: Organisation,
) -> tuple[Course, uuid.UUID, list[FormPage]]:
    course = cast(Course, CourseFactory(audience=CourseAudience.PUBLIC))
    course.organisations.add(organisation)
    form = FormFactory(title="Safety quiz", strategy=FormStrategy.QUIZ)
    pages = [
        cast(FormPage, FormPageFactory(form=form, title=f"Page {n}", order=n))
        for n in range(2)
    ]
    item = ContentCollectionItemFactory(
        collection_object=course, child_object=form, order=0
    )
    return course, cast(uuid.UUID, item.pk), pages


def test_a_quiz_takes_comments_and_replies_only_from_a_question_bank_viewer(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, item, pages = _quiz_in_available_course(organisation)
    comment = ContentCommentFactory(course=course, anchor=pages[0])
    without = _quiz_client(organisation, logged_in_client, holds_role=False)
    holder = _quiz_client(organisation, logged_in_client, holds_role=True)
    add_url = _content_action_url(organisation, course, "add_content_comment")
    reply_url = _content_action_url(organisation, course, "reply_to_content_comment")
    on_page = _valid(item, page=str(pages[0].pk))
    requests = [
        (add_url, _valid(item)),
        (add_url, on_page),
        (reply_url, {**on_page, "comment": str(comment.pk)}),
    ]

    refused = [without.post(url, data, **HTMX).status_code for url, data in requests]
    allowed = [holder.post(url, data, **HTMX).status_code for url, data in requests]

    assert refused == [404, 404, 404]
    assert allowed == [200, 200, 200]
    # The column alone comes back, so the questions are not shown again.
    assert not AuditLogEntry.unscoped.filter(action="question.viewed").exists()


def test_a_quiz_comment_cannot_be_reached_through_another_item(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, _item, pages = _quiz_in_available_course(organisation)
    on_quiz = ContentCommentFactory(course=course, anchor=pages[0].form)
    client = _quiz_client(organisation, logged_in_client, holds_role=False)
    url = _content_action_url(organisation, course, "reply_to_content_comment")

    response = client.post(url, {"comment": str(on_quiz.pk), "text": "Hi"}, **HTMX)

    assert response.status_code == 404


# ── Replying ─────────────────────────────────────────────────────────────


def _reply_url(course: Course, panel: str = "content") -> str:
    return _content_action_url(
        OrganisationFactory(), course, "reply_to_content_comment", panel=panel
    )


def test_a_reply_answers_with_the_column_and_leaves_the_open_count_alone(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, item = _topic_course()
    topic = Topic.objects.get()
    comment = ContentCommentFactory(course=course, anchor=topic)

    response = staff_client.post(
        _reply_url(course),
        {"item": str(item), "comment": str(comment.pk), "text": "Done."},
        **HTMX,
    )

    assert response.status_code == 200
    assert "contentCommentsChanged" in response["HX-Trigger"]
    (reply,) = _document(response).cssselect("[data-testid=content-comment-reply]")
    assert "Done." in reply.text_content()
    assert sum(open_comment_counts(course).values()) == 1


def test_a_refused_reply_answers_422_with_its_box_open_and_the_text_kept(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course = cast(Course, CourseFactory())
    comment = ContentCommentFactory(course=course)
    ContentCommentFactory(course=course)

    response = staff_client.post(
        _reply_url(course), {"comment": str(comment.pk), "text": "z" * 4001}, **HTMX
    )

    assert response.status_code == 422
    assert comment.replies.count() == 0
    (box,) = _document(response).cssselect("[data-reply-box]:not([hidden])")
    assert box.cssselect("input[name=comment]")[0].get("value") == str(comment.pk)
    (textarea,) = box.cssselect("textarea")
    assert "z" * 4001 in textarea.text_content()
    assert textarea.get("aria-invalid") == "true"
    assert textarea.get("maxlength") == "4000"


@pytest.mark.parametrize(
    "comment", ["", "not-a-uuid", "6f1f2c1e-8d0a-4c53-9a53-0d6f0d1c2b3a"]
)
def test_a_missing_malformed_or_unknown_comment_is_a_404(
    mock_site_context: Site, staff_client: Client, comment: str
) -> None:
    course = cast(Course, CourseFactory())

    response = staff_client.post(
        _reply_url(course), {"comment": comment, "text": "Hi"}, **HTMX
    )

    assert response.status_code == 404


def test_a_comment_of_another_course_is_a_404(
    mock_site_context: Site, staff_client: Client
) -> None:
    course = cast(Course, CourseFactory())
    foreign = ContentCommentFactory(course=CourseFactory())

    response = staff_client.post(
        _reply_url(course), {"comment": str(foreign.pk), "text": "Hi"}, **HTMX
    )

    assert response.status_code == 404
    assert foreign.replies.count() == 0


# ── The comments a preview shows ─────────────────────────────────────────


def _course_with_topic() -> tuple[Course, Topic, uuid.UUID]:
    course, item = _topic_course()
    return course, Topic.objects.get(), item


def test_a_card_shows_a_named_author_by_name_without_email_or_organisation(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    author = UserFactory(
        first_name="Ada", last_name="Lovelace", email="ada@example.com"
    )
    organisation = OrganisationFactory(name="Org A")
    comment = ContentCommentFactory(
        course=course,
        anchor=topic,
        author=author,
        organisation=organisation,
        text="Please add an example.",
        tags=["unclear", "urgent"],
    )
    ContentCommentReplyFactory(
        comment=comment, author=author, organisation=organisation, text="On it."
    )

    (entry,) = _entries(_preview(staff_client, course, item))

    text = " ".join(entry.text_content().split())
    for expected in (
        "Ada Lovelace",
        "Please add an example.",
        ContentComment.Tag.UNCLEAR.label,
        ContentComment.Tag.URGENT.label,
    ):
        assert expected in text
    assert len(entry.cssselect("time")) == 2
    html = lxml.html.tostring(entry).decode()
    assert "ada@example.com" not in html
    assert "Org A" not in html


def test_an_open_untagged_comment_shows_no_tags_and_no_resolved_tick_box(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    ContentCommentFactory(course=course, anchor=topic, text="Nice work")

    response = _preview(staff_client, course, item)

    (entry,) = _entries(response)
    assert entry.cssselect("[aria-label=Tags]") == []
    assert _document(response).cssselect("[data-show-resolved-box]") == []


def test_an_author_with_no_name_or_picture_shows_as_email_and_initials(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    author = UserFactory(first_name="", last_name="", email="quiet@example.com")
    ContentCommentFactory(course=course, anchor=topic, author=author)

    (entry,) = _entries(_preview(staff_client, course, item))

    assert "quiet@example.com" in entry.text_content()
    (header,) = entry.cssselect("header")
    assert author.initials in header.text_content().split()
    assert entry.cssselect("svg[data-icon='user']") == []


def test_a_deleted_author_shows_as_deleted_user(
    mock_site_context: Site, staff_client: Client
) -> None:
    course, topic, item = _course_with_topic()
    ContentCommentFactory(course=course, anchor=topic, author=None)

    (entry,) = _entries(_preview(staff_client, course, item))

    assert len(entry.cssselect("[data-testid=content-comment-deleted-author]")) == 1


def test_a_comment_carries_its_quote_and_the_text_around_it_for_the_highlight(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    ContentCommentFactory(
        course=course,
        anchor=topic,
        quote="the intro",
        quote_prefix="Read ",
        quote_suffix=" first.",
    )

    (entry,) = _entries(_preview(staff_client, course, item))

    assert entry.get("data-quote") == "the intro"
    assert entry.get("data-quote-prefix") == "Read "
    assert entry.get("data-quote-suffix") == " first."
    assert "the intro" in entry.cssselect("blockquote")[0].text_content()


@pytest.mark.parametrize(
    ("change", "marker"),
    [
        ({"content": "Rewritten body"}, "content-changed"),
        ({"retired_at": timezone.now()}, "content-retired"),
    ],
)
def test_a_comment_says_when_its_content_changed_or_was_retired(
    mock_site_context: Site,
    staff_client: Client,
    change: dict[str, object],
    marker: str,
) -> None:
    course, topic, item = _course_with_topic()
    ContentCommentFactory(course=course, anchor=topic, content_hash=content_hash(topic))
    for name, value in change.items():
        setattr(topic, name, value)
    topic.save()

    (entry,) = _entries(_preview(staff_client, course, item))

    shown = {
        node.get("data-testid")
        for node in entry.cssselect("[data-testid]")
        if node.get("data-testid") in {"content-changed", "content-retired"}
    }
    assert shown == {marker}


def test_markup_in_a_text_or_quote_is_escaped_and_line_breaks_kept(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    ContentCommentFactory(
        course=course,
        anchor=topic,
        text="<script>alert(1)</script>\nsecond **line**",
        quote="<b>bold</b>",
    )

    body = _preview(staff_client, course, item).content.decode()

    assert "<script>alert(1)</script>" not in body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;<br>second **line**" in body
    assert "&lt;b&gt;bold&lt;/b&gt;" in body
    assert "<b>bold</b>" not in body


def test_an_empty_column_says_no_one_has_commented(
    mock_site_context: Site, staff_client: Client
) -> None:
    course, item = _topic_course()

    document = _document(_preview(staff_client, course, item))

    assert len(document.cssselect("[data-comments-empty]")) == 1


def test_a_preview_shows_only_the_comments_on_its_own_content_in_its_own_course(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    ContentCommentFactory(course=course, anchor=topic, text="Mine")
    ContentCommentFactory(course=course, text="On the course")
    ContentCommentFactory(course=CourseFactory(), anchor=topic, text="Other course")

    (entry,) = _entries(_preview(staff_client, course, item))

    assert "Mine" in entry.text_content()


def test_a_preview_costs_the_same_queries_however_many_comments_and_replies(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()

    def count_queries(more: int) -> int:
        for _ in range(more):
            comment = ContentCommentFactory(course=course, anchor=topic)
            ContentCommentReplyFactory.create_batch(2, comment=comment)
        with CaptureQueriesContext(connection) as captured:
            _preview(staff_client, course, item)
        return len(captured)

    count_queries(1)
    assert count_queries(1) == count_queries(8)


@pytest.mark.parametrize(("row", "available"), PREVIEW_AVAILABLE)
def test_a_comment_and_a_reply_name_the_organisation_only_for_an_available_course(
    content_maintainer: Client, row: str, available: bool
) -> None:
    organisation = OrganisationFactory()
    course = course_per_reach_row(organisation)[row]
    comment = ContentCommentFactory(course=course)
    add_url = _content_action_url(organisation, course, "add_content_comment")
    reply_url = _content_action_url(organisation, course, "reply_to_content_comment")

    content_maintainer.post(add_url, {"text": "Added."}, **HTMX)
    content_maintainer.post(
        reply_url, {"comment": str(comment.pk), "text": "Replied."}, **HTMX
    )

    entries = AuditLogEntry.unscoped.filter(
        action__in=["content_comment.created", "content_comment.replied"]
    )
    assert [e.organisation for e in entries] == [
        organisation if available else None
    ] * 2


def _resolved_comment(
    course: Course, topic: Topic, note: str = "Fixed in the new draft."
) -> ContentComment:
    comment = cast(
        ContentComment,
        ContentCommentFactory(
            course=course, anchor=topic, status=ContentComment.Status.RESOLVED
        ),
    )
    ContentCommentStatusChangeFactory(comment=comment, note=note)
    return comment


def test_an_educator_of_another_organisation_sees_a_resolved_comment_and_its_note(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = OrganisationFactory()
    course = course_per_reach_row(organisation)["owned"]
    topic = TopicFactory()
    item = ContentCollectionItemFactory(
        collection_object=course, child_object=topic, order=0
    )
    _resolved_comment(course, topic)
    viewer = logged_in_client(organisation_admin_viewer(organisation))

    url = _content_action_url(organisation, course, "preview_content")
    response = viewer.get(f"{url}?item={item.pk}", **HTMX)

    assert response.status_code == 200
    (entry,) = _entries(response)
    assert entry.get("data-comment-resolved") is not None
    assert len(entry.cssselect("[data-testid=content-comment-resolved]")) == 1
    assert "Fixed in the new draft." in entry.text_content()


def test_the_column_counts_its_resolved_comments(
    mock_site_context: Site, staff_client: Client
) -> None:
    course, topic, item = _course_with_topic()
    _resolved_comment(course, topic)
    _resolved_comment(course, topic)
    ContentCommentFactory(course=course, anchor=topic)

    document = _document(_preview(staff_client, course, item))

    (box,) = document.cssselect("[data-show-resolved-box]")
    assert box.get("data-resolved-count") == "2"
    assert box.get("hidden") is not None
    assert document.cssselect("[data-no-open-comments]") == []


def test_a_column_of_only_resolved_comments_says_no_open_ones_and_takes_no_reply(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    _resolved_comment(course, topic)

    response = _preview(staff_client, course, item)

    document = _document(response)
    assert len(document.cssselect("[data-no-open-comments]")) == 1
    assert document.cssselect("[data-comments-empty]") == []
    (entry,) = _entries(response)
    assert entry.cssselect("[data-reply-box]") == []


def test_a_reopened_comment_shows_its_earlier_resolve_note_and_keeps_its_reply_form(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    comment = _resolved_comment(course, topic, note="Fixed it.")
    ContentCommentStatusChangeFactory(
        comment=comment, status=ContentComment.Status.OPEN, note=""
    )
    comment.status = ContentComment.Status.OPEN
    comment.save()

    (entry,) = _entries(_preview(staff_client, course, item))

    assert entry.get("data-comment-resolved") is None
    assert "Fixed it." in entry.text_content()
    assert len(entry.cssselect("[data-testid=content-comment-status-change]")) == 2
    assert len(entry.cssselect("[data-reply-box]")) == 1


def test_the_thread_lists_replies_and_status_changes_in_date_order(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    comment = ContentCommentFactory(course=course, anchor=topic)
    ContentCommentReplyFactory(comment=comment, text="First reply.")
    ContentCommentStatusChangeFactory(comment=comment, note="Middle note.")
    ContentCommentReplyFactory(comment=comment, text="Last reply.")

    (entry,) = _entries(_preview(staff_client, course, item))

    text = entry.text_content()
    assert (
        text.index("First reply.")
        < text.index("Middle note.")
        < text.index("Last reply.")
    )


def test_resolving_lowers_the_open_count_for_its_content_and_reopening_raises_it(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, _item = _course_with_topic()
    comment = ContentCommentFactory(course=course, anchor=topic)
    ContentCommentFactory(course=course, anchor=topic)
    key = anchor_key(topic)

    resolve_comment(comment=comment, note="Done.", changed_by=None)
    assert open_comment_counts(course)[key] == 1

    reopen_comment(comment=comment, changed_by=None)
    assert open_comment_counts(course)[key] == 2


def test_a_reply_to_a_comment_resolved_since_the_preview_opened_answers_422_with_the_text(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    comment = _resolved_comment(course, topic)

    response = staff_client.post(
        _reply_url(course),
        {"item": str(item), "comment": str(comment.pk), "text": "Late thought."},
        **HTMX,
    )

    assert response.status_code == 422
    assert comment.replies.count() == 0
    (box,) = _document(response).cssselect("[data-reply-box]")
    assert "Late thought." in box.cssselect("textarea")[0].text_content()
    assert response.context["reply_form"].has_error("text", code="comment_resolved")


@pytest.mark.parametrize("posted", ["1", ""])
def test_the_column_echoes_show_resolved_back_after_a_save(
    mock_site_context: Site, staff_client: Client, posted: str
) -> None:
    course, topic, item = _course_with_topic()
    _resolved_comment(course, topic)

    response = staff_client.post(
        _url(course), _valid(item, show_resolved=posted), **HTMX
    )

    document = _document(response)
    (toggle,) = document.cssselect("[data-show-resolved-toggle]")
    assert (toggle.get("checked") is not None) == bool(posted)
    values = {i.get("value") for i in document.cssselect("[data-show-resolved-input]")}
    assert values == {posted}


# ── A link to one comment ────────────────────────────────────────────────


def _content_tab_opener(
    client: Client, comment: ContentComment, **headers: str
) -> list[str]:
    """The previews the Content tab opens over itself for a link to `comment`."""
    url = _interface_url(
        OrganisationFactory().slug, f"courses/{comment.course_id}/__tabs/content"
    )
    response = client.get(url, {"linked_comment": str(comment.pk)}, **headers)
    assert response.status_code == 200
    return [
        opener.get("hx-get", "")
        for opener in _document(response).cssselect("[data-linked-preview]")
    ]


def test_a_link_to_a_comment_on_a_topic_opens_its_preview_over_the_tab(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course, item = _topic_course()
    comment = ContentCommentFactory(course=course, anchor=Topic.objects.get())

    (opener,) = _content_tab_opener(staff_client, comment)

    assert opener.endswith(
        f"/__panels/content/__actions/preview_content"
        f"?item={item}&linked_comment={comment.pk}"
    )


def test_a_link_to_a_comment_on_a_reference_topic_opens_the_reference_preview(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course = CourseFactory()
    part = CoursePartFactory()
    CourseReferencePartFactory(course=course, course_part=part, order=0)
    topic = TopicFactory()
    item = ContentCollectionItemFactory(
        collection_object=part, child_object=topic, order=0
    )
    comment = ContentCommentFactory(course=course, anchor=topic)

    (opener,) = _content_tab_opener(staff_client, comment)

    assert f"__panels/reference/__actions/preview_content?item={item.pk}" in opener


def test_a_link_to_a_comment_on_a_form_page_opens_that_page(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course = CourseFactory()
    page = FormPageFactory(form=FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM))
    item = ContentCollectionItemFactory(
        collection_object=course, child_object=page.form, order=0
    )
    comment = ContentCommentFactory(course=course, anchor=page)

    (opener,) = _content_tab_opener(staff_client, comment)

    assert f"preview_content?item={item.pk}&page={page.pk}&" in opener


def test_a_link_to_a_comment_on_the_course_opens_the_course_details(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    comment = ContentCommentFactory(course=CourseFactory())

    (opener,) = _content_tab_opener(staff_client, comment)

    assert f"preview_course_details?linked_comment={comment.pk}" in opener


def test_a_refresh_of_the_tab_does_not_open_the_preview_again(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    comment = ContentCommentFactory(course=CourseFactory())

    assert _content_tab_opener(staff_client, comment, **HTMX) == []


def test_a_link_to_a_comment_on_another_course_opens_nothing(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    comment = ContentCommentFactory(course=CourseFactory())
    comment.course = CourseFactory()

    assert _content_tab_opener(staff_client, comment) == []


def test_a_link_to_a_quiz_comment_opens_nothing_for_a_viewer_it_is_withheld_from(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    user = UserFactory(staff=True)
    assign_site_role(user, "site_admin")
    course = CourseFactory()
    quiz = FormFactory(strategy=FormStrategy.QUIZ)
    ContentCollectionItemFactory(collection_object=course, child_object=quiz, order=0)
    comment = ContentCommentFactory(course=course, anchor=quiz)

    assert _content_tab_opener(logged_in_client(user), comment) == []


@pytest.mark.parametrize(
    ("status", "ticked"),
    [(ContentComment.Status.OPEN, ""), (ContentComment.Status.RESOLVED, "1")],
)
def test_the_preview_marks_the_linked_comment_and_shows_a_resolved_one(
    mock_site_context: Site, staff_client: Client, status: str, ticked: str
) -> None:
    course, item = _topic_course()
    topic = Topic.objects.get()
    ContentCommentFactory(course=course, anchor=topic)
    linked = ContentCommentFactory(course=course, anchor=topic, status=status)
    url = _content_action_url(OrganisationFactory(), course, "preview_content")

    response = staff_client.get(f"{url}?item={item}&linked_comment={linked.pk}", **HTMX)

    document = _document(response)
    assert [
        entry.get("id") for entry in document.cssselect("[data-comment-linked]")
    ] == [f"content-comment-{linked.pk}"]
    (column,) = document.cssselect("[data-comment-list]")
    assert column.get("data-show-resolved") == ticked

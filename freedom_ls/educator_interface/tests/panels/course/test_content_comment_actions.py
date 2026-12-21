"""Tests for the action that comments on a row of the course outline."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import cast

import lxml.html
import pytest

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db import connection
from django.http import HttpResponse
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.factories import (
    ContentCommentFactory,
    ContentCommentReplyFactory,
)
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_comments.models import ContentComment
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


def _valid(item: uuid.UUID | str, **overrides: str) -> dict[str, str]:
    return {
        "item": str(item),
        "reason": "error",
        "text": "A typo in the intro.",
        "quote": "",
        **overrides,
    }


def test_opening_the_form_titles_it_with_the_row_and_posts_the_same_item(
    staff_client: Client,
) -> None:
    course, item = _topic_course("Intro")

    response = staff_client.get(f"{_url(course)}?item={item}", **HTMX)

    assert response.status_code == 200
    document = lxml.html.fromstring(response.content.decode())
    assert "Comment on Intro" in document.text_content()
    assert [i.get("value") for i in document.cssselect("input[name=item]")] == [
        str(item)
    ]
    assert document.cssselect("select[name=reason] optgroup")


def test_saving_writes_the_comment_closes_the_dialog_and_fires_the_event(
    staff_client: Client,
) -> None:
    course, item = _topic_course()

    response = staff_client.post(_url(course), _valid(item, quote="the intro"), **HTMX)

    assert response.status_code == 204
    trigger = response["HX-Trigger"]
    assert "contentCommentsChanged" in trigger
    comment = ContentComment.objects.get()
    assert (comment.course, comment.kind, comment.reason) == (
        course,
        "problem",
        "error",
    )
    assert (comment.text, comment.quote) == ("A typo in the intro.", "the intro")
    assert comment.anchor.title == "Intro"
    assert AuditLogEntry.objects.filter(action="content_comment.created").count() == 1


def test_the_kind_is_derived_from_the_reason(staff_client: Client) -> None:
    course, item = _topic_course()

    staff_client.post(_url(course), _valid(item, reason="addition"), **HTMX)

    assert ContentComment.objects.get().kind == "request"


def test_an_empty_text_answers_422_and_writes_nothing(staff_client: Client) -> None:
    course, item = _topic_course()

    response = staff_client.post(_url(course), _valid(item, text=""), **HTMX)

    assert response.status_code == 422
    assert ContentComment.objects.count() == 0


def test_a_plain_post_with_an_error_renders_the_dialog_with_the_typed_text(
    staff_client: Client,
) -> None:
    course, item = _topic_course()

    response = staff_client.post(
        _url(course), _valid(item, reason="", text="Half written"), follow=False
    )

    assert response.status_code == 422
    assert "Half written" in response.content.decode()


def test_the_reference_panel_comments_on_a_topic_in_a_reference_part(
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

    assert response.status_code == 204
    assert ContentComment.objects.get().course == course


@pytest.mark.parametrize("method", ["get", "post"])
def test_a_placement_in_another_course_is_a_404(
    staff_client: Client, method: str
) -> None:
    course, _item = _topic_course()
    _other, foreign_item = _topic_course("Elsewhere")

    response = getattr(staff_client, method)(
        f"{_url(course)}?item={foreign_item}" if method == "get" else _url(course),
        **({} if method == "get" else {"data": _valid(foreign_item)}),
        **HTMX,
    )

    assert response.status_code == 404
    assert ContentComment.objects.count() == 0


@pytest.mark.parametrize(
    "item", ["", "not-a-uuid", "6f1f2c1e-8d0a-4c53-9a53-0d6f0d1c2b3a"]
)
def test_a_missing_malformed_or_unknown_item_is_a_404(
    staff_client: Client, item: str
) -> None:
    course, _item = _topic_course()

    get = staff_client.get(f"{_url(course)}?item={item}", **HTMX)
    post = staff_client.post(_url(course), _valid(item), **HTMX)

    assert (get.status_code, post.status_code) == (404, 404)


def test_a_part_placement_is_a_404(staff_client: Client) -> None:
    course = cast(Course, CourseFactory())
    part_item = ContentCollectionItemFactory(
        collection_object=course, child_object=CoursePartFactory(), order=0
    )

    response = staff_client.get(f"{_url(course)}?item={part_item.pk}", **HTMX)

    assert response.status_code == 404


@pytest.mark.parametrize(("row", "available"), PREVIEW_AVAILABLE)
def test_the_comment_action_answers_only_for_an_available_course(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    row: str,
    available: bool,
) -> None:
    from freedom_ls.educator_interface.tests.helpers import course_per_reach_row

    organisation = OrganisationFactory()
    course = course_per_reach_row(organisation)[row]
    item = ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=0
    )
    client = logged_in_client(organisation_admin_viewer(organisation))
    url = _content_action_url(organisation, course, "add_content_comment")

    opened = client.get(f"{url}?item={item.pk}", **HTMX)
    saved = client.post(url, _valid(item.pk), **HTMX)

    assert (opened.status_code, saved.status_code) == (
        (200, 204) if available else (404, 404)
    )
    assert ContentComment.objects.count() == (1 if available else 0)


def test_the_comment_is_attributed_to_the_signed_in_educator_and_their_organisation(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    from freedom_ls.educator_interface.tests.helpers import course_per_reach_row

    organisation = OrganisationFactory()
    course = course_per_reach_row(organisation)["owned"]
    item = ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=0
    )
    educator = organisation_admin_viewer(organisation)
    client = logged_in_client(educator)

    client.post(
        _content_action_url(organisation, course, "add_content_comment"),
        _valid(item.pk),
        **HTMX,
    )

    comment = ContentComment.objects.get()
    assert (comment.author, comment.organisation) == (educator, organisation)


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


def test_a_comment_with_no_parameters_is_on_the_course_itself(
    staff_client: Client,
) -> None:
    course, _item = _topic_course()

    opened = staff_client.get(_url(course), **HTMX)
    saved = staff_client.post(
        _url(course), {"reason": "error", "text": "Wrong dates.", "quote": ""}, **HTMX
    )

    assert opened.status_code == 200
    assert f"Comment on {course.title}" in opened.content.decode()
    assert saved.status_code == 204
    comment = ContentComment.objects.get()
    assert (comment.course, _stored_anchor(comment)) == (course, (None, None))


def test_a_comment_on_a_form_row_is_stored_on_the_form(staff_client: Client) -> None:
    course, form, item, _pages = _form_course(pages=1)

    response = staff_client.post(_url(course), _valid(item), **HTMX)

    assert response.status_code == 204
    comment = ContentComment.objects.get()
    assert _stored_anchor(comment) == (
        ContentType.objects.get_for_model(Form).pk,
        form.pk,
    )


def test_a_comment_on_a_page_row_is_stored_on_the_page_and_titled_with_it(
    staff_client: Client,
) -> None:
    course, _form, item, pages = _form_course()
    data = _valid(item, page=str(pages[1].pk))

    opened = staff_client.get(f"{_url(course)}?item={item}&page={pages[1].pk}", **HTMX)
    saved = staff_client.post(_url(course), data, **HTMX)

    assert "Comment on Page 1" in opened.content.decode()
    assert saved.status_code == 204
    comment = ContentComment.objects.get()
    assert _stored_anchor(comment) == (
        ContentType.objects.get_for_model(FormPage).pk,
        pages[1].pk,
    )


def test_the_form_opened_on_a_page_posts_the_same_item_and_page(
    staff_client: Client,
) -> None:
    course, _form, item, pages = _form_course()

    response = staff_client.get(
        f"{_url(course)}?item={item}&page={pages[0].pk}", **HTMX
    )

    document = lxml.html.fromstring(response.content.decode())
    assert {
        field.get("name"): field.get("value")
        for field in document.cssselect("input[type=hidden]")
        if field.get("name") in ("item", "page")
    } == {"item": str(item), "page": str(pages[0].pk)}


@pytest.mark.parametrize("method", ["get", "post"])
def test_a_part_of_no_list_of_this_course_is_a_404(
    staff_client: Client, method: str
) -> None:
    course, _item = _topic_course()
    part = CoursePartFactory()
    other = cast(Course, CourseFactory())
    ContentCollectionItemFactory(collection_object=other, child_object=part, order=0)

    response = (
        staff_client.get(f"{_url(course)}?part={part.pk}", **HTMX)
        if method == "get"
        else staff_client.post(
            _url(course),
            {"part": str(part.pk), "reason": "error", "text": "x", "quote": ""},
            **HTMX,
        )
    )

    assert response.status_code == 404
    assert ContentComment.objects.count() == 0


def test_a_nested_part_is_commented_on_and_titled_with_the_part(
    staff_client: Client,
) -> None:
    course = cast(Course, CourseFactory())
    outer = CoursePartFactory(title="Outer")
    inner = CoursePartFactory(title="Inner")
    ContentCollectionItemFactory(collection_object=course, child_object=outer, order=0)
    ContentCollectionItemFactory(collection_object=outer, child_object=inner, order=0)
    data = {"part": str(inner.pk), "reason": "error", "text": "x", "quote": ""}

    opened = staff_client.get(f"{_url(course)}?part={inner.pk}", **HTMX)
    saved = staff_client.post(_url(course), data, **HTMX)

    assert "Comment on Inner" in opened.content.decode()
    assert saved.status_code == 204
    assert _stored_anchor(ContentComment.objects.get()) == (
        ContentType.objects.get_for_model(inner).pk,
        inner.pk,
    )


def test_a_reference_part_resolves_on_the_reference_panel_only(
    staff_client: Client,
) -> None:
    course = cast(Course, CourseFactory())
    part = CoursePartFactory(title="Appendix")
    CourseReferencePartFactory(course=course, course_part=part, order=0)

    on_reference = staff_client.get(
        f"{_url(course, panel='reference')}?part={part.pk}", **HTMX
    )
    on_content = staff_client.get(f"{_url(course)}?part={part.pk}", **HTMX)

    assert "Comment on Appendix" in on_reference.content.decode()
    assert on_content.status_code == 404


def test_a_part_with_an_item_or_a_page_is_a_404(staff_client: Client) -> None:
    course, item = _topic_course()
    part = CoursePartFactory()
    ContentCollectionItemFactory(collection_object=course, child_object=part, order=5)

    with_item = staff_client.get(f"{_url(course)}?part={part.pk}&item={item}", **HTMX)
    with_page = staff_client.get(
        f"{_url(course)}?part={part.pk}&page={uuid.uuid4()}", **HTMX
    )

    assert (with_item.status_code, with_page.status_code) == (404, 404)


def test_the_part_dialog_lists_only_the_part_s_own_comments_and_posts_its_part(
    staff_client: Client,
) -> None:
    course = cast(Course, CourseFactory())
    part = CoursePartFactory(title="Chapter")
    topic = TopicFactory(title="Inside")
    ContentCollectionItemFactory(collection_object=course, child_object=part, order=0)
    ContentCollectionItemFactory(collection_object=part, child_object=topic, order=0)
    ContentCommentFactory(course=course, anchor=part, text="On the part.")
    ContentCommentFactory(course=course, anchor=topic, text="On the topic.")

    response = staff_client.get(f"{_list_url(course)}?part={part.pk}", **HTMX)

    body = response.content.decode()
    assert "On the part." in body
    assert "On the topic." not in body
    assert f"part={part.pk}" in body


def test_a_page_on_a_topic_is_a_404(staff_client: Client) -> None:
    course, item = _topic_course()

    response = staff_client.get(
        f"{_url(course)}?item={item}&page={uuid.uuid4()}", **HTMX
    )

    assert response.status_code == 404


def test_a_page_with_no_item_is_a_404(staff_client: Client) -> None:
    course, _form, _item, pages = _form_course()

    response = staff_client.get(f"{_url(course)}?page={pages[0].pk}", **HTMX)

    assert response.status_code == 404


def test_a_page_of_another_form_is_a_404(staff_client: Client) -> None:
    course, _form, item, _pages = _form_course()
    _other_course, _other_form, _other_item, other_pages = _form_course()

    response = staff_client.post(
        _url(course), _valid(item, page=str(other_pages[0].pk)), **HTMX
    )

    assert response.status_code == 404
    assert ContentComment.objects.count() == 0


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


def test_a_question_bank_viewer_comments_on_a_quiz_and_its_page(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, item, pages = _quiz_in_available_course(organisation)
    client = _quiz_client(organisation, logged_in_client, holds_role=True)
    url = _content_action_url(organisation, course, "add_content_comment")

    on_quiz = client.post(url, _valid(item), **HTMX)
    on_page = client.post(url, _valid(item, page=str(pages[0].pk)), **HTMX)

    assert (on_quiz.status_code, on_page.status_code) == (204, 204)
    assert ContentComment.objects.count() == 2


@pytest.mark.parametrize("with_page", [False, True])
def test_a_viewer_without_the_role_gets_a_404_on_a_quiz_for_get_and_post(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    with_page: bool,
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, item, pages = _quiz_in_available_course(organisation)
    client = _quiz_client(organisation, logged_in_client, holds_role=False)
    url = _content_action_url(organisation, course, "add_content_comment")
    extra = {"page": str(pages[0].pk)} if with_page else {}
    query = "&".join(f"{k}={v}" for k, v in {"item": item, **extra}.items())

    opened = client.get(f"{url}?{query}", **HTMX)
    saved = client.post(url, _valid(item, **extra), **HTMX)

    assert (opened.status_code, saved.status_code) == (404, 404)
    assert ContentComment.objects.count() == 0


def test_a_viewer_without_the_role_still_comments_on_the_course_itself(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, _item, _pages = _quiz_in_available_course(organisation)
    client = _quiz_client(organisation, logged_in_client, holds_role=False)
    url = _content_action_url(organisation, course, "add_content_comment")

    response = client.post(url, {"reason": "error", "text": "Hi", "quote": ""}, **HTMX)

    assert response.status_code == 204


LIST_TARGET = {"HTTP_HX_TARGET": "content-comments-list"}


def _list_url(course: Course, panel: str = "content") -> str:
    return _content_action_url(
        OrganisationFactory(), course, "content_comments", panel=panel
    )


def _entries(response: HttpResponse) -> list[lxml.html.HtmlElement]:
    document = lxml.html.fromstring(response.content.decode())
    return list(document.cssselect("[data-testid=content-comment]"))


def _course_with_topic(title: str = "Intro") -> tuple[Course, Topic, uuid.UUID]:
    course = cast(Course, CourseFactory())
    topic = cast(Topic, TopicFactory(title=title))
    item = ContentCollectionItemFactory(
        collection_object=course, child_object=topic, order=0
    )
    return course, topic, cast(uuid.UUID, item.pk)


def test_the_list_shows_author_organisation_date_kind_reason_quote_and_text(
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    ContentCommentFactory(
        course=course,
        anchor=topic,
        author=UserFactory(first_name="Ada", last_name="Lovelace"),
        organisation=OrganisationFactory(name="Org A"),
        kind="request",
        reason="addition",
        quote="the intro",
        text="Please add an example.",
    )

    response = staff_client.get(
        f"{_list_url(course)}?item={item}", **HTMX, **LIST_TARGET
    )

    (entry,) = _entries(response)
    text = " ".join(entry.text_content().split())
    for expected in (
        "Ada Lovelace",
        "Org A",
        "Request",
        "Addition",
        "the intro",
        "Please add an example.",
    ):
        assert expected in text
    assert entry.cssselect("time")


def test_a_comment_from_the_owning_organisation_shows_to_an_educator_it_is_shared_with(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    from freedom_ls.educator_interface.tests.helpers import course_per_reach_row

    organisation = OrganisationFactory()
    course = course_per_reach_row(organisation)["shared"]
    owner = OrganisationFactory(name="Owning Org")
    ContentCommentFactory(
        course=course,
        author=UserFactory(first_name="Grace", last_name="Hopper"),
        organisation=owner,
        text="Seen from outside.",
    )
    client = logged_in_client(organisation_admin_viewer(organisation))

    response = client.get(
        _content_action_url(organisation, course, "content_comments"),
        **HTMX,
        **LIST_TARGET,
    )

    (entry,) = _entries(response)
    text = " ".join(entry.text_content().split())
    assert "Grace Hopper" in text
    assert "Owning Org" in text


def test_a_deleted_author_shows_as_deleted_user(staff_client: Client) -> None:
    course, _topic, _item = _course_with_topic()
    ContentCommentFactory(course=course, author=None, text="Orphaned.")

    response = staff_client.get(_list_url(course), **HTMX, **LIST_TARGET)

    (entry,) = _entries(response)
    assert "Deleted user" in entry.text_content()


def test_a_comment_on_changed_content_shows_the_changed_marker_and_stays_listed(
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    ContentCommentFactory(course=course, anchor=topic, content_hash=content_hash(topic))
    topic.content = "Rewritten body"
    topic.save()

    response = staff_client.get(
        f"{_list_url(course)}?item={item}", **HTMX, **LIST_TARGET
    )

    (entry,) = _entries(response)
    assert entry.cssselect("[data-testid=content-changed]")
    assert not entry.cssselect("[data-testid=content-retired]")


def test_a_comment_on_a_retired_topic_shows_the_retired_marker(
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    ContentCommentFactory(course=course, anchor=topic, content_hash=content_hash(topic))
    topic.retired_at = timezone.now()
    topic.save()

    response = staff_client.get(
        f"{_list_url(course)}?item={item}", **HTMX, **LIST_TARGET
    )

    (entry,) = _entries(response)
    assert entry.cssselect("[data-testid=content-retired]")
    assert not entry.cssselect("[data-testid=content-changed]")


def test_markup_in_a_text_or_quote_is_escaped_and_line_breaks_kept(
    staff_client: Client,
) -> None:
    course, _topic, _item = _course_with_topic()
    ContentCommentFactory(
        course=course,
        text="<script>alert(1)</script>\nsecond **line**",
        quote="<b>bold</b>",
    )

    response = staff_client.get(_list_url(course), **HTMX, **LIST_TARGET)

    body = response.content.decode()
    assert "<script>alert(1)</script>" not in body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;<br>second **line**" in body
    assert "&lt;b&gt;bold&lt;/b&gt;" in body


def test_an_empty_list_says_no_one_has_commented(staff_client: Client) -> None:
    course, _topic, _item = _course_with_topic()

    response = staff_client.get(_list_url(course), **HTMX, **LIST_TARGET)

    assert "No one has commented yet." in response.content.decode()


def test_the_list_holds_only_the_comments_on_its_own_anchor_in_its_own_course(
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    ContentCommentFactory(course=course, anchor=topic, text="Mine")
    ContentCommentFactory(course=course, text="Course wide")
    ContentCommentFactory(course=CourseFactory(), anchor=topic, text="Other course")

    response = staff_client.get(
        f"{_list_url(course)}?item={item}", **HTMX, **LIST_TARGET
    )

    assert len(_entries(response)) == 1
    body = response.content.decode()
    assert "Mine" in body
    assert "Course wide" not in body
    assert "Other course" not in body


def test_fetched_into_the_list_element_it_renders_the_entries_alone(
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    ContentCommentFactory(course=course, anchor=topic)

    response = staff_client.get(
        f"{_list_url(course)}?item={item}", **HTMX, **LIST_TARGET
    )

    body = response.content.decode()
    assert "data-modal-footer" not in body
    assert "content-comment" in body


def test_any_other_request_renders_the_whole_dialog(staff_client: Client) -> None:
    course, topic, item = _course_with_topic("Intro")
    ContentCommentFactory(course=course, anchor=topic, text="Inline entry")

    response = staff_client.get(
        f"{_list_url(course)}?item={item}", **HTMX, HTTP_HX_TARGET="app-modal-body"
    )

    document = lxml.html.fromstring(response.content.decode())
    assert "Comments on Intro" in document.text_content()
    assert "Inline entry" in document.text_content()
    assert document.cssselect("footer[data-modal-footer]")
    (list_element,) = document.cssselect("#content-comments-list")
    assert list_element.get("hx-trigger") == "contentCommentsChanged from:body"


def test_posting_to_the_list_action_is_a_404(staff_client: Client) -> None:
    course, _topic, _item = _course_with_topic()

    assert staff_client.post(_list_url(course), {}, **HTMX).status_code == 404


def test_the_list_404s_for_a_placement_in_another_course(staff_client: Client) -> None:
    course, _topic, _item = _course_with_topic()
    _other, _other_topic, foreign = _course_with_topic("Elsewhere")

    response = staff_client.get(
        f"{_list_url(course)}?item={foreign}", **HTMX, **LIST_TARGET
    )

    assert response.status_code == 404


@pytest.mark.parametrize(("row", "available"), PREVIEW_AVAILABLE)
def test_the_list_answers_only_for_an_available_course(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    row: str,
    available: bool,
) -> None:
    from freedom_ls.educator_interface.tests.helpers import course_per_reach_row

    organisation = OrganisationFactory()
    course = course_per_reach_row(organisation)[row]
    client = logged_in_client(organisation_admin_viewer(organisation))

    response = client.get(
        _content_action_url(organisation, course, "content_comments"),
        **HTMX,
        **LIST_TARGET,
    )

    assert response.status_code == (200 if available else 404)


@pytest.mark.parametrize("target", ["content-comments-list", "app-modal-body"])
def test_the_list_gate_withholds_a_quiz_from_a_viewer_without_the_role(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    target: str,
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, item, _pages = _quiz_in_available_course(organisation)
    ContentCommentFactory(course=course, text="Quotes a question")
    url = _content_action_url(organisation, course, "content_comments")
    without = _quiz_client(organisation, logged_in_client, holds_role=False)
    holder = _quiz_client(organisation, logged_in_client, holds_role=True)

    refused = without.get(f"{url}?item={item}", **HTMX, HTTP_HX_TARGET=target)
    allowed = holder.get(f"{url}?item={item}", **HTMX, HTTP_HX_TARGET=target)

    assert (refused.status_code, allowed.status_code) == (404, 200)


def test_listing_comments_costs_the_same_queries_however_many_there_are(
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    url = f"{_list_url(course)}?item={item}"

    def count_queries(comments: int) -> int:
        for _ in range(comments):
            ContentCommentFactory(
                course=course,
                anchor=topic,
                organisation=OrganisationFactory(),
            )
        with CaptureQueriesContext(connection) as captured:
            assert staff_client.get(url, **HTMX, **LIST_TARGET).status_code == 200
        return len(captured)

    count_queries(1)
    assert count_queries(1) == count_queries(8)


def test_saving_a_comment_on_a_quiz_writes_no_question_view(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, item, pages = _quiz_in_available_course(organisation)
    client = _quiz_client(organisation, logged_in_client, holds_role=True)
    url = _content_action_url(organisation, course, "add_content_comment")

    response = client.post(url, _valid(item, page=str(pages[0].pk)), **HTMX)

    assert response.status_code == 204
    assert not AuditLogEntry.unscoped.filter(action="question.viewed").exists()


def _reply_url(course: Course, panel: str = "content") -> str:
    return _content_action_url(
        OrganisationFactory(), course, "reply_to_content_comment", panel=panel
    )


def test_opening_the_reply_form_posts_the_comment_back(staff_client: Client) -> None:
    course, topic, _item = _course_with_topic()
    comment = ContentCommentFactory(course=course, anchor=topic)

    response = staff_client.get(f"{_reply_url(course)}?comment={comment.pk}", **HTMX)

    assert response.status_code == 200
    document = lxml.html.fromstring(response.content.decode())
    assert "Reply to comment" in document.text_content()
    assert [i.get("value") for i in document.cssselect("input[name=comment]")] == [
        str(comment.pk)
    ]
    assert document.cssselect("textarea[name=text]")


def test_saving_a_reply_writes_it_closes_the_dialog_and_fires_the_event(
    staff_client: Client,
) -> None:
    course, topic, _item = _course_with_topic()
    comment = ContentCommentFactory(course=course, anchor=topic)

    response = staff_client.post(
        _reply_url(course), {"comment": str(comment.pk), "text": "Fixed."}, **HTMX
    )

    assert response.status_code == 204
    assert "contentCommentsChanged" in response["HX-Trigger"]
    reply = comment.replies.get()
    assert reply.text == "Fixed."
    assert AuditLogEntry.objects.filter(action="content_comment.replied").count() == 1


def test_a_reply_is_attributed_to_the_signed_in_educator_and_their_organisation(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course = cast(Course, CourseFactory(audience=CourseAudience.PUBLIC))
    course.organisations.add(organisation)
    comment = ContentCommentFactory(course=course)
    user = organisation_admin_viewer(organisation)
    client = logged_in_client(user)

    client.post(
        _content_action_url(organisation, course, "reply_to_content_comment"),
        {"comment": str(comment.pk), "text": "Agreed."},
        **HTMX,
    )

    reply = comment.replies.get()
    assert (reply.author, reply.organisation) == (user, organisation)


def test_an_empty_reply_answers_422_and_writes_nothing(staff_client: Client) -> None:
    course, _topic, _item = _course_with_topic()
    comment = ContentCommentFactory(course=course)

    response = staff_client.post(
        _reply_url(course), {"comment": str(comment.pk), "text": ""}, **HTMX
    )

    assert response.status_code == 422
    assert not comment.replies.exists()


def test_a_reply_over_the_limit_answers_422_and_writes_nothing(
    staff_client: Client,
) -> None:
    course, _topic, _item = _course_with_topic()
    comment = ContentCommentFactory(course=course)

    response = staff_client.post(
        _reply_url(course), {"comment": str(comment.pk), "text": "x" * 4001}, **HTMX
    )

    assert response.status_code == 422
    assert not comment.replies.exists()


def test_a_reply_leaves_the_open_count_alone(staff_client: Client) -> None:
    from freedom_ls.content_comments.queries import anchor_key, open_comment_counts

    course, topic, _item = _course_with_topic()
    comment = ContentCommentFactory(course=course, anchor=topic)
    before = open_comment_counts(course)

    staff_client.post(
        _reply_url(course), {"comment": str(comment.pk), "text": "Fixed."}, **HTMX
    )

    assert open_comment_counts(course) == before == {anchor_key(topic): 1}


def test_a_comment_of_another_course_is_a_404_for_get_and_post(
    staff_client: Client,
) -> None:
    course, _topic, _item = _course_with_topic()
    foreign = ContentCommentFactory(course=cast(Course, CourseFactory()))

    opened = staff_client.get(f"{_reply_url(course)}?comment={foreign.pk}", **HTMX)
    saved = staff_client.post(
        _reply_url(course), {"comment": str(foreign.pk), "text": "Hi"}, **HTMX
    )

    assert (opened.status_code, saved.status_code) == (404, 404)
    assert not foreign.replies.exists()


@pytest.mark.parametrize(
    "value", ["", "nonsense", "5a1f3c52-8d0e-4c0b-9d3a-6e2b7f4c1a90"]
)
def test_a_missing_malformed_or_unknown_comment_is_a_404(
    staff_client: Client, value: str
) -> None:
    course, _topic, _item = _course_with_topic()

    opened = staff_client.get(f"{_reply_url(course)}?comment={value}", **HTMX)
    saved = staff_client.post(
        _reply_url(course), {"comment": value, "text": "Hi"}, **HTMX
    )

    assert (opened.status_code, saved.status_code) == (404, 404)


def test_the_reference_panel_replies_to_a_comment(staff_client: Client) -> None:
    course, _topic, _item = _course_with_topic()
    comment = ContentCommentFactory(course=course)

    response = staff_client.post(
        _reply_url(course, "reference"),
        {"comment": str(comment.pk), "text": "Fixed."},
        **HTMX,
    )

    assert response.status_code == 204
    assert comment.replies.count() == 1


@pytest.mark.parametrize(("row", "available"), PREVIEW_AVAILABLE)
def test_the_reply_action_answers_only_for_an_available_course(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    row: str,
    available: bool,
) -> None:
    from freedom_ls.educator_interface.tests.helpers import course_per_reach_row

    organisation = OrganisationFactory()
    course = course_per_reach_row(organisation)[row]
    comment = ContentCommentFactory(course=course)
    client = logged_in_client(organisation_admin_viewer(organisation))
    url = _content_action_url(organisation, course, "reply_to_content_comment")

    opened = client.get(f"{url}?comment={comment.pk}", **HTMX)
    saved = client.post(url, {"comment": str(comment.pk), "text": "Hi"}, **HTMX)

    assert (opened.status_code, saved.status_code) == (
        (200, 204) if available else (404, 404)
    )
    assert comment.replies.count() == (1 if available else 0)


def test_a_viewer_without_the_role_gets_a_404_replying_on_a_quiz_comment(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, _item, pages = _quiz_in_available_course(organisation)
    on_page = ContentCommentFactory(course=course, anchor=pages[0])
    without = _quiz_client(organisation, logged_in_client, holds_role=False)
    holder = _quiz_client(organisation, logged_in_client, holds_role=True)
    url = _content_action_url(organisation, course, "reply_to_content_comment")
    body = {"comment": str(on_page.pk), "text": "Hi"}

    refused = (
        without.get(f"{url}?comment={on_page.pk}", **HTMX),
        without.post(url, body, **HTMX),
    )
    allowed = (
        holder.get(f"{url}?comment={on_page.pk}", **HTMX),
        holder.post(url, body, **HTMX),
    )

    assert [r.status_code for r in refused] == [404, 404]
    assert [r.status_code for r in allowed] == [200, 204]
    assert on_page.replies.count() == 1


def test_the_gate_reads_the_comments_own_anchor_not_the_request(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, _item, pages = _quiz_in_available_course(organisation)
    on_quiz = ContentCommentFactory(course=course, anchor=pages[0].form)
    client = _quiz_client(organisation, logged_in_client, holds_role=False)
    url = _content_action_url(organisation, course, "reply_to_content_comment")

    response = client.post(
        url,
        {"comment": str(on_quiz.pk), "text": "Hi", "item": "", "page": ""},
        **HTMX,
    )

    assert response.status_code == 404


@pytest.mark.parametrize("model", [Form, FormPage])
def test_a_comment_on_a_gone_form_anchor_is_a_404_without_the_role_and_open_with_it(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    model: type[Form] | type[FormPage],
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, _item, _pages = _quiz_in_available_course(organisation)
    gone = ContentCommentFactory(
        course=course,
        content_type=ContentType.objects.get_for_model(model),
        object_id=uuid.uuid4(),
    )
    without = _quiz_client(organisation, logged_in_client, holds_role=False)
    holder = _quiz_client(organisation, logged_in_client, holds_role=True)
    url = _content_action_url(organisation, course, "reply_to_content_comment")
    body = {"comment": str(gone.pk), "text": "Hi"}

    refused = without.post(url, body, **HTMX)
    allowed = holder.post(url, body, **HTMX)

    assert (refused.status_code, allowed.status_code) == (404, 204)


def test_a_gone_topic_anchor_is_still_open_to_a_viewer_without_the_role(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, _item, _pages = _quiz_in_available_course(organisation)
    gone = ContentCommentFactory(
        course=course,
        content_type=ContentType.objects.get_for_model(Topic),
        object_id=uuid.uuid4(),
    )
    client = _quiz_client(organisation, logged_in_client, holds_role=False)
    url = _content_action_url(organisation, course, "reply_to_content_comment")

    response = client.post(url, {"comment": str(gone.pk), "text": "Hi"}, **HTMX)

    assert response.status_code == 204


def test_saving_a_reply_on_a_quiz_comment_writes_no_question_view(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = cast(Organisation, OrganisationFactory())
    course, _item, pages = _quiz_in_available_course(organisation)
    comment = ContentCommentFactory(course=course, anchor=pages[0])
    client = _quiz_client(organisation, logged_in_client, holds_role=True)
    url = _content_action_url(organisation, course, "reply_to_content_comment")

    client.post(url, {"comment": str(comment.pk), "text": "Hi"}, **HTMX)

    assert not AuditLogEntry.unscoped.filter(action="question.viewed").exists()


def test_the_list_shows_replies_in_order_with_author_and_organisation_and_a_reply_button(
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    comment = ContentCommentFactory(course=course, anchor=topic)
    ContentCommentReplyFactory(
        comment=comment,
        author=UserFactory(first_name="Grace", last_name="Hopper"),
        organisation=OrganisationFactory(name="Owning Org"),
        text="First reply.",
    )
    ContentCommentReplyFactory(comment=comment, text="Second reply.")

    response = staff_client.get(
        f"{_list_url(course)}?item={item}", **HTMX, **LIST_TARGET
    )

    (entry,) = _entries(response)
    replies = entry.cssselect("[data-testid=content-comment-reply]")
    assert " ".join(replies[0].text_content().split()).startswith(
        "Grace Hopper Owning Org"
    )
    assert [r.cssselect("p")[0].text_content() for r in replies] == [
        "First reply.",
        "Second reply.",
    ]
    (button,) = entry.cssselect(f"#content-comment-reply-{comment.pk}")
    assert button.get("aria-label") == f"Reply to {comment.author.display_name}"
    assert "reply_to_content_comment" in button.get("hx-get", "")
    assert f"comment={comment.pk}" in button.get("hx-get", "")


def test_listing_comments_costs_the_same_queries_however_many_replies_there_are(
    staff_client: Client,
) -> None:
    course, topic, item = _course_with_topic()
    comment = ContentCommentFactory(course=course, anchor=topic)
    url = f"{_list_url(course)}?item={item}"

    def count_queries(replies: int) -> int:
        for _ in range(replies):
            ContentCommentReplyFactory(
                comment=comment, organisation=OrganisationFactory()
            )
        with CaptureQueriesContext(connection) as captured:
            assert staff_client.get(url, **HTMX, **LIST_TARGET).status_code == 200
        return len(captured)

    count_queries(1)
    assert count_queries(1) == count_queries(8)


def test_the_standalone_comments_dialog_has_no_divider_above_its_section(
    staff_client: Client,
) -> None:
    """The dialog's section sat under a top border and padding that only
    separate it from Preview content, leaving a rule beneath the header."""
    course, _topic, item = _course_with_topic("Intro")

    response = staff_client.get(f"{_list_url(course)}?item={item}", **HTMX)

    document = lxml.html.fromstring(response.content.decode())
    (section,) = document.cssselect(
        "section[aria-labelledby='content-comments-heading']"
    )
    classes = section.get("class", "").split()
    assert "border-t" not in classes
    assert "pt-6" not in classes

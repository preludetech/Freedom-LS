"""Tests for the action that comments on a row of the course outline."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import cast

import lxml.html
import pytest

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    CourseReferencePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, CourseAudience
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
def test_a_part_parameter_is_a_404_never_a_course_wide_comment(
    staff_client: Client, method: str
) -> None:
    course, _item = _topic_course()
    part = CoursePartFactory()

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

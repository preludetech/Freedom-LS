"""Tests for the action that comments on a row of the course outline."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import cast

import lxml.html
import pytest

from django.contrib.sites.models import Site
from django.test import Client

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
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.tests.helpers import (
    _content_action_url,
    organisation_admin_viewer,
)
from freedom_ls.educator_interface.tests.panels.course.test_content_preview import (
    PREVIEW_AVAILABLE,
)
from freedom_ls.organisations.factories import OrganisationFactory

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

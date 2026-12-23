"""The Content comments list's filters."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import cast
from zoneinfo import ZoneInfo

import lxml.html
import pytest
import time_machine

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _interface_url,
    _visible_text,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_site_role

pytestmark = pytest.mark.django_db

ZONE_NAME = "Africa/Johannesburg"
ZONE = ZoneInfo(ZONE_NAME)
NOW = datetime(2026, 6, 15, 14, 30, tzinfo=ZONE)
MIDNIGHT = datetime(2026, 6, 15, 0, 0, tzinfo=ZONE)
AGE_BANDS = ["under-7", "7-29", "30-89", "90-plus"]


@pytest.fixture
def content_maintainer(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    user = UserFactory(staff=True)
    assign_site_role(user, "content_maintainer")
    client = logged_in_client(user)
    client.cookies["fls_time_zone"] = ZONE_NAME
    return client


def _document(client: Client, query: str = "") -> lxml.html.HtmlElement:
    organisation = OrganisationFactory()
    return _get_document(
        client, _interface_url(organisation.slug, "content-comments") + query
    )


def _texts(client: Client, query: str = "") -> set[str]:
    """The comment texts the list shows, each one a single `Remark...` word."""
    rows = [
        _visible_text(row) for row in _document(client, query).cssselect("tbody tr")
    ]
    return {word for row in rows for word in row.split() if word.startswith("Remark")}


def _comment(label: str, **fields: object) -> ContentComment:
    return cast(ContentComment, ContentCommentFactory(text=f"Remark{label}", **fields))


def _aged(comment: ContentComment, created_at: datetime) -> ContentComment:
    comment.created_at = created_at
    comment.save(update_fields=["created_at"])
    return comment


def test_the_course_filter_narrows_to_the_chosen_courses(content_maintainer: Client):
    first, second, third = CourseFactory(), CourseFactory(), CourseFactory()
    _comment("One", course=first)
    _comment("Two", course=second)
    _comment("Three", course=third)

    shown = _texts(
        content_maintainer,
        f"?content_comments-course={first.pk}&content_comments-course={second.pk}",
    )

    assert shown == {"RemarkOne", "RemarkTwo"}


def test_the_course_filter_offers_only_courses_with_comments(
    content_maintainer: Client,
):
    _comment("One", course=CourseFactory(title="Has comments"))
    CourseFactory(title="Quiet course")

    text = _document(content_maintainer).text_content()

    assert "Has comments" in text
    assert "Quiet course" not in text


@pytest.mark.django_db(transaction=True)
def test_the_course_filter_leaves_out_courses_commented_on_another_site(
    content_maintainer: Client,
):
    other_site = Site.objects.create(domain="other.example", name="Other")
    ContentCommentFactory(site=other_site, course=CourseFactory(title="Elsewhere"))
    _comment("One", course=CourseFactory(title="Here"))

    text = _document(content_maintainer).text_content()

    assert "Here" in text
    assert "Elsewhere" not in text


def test_the_course_filter_labels_a_shared_course_with_its_owner(
    content_maintainer: Client,
):
    owner = OrganisationFactory(name="Owning Academy")
    course = CourseFactory(title="Shared course")
    course.organisations.add(owner)
    _comment("One", course=course)

    assert "Owning Academy" in _document(content_maintainer).text_content()


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("tag=unclear", {"RemarkUnclear", "RemarkBoth"}),
        ("tag=error", {"RemarkError", "RemarkBoth"}),
        (
            "tag=unclear&content_comments-tag=error",
            {"RemarkUnclear", "RemarkError", "RemarkBoth"},
        ),
        ("tag=none", {"RemarkPlain"}),
        (
            "tag=none&content_comments-tag=error",
            {"RemarkPlain", "RemarkError", "RemarkBoth"},
        ),
    ],
)
def test_the_tag_filter(content_maintainer: Client, query: str, expected: set[str]):
    _comment("Unclear", tags=["unclear"])
    _comment("Error", tags=["error"])
    _comment("Both", tags=["unclear", "error"])
    _comment("Plain", tags=[])

    assert _texts(content_maintainer, f"?content_comments-{query}") == expected


def test_the_status_filter_defaults_to_open(content_maintainer: Client):
    _comment("Open")
    _comment("Done", status=ContentComment.Status.RESOLVED)

    assert _texts(content_maintainer) == {"RemarkOpen"}


def test_choosing_both_statuses_shows_both(content_maintainer: Client):
    _comment("Open")
    _comment("Done", status=ContentComment.Status.RESOLVED)

    shown = _texts(
        content_maintainer,
        "?content_comments-status=open&content_comments-status=resolved",
    )

    assert shown == {"RemarkOpen", "RemarkDone"}


def test_choosing_resolved_alone_hides_open_comments(content_maintainer: Client):
    _comment("Open")
    _comment("Done", status=ContentComment.Status.RESOLVED)

    assert _texts(content_maintainer, "?content_comments-status=resolved") == {
        "RemarkDone"
    }


@pytest.mark.parametrize(
    ("age_days", "band"),
    [
        (0, "under-7"),
        (6, "under-7"),
        (7, "7-29"),
        (29, "7-29"),
        (30, "30-89"),
        (89, "30-89"),
        (90, "90-plus"),
        (400, "90-plus"),
    ],
)
@time_machine.travel(NOW, tick=False)
def test_a_comment_falls_in_the_band_of_its_age_in_days_from_the_viewers_midnight(
    content_maintainer: Client, age_days: int, band: str
):
    # The last hour of the day, so the viewer's midnight decides the band, not the time of day.
    _aged(_comment("Aged"), MIDNIGHT - timedelta(days=age_days, hours=-23))

    for candidate in AGE_BANDS:
        shown = _texts(content_maintainer, f"?content_comments-age={candidate}")
        assert (shown == {"RemarkAged"}) is (candidate == band)


@time_machine.travel(NOW, tick=False)
def test_a_comment_from_the_first_instant_of_a_day_is_that_days_age(
    content_maintainer: Client,
):
    _aged(_comment("Edge"), MIDNIGHT - timedelta(days=6))
    _aged(_comment("Older"), MIDNIGHT - timedelta(days=7, seconds=-1))

    assert _texts(content_maintainer, "?content_comments-age=under-7") == {
        "RemarkEdge",
    }
    assert _texts(content_maintainer, "?content_comments-age=7-29") == {"RemarkOlder"}


@time_machine.travel(NOW, tick=False)
def test_several_age_bands_show_the_comments_of_each(content_maintainer: Client):
    _aged(_comment("Fresh"), NOW)
    _aged(_comment("Mid"), NOW - timedelta(days=10))
    _aged(_comment("Old"), NOW - timedelta(days=100))

    shown = _texts(
        content_maintainer,
        "?content_comments-age=under-7&content_comments-age=90-plus",
    )

    assert shown == {"RemarkFresh", "RemarkOld"}

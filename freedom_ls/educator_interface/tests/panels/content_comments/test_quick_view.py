"""The Content comments quick view: what it shows of one comment."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import cast

import lxml.html
import pytest

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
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
from freedom_ls.content_engine.models import Topic
from freedom_ls.educator_interface.tests.helpers import (
    _interface_url,
    _visible_text,
)
from freedom_ls.form_engine.enums import FormStrategy
from freedom_ls.form_engine.factories import FormFactory, FormPageFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_site_role
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.site_context import site_context

pytestmark = pytest.mark.django_db

HTMX = {"HTTP_HX_REQUEST": "true"}
QUIZ_NOTICE = "Needs permission to view quiz questions"


def _client_with_role(
    role: str, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    user = UserFactory(staff=True)
    assign_site_role(user, role)
    return logged_in_client(user)


@pytest.fixture
def content_maintainer(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    return _client_with_role("content_maintainer", logged_in_client)


@pytest.fixture
def site_admin(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> Client:
    return _client_with_role("site_admin", logged_in_client)


def _quick_view(
    client: Client, comment: ContentComment, *, htmx: bool = True
) -> lxml.html.HtmlElement:
    organisation = OrganisationFactory()
    response = client.get(
        _interface_url(
            organisation.slug, f"content-comments/{comment.pk}/__quick-view"
        ),
        **(HTMX if htmx else {}),
    )
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


def _text(document: lxml.html.HtmlElement) -> str:
    return _visible_text(document)


def _quiz_comment(text: str = "The answer to question three is B") -> ContentComment:
    quiz = FormFactory(strategy=FormStrategy.QUIZ)
    return cast(
        ContentComment,
        ContentCommentFactory(anchor=quiz, text=text, content_hash=content_hash(quiz)),
    )


def test_the_thread_shows_the_quote_text_author_course_and_tags(
    content_maintainer: Client,
):
    comment = ContentCommentFactory(
        course=CourseFactory(title="Algebra"),
        anchor=TopicFactory(title="Fractions", file_path="algebra/fractions.md"),
        author=UserFactory(first_name="Ada", last_name="Lovelace"),
        text="The second example is wrong",
        quote="one half plus one half",
        tags=[ContentComment.Tag.ERROR],
    )

    document = _quick_view(content_maintainer, comment)
    text = _text(document)

    assert document.get("data-quick-view-title") == "Fractions"
    assert [
        part in text
        for part in (
            "Algebra",
            "Ada Lovelace",
            "The second example is wrong",
            "one half plus one half",
            "algebra/fractions.md",
            ContentComment.Tag.ERROR.label,
        )
    ] == [True] * 6


def test_the_replies_are_listed_oldest_first(content_maintainer: Client):
    comment = ContentCommentFactory()
    later = ContentCommentReplyFactory(comment=comment, text="Second reply")
    earlier = ContentCommentReplyFactory(comment=comment, text="First reply")
    earlier.created_at = timezone.now() - timedelta(days=1)
    earlier.save(update_fields=["created_at"])
    assert later.created_at > earlier.created_at

    replies = _quick_view(content_maintainer, comment).cssselect(
        "[data-testid='content-comment-reply']"
    )

    assert [
        "First reply" in _text(replies[0]),
        "Second reply" in _text(replies[1]),
    ] == [
        True,
        True,
    ]


def test_a_deleted_author_reads_deleted_user(content_maintainer: Client):
    comment = ContentCommentFactory(author=None, text="Orphaned remark")

    assert "Deleted user" in _text(_quick_view(content_maintainer, comment))


def test_the_title_of_a_comment_on_deleted_content_reads_deleted_content(
    content_maintainer: Client,
):
    topic = TopicFactory()
    comment = ContentCommentFactory(anchor=topic)
    Topic._base_manager.filter(pk=topic.pk).delete()

    document = _quick_view(content_maintainer, comment)

    assert "Deleted content" in document.get("data-quick-view-title", "")


def test_the_subtitle_names_the_owner_of_a_shared_course(content_maintainer: Client):
    course = CourseFactory(title="Shared course")
    owner = OrganisationFactory(name="Owner Academy")
    course.organisations.add(owner)
    comment = ContentCommentFactory(course=course)

    document = _quick_view(content_maintainer, comment)

    assert document.get("data-quick-view-subtitle") == (
        "Shared course · Shared by Owner Academy"
    )


def test_a_course_wide_comment_is_titled_with_the_course(content_maintainer: Client):
    comment = ContentCommentFactory(course=CourseFactory(title="Whole course title"))

    document = _quick_view(content_maintainer, comment)

    assert document.get("data-quick-view-title") == "Whole course title"


def _preview_links(document: lxml.html.HtmlElement) -> list[str]:
    return [
        link.get("href", "")
        for link in document.cssselect("a")
        if "Open preview" in _text(link)
    ]


def test_the_preview_link_of_a_learning_path_topic_names_its_placement(
    content_maintainer: Client,
):
    course = CourseFactory()
    topic = TopicFactory()
    item = ContentCollectionItemFactory(
        collection_object=course, child_object=topic, order=0
    )
    comment = ContentCommentFactory(course=course, anchor=topic)

    (link,) = _preview_links(_quick_view(content_maintainer, comment))

    assert (
        f"courses/{course.pk}/__tabs/content/__panels/content/__actions/preview_content"
        f"?item={item.pk}"
    ) in link


def test_the_preview_link_of_a_reference_topic_uses_the_reference_panel(
    content_maintainer: Client,
):
    course = CourseFactory()
    part = CoursePartFactory()
    CourseReferencePartFactory(course=course, course_part=part, order=0)
    topic = TopicFactory()
    item = ContentCollectionItemFactory(
        collection_object=part, child_object=topic, order=0
    )
    comment = ContentCommentFactory(course=course, anchor=topic)

    (link,) = _preview_links(_quick_view(content_maintainer, comment))

    assert f"__panels/reference/__actions/preview_content?item={item.pk}" in link


def test_the_preview_link_of_a_form_page_names_the_page(content_maintainer: Client):
    course = CourseFactory()
    form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    page = FormPageFactory(form=form)
    item = ContentCollectionItemFactory(
        collection_object=course, child_object=form, order=0
    )
    comment = ContentCommentFactory(
        course=course, anchor=page, content_hash=content_hash(page)
    )

    (link,) = _preview_links(_quick_view(content_maintainer, comment))

    assert f"preview_content?item={item.pk}&page={page.pk}" in link


def test_the_preview_link_of_a_course_wide_comment_opens_the_course_details(
    content_maintainer: Client,
):
    course = CourseFactory()
    comment = ContentCommentFactory(course=course)

    (link,) = _preview_links(_quick_view(content_maintainer, comment))

    assert (
        f"courses/{course.pk}/__tabs/content/__panels/content/__actions/preview_course_details"
        in link
    )


def test_there_is_no_preview_link_once_the_content_is_no_longer_placed(
    content_maintainer: Client,
):
    comment = ContentCommentFactory(anchor=TopicFactory())

    assert _preview_links(_quick_view(content_maintainer, comment)) == []


def test_a_quiz_comment_is_withheld_from_a_site_admin(site_admin: Client):
    document = _quick_view(site_admin, _quiz_comment())

    assert [
        QUIZ_NOTICE in _text(document),
        "The answer to question three is B" in _text(document),
        document.cssselect("form textarea"),
    ] == [True, False, []]


def test_a_quiz_comment_is_shown_to_a_content_maintainer(content_maintainer: Client):
    document = _quick_view(content_maintainer, _quiz_comment())

    assert [
        QUIZ_NOTICE in _text(document),
        "The answer to question three is B" in _text(document),
        len(document.cssselect("form textarea")),
    ] == [False, True, 1]


def test_the_quick_view_of_a_comment_on_another_site_is_a_404(
    content_maintainer: Client,
):
    with site_context(SiteFactory()):
        other = ContentCommentFactory()
    organisation = OrganisationFactory()

    response = content_maintainer.get(
        _interface_url(organisation.slug, f"content-comments/{other.pk}/__quick-view"),
        **HTMX,
    )

    assert response.status_code == 404


def test_the_source_file_does_not_react_to_the_pointer(content_maintainer: Client):
    """The file path is not a link, yet it used to change colour on hover."""
    comment = ContentCommentFactory(
        anchor=TopicFactory(file_path="algebra/fractions.md")
    )

    (value,) = _quick_view(content_maintainer, comment).xpath(
        "//span[normalize-space()='algebra/fractions.md']"
    )

    assert [name for name in value.classes if name.startswith("hover:")] == []

"""Browser flow for commenting from the course outline: the Comment form
opens in the dialog stacked above the page, and saving it refreshes the
outline without closing the part the row sits in.

Focus placement, the dialog stack and which groups stay open across an htmx
swap are browser state the Django test client never runs.
"""

from __future__ import annotations

from typing import cast

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, CoursePart
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
)
from freedom_ls.form_engine.models import FormStrategy
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation

from .helpers import interface_url, no_console_errors

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def _seed_course(user: AbstractBaseUser) -> tuple[Organisation, Course]:
    """An organisation `user` administers, holding a course with one part that
    holds one topic."""
    organisation = cast(Organisation, OrganisationFactory(name="Org A"))
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, user, "organisation_admin", organisation)
    course = cast(Course, CourseFactory(title="Algebra"))
    LearnerCourseRegistrationFactory(
        learner=LearnerFactory(organisation=organisation), course=course
    )
    part = CoursePartFactory(title="Chapter One")
    topic = TopicFactory(title="Inside the part", content="Part body.")
    ContentCollectionItemFactory(collection_object=course, child_object=part, order=0)
    ContentCollectionItemFactory(collection_object=part, child_object=topic, order=0)
    return organisation, course


def test_commenting_on_a_row_in_a_part_leaves_the_part_open(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation, course = _seed_course(educator_user)
    content_url = interface_url(
        live_server, organisation.slug, f"courses/{course.pk}/__tabs/content"
    )
    stacked = page.locator("#app-modal-stacked")

    with no_console_errors(page):
        page.goto(content_url)
        page.get_by_role("button", name="Chapter One", exact=True).locator(
            "visible=true"
        ).click()
        comment_button = page.get_by_role(
            "link", name="Comment on Inside the part"
        ).locator("visible=true")
        comment_button.click()

        expect(stacked).to_be_visible()
        expect(page.locator("#app-modal")).to_be_hidden()
        dialog = page.get_by_role("dialog", name="Comment on Inside the part")
        dialog.get_by_label("Reason").select_option(index=1)
        dialog.locator("textarea[name=text]").fill("This step is unclear.")
        dialog.get_by_role("button", name="Comment", exact=True).click()

        expect(stacked).to_be_hidden()
        expect(
            page.get_by_text("Inside the part", exact=True).locator("visible=true")
        ).to_be_visible()
        expect(
            page.get_by_role("button", name="Chapter One", exact=True).locator(
                "visible=true"
            )
        ).to_have_attribute("aria-expanded", "true")
        count = page.locator("[data-testid='open-comments']").locator("visible=true")
        expect(count).to_have_count(1)
        expect(count).to_have_attribute("aria-label", "1 open comment")
        expect(
            page.get_by_role("link", name="Comment on Inside the part").locator(
                "visible=true"
            )
        ).to_be_focused()


def _open_part_preview(page: Page, content_url: str) -> None:
    page.goto(content_url)
    page.get_by_role("button", name="Chapter One", exact=True).locator(
        "visible=true"
    ).click()
    page.get_by_role("link", name="Preview Inside the part").locator(
        "visible=true"
    ).click()
    expect(page.locator("#app-modal")).to_be_visible()


def _comment_from_the_open_preview(page: Page, text: str) -> None:
    section = page.locator("#app-modal-body section", has_text="Comments")
    section.get_by_role("link", name="Comment", exact=True).click()
    dialog = page.get_by_role("dialog", name="Comment on Inside the part")
    dialog.get_by_label("Reason").select_option(index=1)
    dialog.locator("textarea[name=text]").fill(text)
    dialog.get_by_role("button", name="Comment", exact=True).click()


def test_commenting_from_inside_a_preview_updates_the_list_and_count_under_it(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation, course = _seed_course(educator_user)
    content_url = interface_url(
        live_server, organisation.slug, f"courses/{course.pk}/__tabs/content"
    )
    stacked = page.locator("#app-modal-stacked")
    views: list[str] = []
    page.on(
        "request",
        lambda request: (
            views.append(request.url)
            if "__actions/preview_content" in request.url
            else None
        ),
    )

    with no_console_errors(page):
        _open_part_preview(page, content_url)
        expect(page.locator("#content-comments-list")).to_contain_text(
            "No one has commented yet."
        )
        previews_opened = len(views)

        _comment_from_the_open_preview(page, "This step is unclear.")

        expect(stacked).to_be_hidden()
        expect(page.locator("#app-modal")).to_be_visible()
        expect(page.locator("#content-comments-list")).to_contain_text(
            "This step is unclear."
        )
        expect(page.locator("#content-comments-list")).to_contain_text("Org A")
        count = page.locator("[data-testid='open-comments']").locator("visible=true")
        expect(count).to_have_attribute("aria-label", "1 open comment")
        assert len(views) == previews_opened


def test_escape_in_the_stacked_dialog_leaves_the_preview_open_with_focus_on_comment(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation, course = _seed_course(educator_user)
    content_url = interface_url(
        live_server, organisation.slug, f"courses/{course.pk}/__tabs/content"
    )

    with no_console_errors(page):
        _open_part_preview(page, content_url)
        section = page.locator("#app-modal-body section", has_text="Comments")
        comment_button = section.get_by_role("link", name="Comment", exact=True)
        comment_button.click()
        expect(page.locator("#app-modal-stacked")).to_be_visible()

        page.keyboard.press("Escape")

        expect(page.locator("#app-modal-stacked")).to_be_hidden()
        expect(page.locator("#app-modal")).to_be_visible()
        expect(comment_button).to_be_focused()


def test_commenting_from_the_course_details_preview_lists_the_comment(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation, course = _seed_course(educator_user)
    content_url = interface_url(
        live_server, organisation.slug, f"courses/{course.pk}/__tabs/content"
    )

    with no_console_errors(page):
        page.goto(content_url)
        page.get_by_role("link", name="Preview course details page").locator(
            "visible=true"
        ).click()
        section = page.locator("#app-modal-body section", has_text="Comments")
        section.get_by_role("link", name="Comment", exact=True).click()
        dialog = page.get_by_role("dialog", name="Comment on Algebra")
        dialog.get_by_label("Reason").select_option(index=1)
        dialog.locator("textarea[name=text]").fill("The summary is out of date.")
        dialog.get_by_role("button", name="Comment", exact=True).click()

        expect(page.locator("#app-modal-stacked")).to_be_hidden()
        expect(page.locator("#content-comments-list")).to_contain_text(
            "The summary is out of date."
        )
        expect(page.get_by_role("dialog", name="Algebra (Preview)")).to_be_visible()


def test_a_viewer_without_the_question_role_sees_no_comment_on_a_quiz_row(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation, course = _seed_course(educator_user)
    quiz = FormFactory(title="Safety quiz", strategy=FormStrategy.QUIZ)
    FormQuestionFactory(form_page=FormPageFactory(form=quiz, title="Q one"))
    ContentCollectionItemFactory(collection_object=course, child_object=quiz, order=1)

    page.goto(
        interface_url(
            live_server, organisation.slug, f"courses/{course.pk}/__tabs/content"
        )
    )

    expect(
        page.get_by_role("button", name="Needs permission")
        .locator("visible=true")
        .first
    ).to_be_visible()
    expect(page.get_by_role("link", name="Comment on Safety quiz")).to_have_count(0)


def test_commenting_from_a_part_s_dialog_lists_the_comment_with_the_dialog_open(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation, course = _seed_course(educator_user)
    content_url = interface_url(
        live_server, organisation.slug, f"courses/{course.pk}/__tabs/content"
    )

    with no_console_errors(page):
        page.goto(content_url)
        page.get_by_role("link", name="Comment on Chapter One").locator(
            "visible=true"
        ).click()
        expect(page.locator("#app-modal")).to_be_visible()
        expect(page.locator("#content-comments-list")).to_contain_text(
            "No one has commented yet."
        )
        section = page.locator("#app-modal-body section", has_text="Comments")
        section.get_by_role("link", name="Comment", exact=True).click()
        dialog = page.get_by_role("dialog", name="Comment on Chapter One")
        dialog.get_by_label("Reason").select_option(index=1)
        dialog.locator("textarea[name=text]").fill("Reorder this chapter.")
        dialog.get_by_role("button", name="Comment", exact=True).click()

        expect(page.locator("#app-modal-stacked")).to_be_hidden()
        expect(page.locator("#app-modal")).to_be_visible()
        expect(page.locator("#content-comments-list")).to_contain_text(
            "Reorder this chapter."
        )


def test_replying_in_a_part_s_dialog_lists_the_reply_and_returns_focus_to_reply(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation, course = _seed_course(educator_user)
    part = CoursePart.objects.get(title="Chapter One")
    comment = ContentCommentFactory(course=course, anchor=part, text="Reorder this.")
    content_url = interface_url(
        live_server, organisation.slug, f"courses/{course.pk}/__tabs/content"
    )

    with no_console_errors(page):
        page.goto(content_url)
        page.get_by_role("link", name="Comment on Chapter One").locator(
            "visible=true"
        ).click()
        reply_button = page.locator(f"#content-comment-reply-{comment.pk}")
        reply_button.click()
        dialog = page.get_by_role("dialog", name="Reply to comment")
        expect(page.locator("#app-modal-stacked")).to_be_visible()
        dialog.locator("textarea[name=text]").fill("Done in the next import.")
        dialog.get_by_role("button", name="Reply", exact=True).click()

        expect(page.locator("#app-modal-stacked")).to_be_hidden()
        expect(page.locator("#app-modal")).to_be_visible()
        expect(page.locator("#content-comments-list")).to_contain_text(
            "Done in the next import."
        )
        expect(page.get_by_test_id("content-comment-reply")).to_have_count(1)
        expect(reply_button).to_be_focused()

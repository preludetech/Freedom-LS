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

from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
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

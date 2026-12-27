"""An educator restarts an individual learner's and a cohort learner's course
from the learner course page, reached from the learner page's Courses tab, and
each learner then opens the course at 0%."""

from __future__ import annotations

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Browser, Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser
from django.urls import reverse

from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.educator_interface.tests.playwright.helpers import interface_url
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.reports.tests.helpers import topic_progress
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import assert_canvas_holds_only_boxes

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def _course_with_two_topics(title: str) -> tuple[Course, list[Topic]]:
    course: Course = CourseFactory(title=title)
    topics: list[Topic] = [TopicFactory() for _ in range(2)]
    for order, topic in enumerate(topics):
        ContentCollectionItemFactory(
            collection_object=course, child_object=topic, order=order
        )
    return course, topics


def _complete_every_topic(
    learner: Learner, course: Course, topics: list[Topic]
) -> None:
    """Completes the topics on the progress record the registration minted."""
    record = CourseProgress.objects.get(learner=learner, course=course)
    for topic in topics:
        topic_progress(record, topic, complete_time=record.created_at)


def _learner_opens_course(
    browser: Browser, live_server: LiveServer, learner: Learner, course: Course
) -> None:
    """The learner opens the course in a browser context of their own and sees
    their progress at 0%."""
    EmailAddress.objects.get_or_create(
        user=learner.user,
        email=learner.user.email,
        defaults={"verified": True, "primary": True},
    )
    context = browser.new_context()
    try:
        learner_page = context.new_page()
        sign_in(learner_page, live_server, learner.user)
        learner_page.goto(
            live_server.url
            + reverse(
                "learner_interface:course_home", kwargs={"course_slug": course.slug}
            )
        )
        expect(
            learner_page.get_by_role("progressbar", name=f"Progress for {course.title}")
        ).to_have_attribute("value", "0")
    finally:
        context.close()


def test_restarting_an_individual_and_a_cohort_learners_course(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
    browser: Browser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    course, topics = _course_with_two_topics("Algebra")
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    CohortCourseRegistrationFactory(cohort=cohort, course=course)

    individual = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Lovelace"
    )
    LearnerCourseRegistrationFactory(learner=individual, course=course)
    _complete_every_topic(individual, course, topics)

    member = LearnerFactory(
        organisation=organisation, user__first_name="Grace", user__last_name="Hopper"
    )
    CohortMembershipFactory(learner=member, cohort=cohort)
    _complete_every_topic(member, course, topics)

    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    modal = page.locator("#app-modal")
    main = page.get_by_role("main")

    for learner, reason in ((individual, "Wrong cohort"), (member, "Restart needed")):
        page.goto(
            interface_url(live_server, organisation.slug, f"learners/{learner.pk}")
        )
        page.get_by_label("Learner sections").get_by_role(
            "link", name="Courses", exact=True
        ).click()
        courses = main.locator("section[data-panel='courses']")
        expect(
            courses.get_by_role("progressbar", name="Algebra progress").first
        ).to_have_attribute("value", "100")

        courses.get_by_role("link", name="Algebra", exact=True).filter(
            visible=True
        ).click()
        registration = main.locator("section[data-panel='registration']")
        registration.get_by_role("link", name="Restart course", exact=True).click()
        modal.get_by_role("button", name="Restart course", exact=True).click()
        expect(modal.get_by_text("This field is required.")).to_be_visible()
        expect(modal).to_be_visible()

        modal.get_by_label("Reason").fill(reason)
        modal.get_by_role("button", name="Restart course", exact=True).click()
        expect(modal).to_be_hidden()
        figures = main.locator("section[data-panel='figures']")
        expect(figures.get_by_text("Earlier run", exact=True)).to_be_visible()
        expect(registration).to_be_hidden()

        page.goto(
            interface_url(
                live_server, organisation.slug, f"learners/{learner.pk}/__tabs/courses"
            )
        )
        # A narrow panel shows each run as a card and a wide one as a table row.
        runs = courses.locator("tbody tr, [data-row-cards] > li").filter(visible=True)
        earlier = runs.filter(has_text="Earlier run")
        expect(earlier).to_have_count(1)
        expect(earlier.get_by_role("button")).to_have_count(0)
        assert_canvas_holds_only_boxes(page)

        page.get_by_label("Learner sections").get_by_role(
            "link", name="History", exact=True
        ).click()
        history = main.get_by_role("row").filter(
            has_text="Learner course registration restarted"
        )
        expect(history).to_have_count(1)

        _learner_opens_course(browser, live_server, learner, course)

"""Browser flow for a learner whose dashboard and course pages show applications."""

from __future__ import annotations

import re
from urllib.parse import urlencode, urlparse

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site
from django.utils import timezone

from freedom_ls.accounts.factories import SiteSignupPolicyFactory
from freedom_ls.accounts.models import User
from freedom_ls.accounts.tests.playwright_fixtures import LOGGED_IN_PASSWORD
from freedom_ls.conftest import reverse_url
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.tests.app_guards import app_not_installed
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

if app_not_installed("freedom_ls.course_applications"):
    pytest.skip("course_applications not installed", allow_module_level=True)
if app_not_installed("freedom_ls.learner_interface"):
    pytest.skip("learner_interface not installed", allow_module_level=True)

from freedom_ls.course_applications.models import CourseApplication
from freedom_ls.learner_interface.tests.playwright.helpers import (
    box_of,
    computed_style,
    course_detail_url,
    create_dashboard_courses,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def _assert_an_application_row_title_is_as_heavy_as_a_course_row_title(
    page: Page, dashboard_url: str, user: User
) -> None:
    applied = CourseFactory(
        title="Applied Course",
        slug="applied-course",
        access_config={"access_type": "application_gated"},
    )
    CourseApplication.objects.create(
        user=user,
        course=applied,
        organisation=get_default_organisation(applied.site),
        state=CourseApplication.State.DRAFT,
    )
    page.set_viewport_size({"width": 375, "height": 900})
    page.goto(dashboard_url)
    application_title = (
        page.locator("section")
        .filter(has=page.get_by_role("heading", name="Your applications"))
        .get_by_role("heading", name="Applied Course")
    )
    course_title = (
        page.locator("#section-page-available")
        .get_by_test_id("section-row-list")
        .get_by_role("heading", name="Free Course A")
    )
    assert computed_style(application_title, "fontWeight") == computed_style(
        course_title, "fontWeight"
    ), "application row title weight"


def _assert_the_previous_application_link_stays_on_one_line(
    page: Page, live_server: LiveServer, user: User
) -> None:
    """The "View your previous application" label used to wrap at 375px."""
    course = CourseFactory(
        title="Closed Application Course",
        slug="closed-application-course",
        access_config={"access_type": "application_gated"},
    )
    CourseApplication.objects.create(
        user=user,
        course=course,
        organisation=get_default_organisation(course.site),
        state=CourseApplication.State.WITHDRAWN,
        withdrawn_at=timezone.now(),
    )

    for viewport in QA_VIEWPORTS:
        step = f"previous application link at {viewport['width']}px"
        page.set_viewport_size(viewport)
        page.goto(course_detail_url(live_server, course))
        link = page.get_by_role("link", name="View your previous application")
        expect(link, step).to_be_visible()
        line_height = link.evaluate("el => parseFloat(getComputedStyle(el).lineHeight)")
        padding = link.evaluate(
            "el => parseFloat(getComputedStyle(el).paddingTop)"
            " + parseFloat(getComputedStyle(el).paddingBottom)"
        )
        height = box_of(link)["height"]
        assert height <= line_height + padding + 1, (step, "label wraps", height)
        assert_no_horizontal_overflow(page)


def _assert_back_leaves_the_course_after_a_cancelled_application(
    page: Page, live_server: LiveServer, dashboard_url: str
) -> None:
    """Back used to bounce to the application the learner had just cancelled."""
    # The title sorts first, so the card is on the Available section's first page.
    course = CourseFactory(
        title="Application Back Course",
        slug="application-back-course",
        access_config={"access_type": "application_gated"},
    )
    detail_url = course_detail_url(live_server, course)

    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(dashboard_url)
    page.locator("article", has_text=course.title).get_by_role(
        "link", name="Details"
    ).click()
    expect(page, "application: course page").to_have_url(detail_url)
    page.get_by_role("link", name="Apply now").click()
    page.get_by_role("link", name="Back").click()
    expect(page, "application: cancelled").to_have_url(detail_url)

    page.get_by_role("link", name="Back").click()

    expect(page, "application: Back after cancelling").to_have_url(dashboard_url)


def _sign_in_on_the_way_to(
    page: Page, live_server: LiveServer, user: User, url: str
) -> None:
    """Sign out, then sign in through the form that leads on to `url`."""
    page.context.clear_cookies()
    login_url = reverse_url(live_server, "account_login")
    page.goto(f"{login_url}?{urlencode({'next': urlparse(url).path})}")
    page.get_by_label("Email").fill(user.email)
    page.get_by_label(re.compile(r"^Password")).fill(LOGGED_IN_PASSWORD)
    page.get_by_role("button", name="Log in").click()


def _assert_back_from_an_application_reached_by_signing_in_goes_to_the_course(
    page: Page, live_server: LiveServer, user: User
) -> None:
    """A sign-in step sends a learner who returns to it straight back to the
    application, so Back goes to the course."""
    course = CourseFactory(
        title="Sign In To Apply Course",
        slug="sign-in-to-apply-course",
        access_config={"access_type": "application_gated"},
    )
    apply_url = reverse_url(
        live_server, "course_applications:apply", kwargs={"course_slug": course.slug}
    )
    detail_url = course_detail_url(live_server, course)

    _sign_in_on_the_way_to(page, live_server, user, apply_url)
    expect(page, "sign in: application page").to_have_url(apply_url)
    page.get_by_role("link", name="Back").click()

    expect(page, "sign in: Back from the application").to_have_url(detail_url)

    SiteSignupPolicyFactory(
        site=course.site,
        additional_registration_forms=[
            "freedom_ls.accounts.tests._completion_view_fixtures.PhoneNumberForm"
        ],
    )
    page.get_by_role("link", name="Apply now").click()
    page.get_by_label("Phone number").fill("+27 11 555 1234")
    page.get_by_role("button", name="Save and continue").click()
    expect(page, "registration form: application page").to_have_url(apply_url)
    page.get_by_role("link", name="Back").click()

    expect(page, "registration form: Back from the application").to_have_url(detail_url)


def _assert_back_from_a_page_reached_by_signing_in_goes_to_the_dashboard(
    page: Page, live_server: LiveServer, user: User, dashboard_url: str
) -> None:
    """Back on the course page and the application status page used to return to
    the login page, which sent the learner to the same page again."""
    course = CourseFactory(
        title="Sign In To Read Course",
        slug="sign-in-to-read-course",
        access_config={"access_type": "application_gated"},
    )
    application = CourseApplication.objects.create(
        user=user,
        course=course,
        organisation=get_default_organisation(course.site),
        state=CourseApplication.State.SUBMITTED,
        submitted_at=timezone.now(),
    )
    status_url = reverse_url(
        live_server, "course_applications:status", kwargs={"pk": application.pk}
    )
    detail_url = course_detail_url(live_server, course)
    course_url = reverse_url(
        live_server,
        "learner_interface:course_home",
        kwargs={"course_slug": course.slug},
    )

    _sign_in_on_the_way_to(page, live_server, user, course_url)
    expect(page, "sign in: course page").to_have_url(detail_url)
    page.get_by_role("link", name="Back").click()

    expect(page, "sign in: Back from the course page").to_have_url(dashboard_url)

    _sign_in_on_the_way_to(page, live_server, user, status_url)
    expect(page, "sign in: status page").to_have_url(status_url)
    page.get_by_role("link", name="Back").click()

    expect(page, "sign in: Back from the status page").to_have_url(dashboard_url)


def test_learner_browses_courses_they_have_applications_for(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
    mock_site_context: Site,
) -> None:
    """Application rows and links read well on a learner's pages.

    - An application row's title is as heavy as a course row's.
    - The link to a previous application stays on one line.
    - Cancelling an application leaves Back working.
    - Back works on an application page reached by signing in.
    - Back leaves a course page and a status page reached by signing in.
    """
    page = logged_in_page
    create_dashboard_courses(logged_in_user)
    dashboard_url = str(reverse_url(live_server, "learner_interface:dashboard"))

    _assert_an_application_row_title_is_as_heavy_as_a_course_row_title(
        page, dashboard_url, logged_in_user
    )
    _assert_the_previous_application_link_stays_on_one_line(
        page, live_server, logged_in_user
    )
    _assert_back_leaves_the_course_after_a_cancelled_application(
        page, live_server, dashboard_url
    )
    _assert_back_from_an_application_reached_by_signing_in_goes_to_the_course(
        page, live_server, logged_in_user
    )
    _assert_back_from_a_page_reached_by_signing_in_goes_to_the_dashboard(
        page, live_server, logged_in_user, dashboard_url
    )

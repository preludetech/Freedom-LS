"""Browser flow for a learner pausing and resuming their own course.

The Django test client covers who may pause, the limits and each refusal
(``views/test_course_self_pause.py``). What only a browser shows is covered here:
the control swapping into the form and back, the focus move onto a field error,
the full reload after the post and the paused card on the dashboard.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.deadlines.factories import SiteDeadlineConfigFactory
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def test_learner_pauses_and_resumes_their_course(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
) -> None:
    """A learner pauses their own course and resumes it.

    - The pause control opens a form that shows the pause limits, and Cancel closes it.
    - A reason of spaces is refused and focus lands on the reason field.
    - A valid pause reloads the page with the paused callout and a toast.
    - The dashboard card reads "Paused until" the resume date.
    - Resume course reloads the page with the course open again and a toast.
    """
    page = logged_in_page
    SiteDeadlineConfigFactory(learners_may_pause="on", max_pauses=2, max_pause_days=30)
    course = CourseFactory(
        title="Pausable Course",
        slug="pausable-course",
        file_path="courses/pausable/course.md",
        access_config={"access_type": "free"},
    )
    course.items.create(child=TopicFactory(), order=0)
    LearnerCourseRegistrationFactory(
        learner__user=logged_in_user, course=course, is_active=True
    )
    detail_url = reverse_url(
        live_server,
        "learner_interface:course_detail",
        kwargs={"course_slug": course.slug},
    )
    pause_button = page.get_by_role("button", name="Pause course")
    reason = page.get_by_label("Reason")

    # The control opens the form with the limits, and Cancel puts the control back.
    page.goto(detail_url)
    pause_button.click()
    expect(
        page.get_by_text("You have 2 of 2 pauses left."),
        "the form shows the pause limits",
    ).to_be_visible()
    console_errors: list[str] = []
    page.on(
        "console",
        lambda message: console_errors.append(message.text)
        if message.type in ("error", "warning")
        else None,
    )
    page.get_by_role("button", name="Cancel").click()
    # The form's own submit button has the same name, so wait for the form to go.
    expect(reason, "Cancel closes the form").to_be_hidden()
    expect(pause_button, "Cancel brings the pause control back").to_be_visible()
    assert console_errors == [], (
        "Cancel inherited the form's hx-disabled-elt and logged a console error"
    )
    pause_button.click()

    # A reason of spaces passes the browser's required check and the form refuses it.
    reason.fill("   ")
    page.get_by_role("button", name="Pause course").click()
    expect(
        page.get_by_text("Give a reason."), "the refused reason shows its error"
    ).to_be_visible()
    expect(reason, "focus lands on the reason field").to_be_focused()

    # A valid pause reloads the page with the callout and the toast.
    reason.fill("Away on holiday")
    page.get_by_role("button", name="Pause course").click()
    callout = page.get_by_test_id("course-paused-callout")
    expect(callout, "the page reloads with the paused callout").to_contain_text(
        "You paused this course."
    )
    expect(
        page.get_by_text("You paused this course.").first,
        "the pause toast shows",
    ).to_be_visible()

    # The dashboard card shows the pause.
    page.goto(reverse_url(live_server, "learner_interface:dashboard"))
    expect(
        page.get_by_text("Paused until").first,
        "the dashboard card shows the resume date",
    ).to_be_visible()

    # Resuming reloads the page with the course open again.
    page.goto(detail_url)
    page.get_by_role("button", name="Resume course").click()
    expect(
        page.get_by_text("You resumed this course.").first,
        "the resume toast shows",
    ).to_be_visible()
    expect(callout, "the paused callout is gone").to_have_count(0)
    expect(
        page.get_by_role("link", name="Start Course").or_(
            page.get_by_role("link", name="Continue Course")
        ),
        "the course call to action is back",
    ).to_be_visible()

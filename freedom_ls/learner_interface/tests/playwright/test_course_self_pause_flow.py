"""Browser flow for a learner pausing and resuming their own course in the course player.

The Django test client covers who may pause, the limits and each refusal
(``views/test_course_self_pause.py``). What only a browser shows is covered here:
the link at the bottom of the outline, Cancel returning to the item, the focus move
onto a field error, the paused panel after the post, course detail keeping only its
CTA, and the paused card on the dashboard.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.deadlines.factories import SiteDeadlineConfigFactory
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormStrategy
from freedom_ls.learner_interface.tests.helpers import form_attempt
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def test_learner_pauses_and_resumes_their_course_in_the_player(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
) -> None:
    """A learner pauses their own course from the player and resumes it.

    - "Pause course" at the bottom of the outline opens the pause page with the
      limits, and Cancel returns to the item.
    - A reason of spaces is refused and focus lands on the reason field.
    - A valid pause shows the paused panel, a toast and an outline that links nowhere.
    - The panel's "Your results" opens a completed quiz's results, and its back link
      returns to the panel.
    - Course detail keeps its CTA and one "Paused until" line, with no control.
    - The dashboard card reads "Paused until" the resume date.
    - Resume course on the panel opens the course again with a toast.
    """
    page = logged_in_page
    SiteDeadlineConfigFactory(learners_may_pause="on", max_pauses=2, max_pause_days=30)
    course = CourseFactory(
        title="Pausable Course",
        slug="pausable-course",
        file_path="courses/pausable/course.md",
        access_config={"access_type": "free"},
    )
    course.items.create(child=TopicFactory(title="First topic"), order=0)
    course.items.create(child=TopicFactory(title="Second topic"), order=1)
    quiz = FormFactory(
        title="Safety quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=70
    )
    course.items.create(child=quiz, order=2)
    LearnerCourseRegistrationFactory(
        learner__user=logged_in_user, course=course, is_active=True
    )
    form_attempt(
        course,
        logged_in_user,
        quiz,
        completed_time=datetime(2026, 3, 1, 10, 0, tzinfo=UTC),
        scores={"score": 4, "max_score": 5},
    )
    item_url = reverse_url(
        live_server,
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    detail_url = reverse_url(
        live_server,
        "learner_interface:course_detail",
        kwargs={"course_slug": course.slug},
    )
    pause_link = page.get_by_role("link", name="Pause course")
    reason = page.get_by_label("Reason")
    panel = page.get_by_test_id("course-paused-panel")

    # The outline's link opens the pause page with the limits; Cancel returns to the item.
    page.goto(item_url)
    pause_link.click()
    expect(
        page.get_by_text("You have 2 of 2 pauses left."),
        "the pause page shows the pause limits",
    ).to_be_visible()
    page.get_by_role("link", name="Cancel").click()
    expect(page, "Cancel returns to the item").to_have_url(item_url)
    pause_link.click()

    # A reason of spaces passes the browser's required check and the form refuses it.
    reason.fill("   ")
    page.get_by_role("button", name="Pause course").click()
    expect(
        page.get_by_text("Give a reason."), "the refused reason shows its error"
    ).to_be_visible()
    expect(reason, "focus lands on the reason field").to_be_focused()

    # A valid pause lands on the paused panel, and the outline links nowhere.
    reason.fill("Away on holiday")
    page.get_by_role("button", name="Pause course").click()
    expect(panel, "the player shows the paused panel").to_contain_text("Paused until")
    expect(
        page.get_by_text("You paused this course.").first,
        "the pause toast shows",
    ).to_be_visible()
    expect(
        page.locator("#course-toc-region").get_by_role("link", name="Second topic"),
        "no outline row is a link while paused",
    ).to_have_count(0)
    expect(pause_link, "no pause link while paused").to_have_count(0)

    # The learner's results stay visible from the panel, read-only.
    results = page.get_by_test_id("paused-results")
    expect(results, "the panel lists the completed quiz").to_contain_text(
        "80% · Passed"
    )
    results.get_by_role("link", name="Safety quiz").click()
    expect(page.get_by_text("Quiz passed!"), "the results page opens").to_be_visible()
    expect(
        page.get_by_role("link", name="Retry quiz"), "a paused result offers no retry"
    ).to_have_count(0)
    page.get_by_role("link", name="Back to your paused course").click()
    expect(panel, "the back link returns to the paused panel").to_be_visible()

    # Course detail keeps its CTA and one plain line, and no pause or resume control.
    page.goto(detail_url)
    expect(
        page.get_by_test_id("course-paused-note"),
        "course detail names the pause in one line",
    ).to_contain_text("Paused until")
    expect(
        page.get_by_role("button", name="Resume course"),
        "course detail offers no resume",
    ).to_have_count(0)
    expect(pause_link, "course detail offers no pause").to_have_count(0)

    # The dashboard card shows the pause.
    page.goto(reverse_url(live_server, "learner_interface:dashboard"))
    expect(
        page.get_by_text("Paused until").first,
        "the dashboard card shows the resume date",
    ).to_be_visible()

    # Resuming from the paused panel opens the course again.
    page.goto(item_url)
    page.get_by_role("button", name="Resume course").click()
    expect(
        page.get_by_text("You resumed this course.").first,
        "the resume toast shows",
    ).to_be_visible()
    expect(panel, "the paused panel is gone").to_have_count(0)
    expect(pause_link, "the pause link is back").to_be_visible()

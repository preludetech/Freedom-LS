"""Steps and page setup shared by the learner Playwright flows."""

from __future__ import annotations

import re
from datetime import date

from playwright.sync_api import FloatRect, Locator, Page, expect

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_interface.tests.helpers import set_due_date
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.organisations.factories import OrganisationFactory

# Long enough that it cannot fit a 375px phone's outline, so the row has to
# truncate rather than widen the page.
LONG_TOPIC_TITLE = (
    "Understanding Advanced Assessment Design and Rubric Calibration in Practice"
)

# Dispatches a cancelable beforeunload and reports whether the runner's guard
# called preventDefault on it, i.e. whether the browser would show its native
# "Leave site?" prompt.
BEFOREUNLOAD_PREVENTED = """() => {
    const e = new Event('beforeunload', {cancelable: true});
    window.dispatchEvent(e);
    return e.defaultPrevented;
}"""

# Whether the document's active element is inside the submit dialog panel.
FOCUS_IN_SUBMIT_DIALOG = """() => {
    const panel = document.querySelector('[aria-labelledby="submit-dialog-title"]');
    return panel.contains(document.activeElement);
}"""


def form_item_url(
    live_server: object, course: Course, view_name: str, **kwargs: int
) -> str:
    """The absolute URL of a learner_interface form view for the course's first item."""
    return str(
        reverse_url(
            live_server,
            f"learner_interface:{view_name}",
            kwargs={"course_slug": course.slug, "index": 1, **kwargs},
        )
    )


def navigate_to_form(page: Page, live_server: object, course: Course) -> str:
    """Open the form's landing page and return its URL."""
    url = form_item_url(live_server, course, "view_course_item")
    page.goto(url)
    return url


def start_form(page: Page) -> None:
    """Follow the landing page's Start (or Continue) button to the first runner page."""
    page.get_by_test_id(re.compile(r"^(start|continue)-form-button$")).click()
    expect(page).to_have_url(re.compile(r"/fill_form/1$"))
    # The URL changes before Alpine binds the runner. Until it does, Next submits
    # the form natively and the answered tally does not follow the answers.
    page.wait_for_load_state()


def continue_form(page: Page) -> None:
    """Follow the landing page's Continue button to the runner page last open."""
    page.get_by_test_id("continue-form-button").click()
    expect(page).to_have_url(re.compile(r"/fill_form/\d+$"))
    page.wait_for_load_state()


def answer_multiple_choice_question(page: Page, option_text: str) -> None:
    """Select the option with this exact text by clicking its visible label."""
    page.get_by_text(option_text, exact=True).click()


def boxes_in_one_layout(*locators: Locator) -> list[dict[str, float]]:
    """The boxes of several elements, all read from one layout.

    A viewport resize can still be landing when the page is next read, so boxes
    read one call at a time may come from two different layouts.
    """
    handles = [locator.element_handle() for locator in locators]
    boxes: list[dict[str, float]] = locators[0].page.evaluate(
        "elements => elements.map(el => el.getBoundingClientRect().toJSON())",
        handles,
    )
    assert all(box["width"] > 0 for box in boxes), f"an element is not drawn: {boxes}"
    return boxes


def click_next(page: Page) -> None:
    """Press the runner's Next button, once Alpine has bound it."""
    page.wait_for_load_state()
    page.get_by_role("button", name="Next").click()


def submit_form(page: Page) -> None:
    """Open the final page's submit dialog and confirm it."""
    click_next(page)
    dialog = page.get_by_role("dialog", name="Ready to submit?")
    expect(dialog).to_be_visible()
    dialog.get_by_role("button", name="Submit", exact=True).click()


def box_of(locator: Locator) -> FloatRect:
    box = locator.bounding_box()
    assert box is not None
    return box


def computed_style(locator: Locator, prop: str) -> str:
    style: str = locator.evaluate(f"el => getComputedStyle(el).{prop}")
    return style


def course_detail_url(live_server: object, course: Course) -> str:
    return str(
        reverse_url(
            live_server,
            "learner_interface:course_detail",
            kwargs={"course_slug": course.slug},
        )
    )


def create_dashboard_courses(user: User) -> None:
    """A registered course past its due date, and four free courses to page through."""
    dated = CourseFactory(
        title="Dated Course",
        slug="dated-course",
        access_config={"access_type": "free"},
    )
    dated.organisations.add(OrganisationFactory(name="Plain Academy"))
    long_topic = TopicFactory(title=LONG_TOPIC_TITLE, slug="dated-topic")
    ContentCollectionItemFactory(
        collection_object=dated, child_object=long_topic, order=0
    )
    LearnerCourseRegistrationFactory(learner__user=user, course=dated, is_active=True)
    set_due_date(dated, long_topic, due_date=date(2000, 1, 1))
    for letter in "ABCD":
        CourseFactory(
            title=f"Free Course {letter}",
            slug=f"free-course-{letter.lower()}",
            access_config={"access_type": "free"},
        )

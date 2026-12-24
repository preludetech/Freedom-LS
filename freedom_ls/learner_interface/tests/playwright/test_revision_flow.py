"""Browser flow for a learner's revision session.

The Django test client covers who may open the revision page and what each
answer records (``views/test_course_revision.py``). What only a browser shows
is covered here: the way in from the player's outline, the htmx swaps between
cards, a refused submit leaving the page in place, the focus move onto the
feedback, the pressed state of the guessed toggle, a reload of answered
feedback and the layout at real widths.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Locator, Page, expect
from pytest_django.live_server_helper import LiveServer

from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Topic
from freedom_ls.content_engine.models.question_sections import FormQuestionTopic
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import FormPage, FormQuestion
from freedom_ls.learner_interface.tests.helpers import topic_completion
from freedom_ls.learner_interface.tests.playwright.helpers import (
    answer_multiple_choice_question,
    boxes_in_one_layout,
    click_next,
)
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
    no_console_errors,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

EXPLANATION = "Because a write that fails is a conflict, not a malformed request."


def _bank_question(
    page_row: FormPage, topic: Topic, order: int, **kwargs: str
) -> FormQuestion:
    """A question on `page_row` that tests `topic`, with a right and a wrong option."""
    question: FormQuestion = FormQuestionFactory(
        form_page=page_row,
        question=f"Question number {order}?",
        order=order,
        **kwargs,
    )
    QuestionOptionFactory(question=question, text=f"Right {order}", correct=True)
    QuestionOptionFactory(question=question, text=f"Wrong {order}", correct=False)
    FormQuestionTopic.objects.create(question=question, topic=topic)
    return question


def _press_check_answer(page: Page) -> None:
    page.get_by_role("button", name="Check answer").click()


def _box(locator: Locator) -> dict[str, float]:
    box = locator.bounding_box()
    assert box is not None
    return dict(box)


def _content_width(locator: Locator) -> float:
    """The width inside an element's padding, where its children are laid out."""
    return float(
        locator.evaluate(
            """el => {
                const style = getComputedStyle(el);
                return el.clientWidth
                    - parseFloat(style.paddingLeft)
                    - parseFloat(style.paddingRight);
            }"""
        )
    )


def _is_tinted(locator: Locator) -> bool:
    """Whether a row has a background of its own, not a transparent one."""
    colour = str(locator.evaluate("el => getComputedStyle(el).backgroundColor"))
    return colour not in {"rgba(0, 0, 0, 0)", "transparent"}


def _outline_entry_opens_the_dashboard(card: Locator, outline: Locator) -> None:
    entry = outline.get_by_role("link", name="Revision")
    expect(entry, "outline entry").to_contain_text("3 due")
    # The entry sits under the table of contents, not above it.
    assert (
        _box(entry)["y"]
        > _box(outline.get_by_role("navigation", name="Course outline"))["y"]
    ), "the outline entry is above the table of contents"
    entry.click()

    # The dashboard opens inside the player: the outline stays beside it.
    expect(card.get_by_role("heading", name="Revision")).to_be_visible()
    expect(card.get_by_text("3 questions due.")).to_be_visible()
    expect(entry, "outline beside the dashboard").to_be_visible()


def _starting_shows_the_first_question(
    page: Page, card: Locator, outline: Locator
) -> None:
    start = card.get_by_role("button", name="Start revision")
    assert _box(start)["width"] == pytest.approx(_content_width(card), abs=1), (
        "Start does not span the card"
    )
    start.click()

    expect(page.get_by_text("Question number 1?")).to_be_visible()
    expect(
        outline.get_by_role("link", name="Revision"), "outline beside the question"
    ).to_be_visible()
    check = card.get_by_role("button", name="Check answer")
    assert _box(check)["width"] == pytest.approx(_content_width(card), abs=1), (
        "Check answer does not span the card"
    )


def _an_empty_check_shows_the_error(page: Page, card: Locator) -> None:
    """Checking with nothing selected reaches the server and shows the card's own
    error; the browser's native validation bubble used to block the request."""
    _press_check_answer(page)
    expect(card.get_by_text("Choose an answer.")).to_be_visible()
    expect(page.get_by_text("Question number 1?")).to_be_visible()


def _a_refused_answer_keeps_the_page(
    page: Page, card: Locator, answer_url: str, status: int
) -> None:
    """A plain 403 or 404 on a learner's own submit does not reload the course
    page: the chosen answer stays selected."""
    page.evaluate("() => { window.__notReloaded = true; }")
    page.route(answer_url, lambda route: route.fulfill(status=status, body="Gone"))
    with page.expect_response(answer_url):
        _press_check_answer(page)

    assert page.evaluate("() => window.__notReloaded === true"), (
        f"page reloaded after a {status}"
    )
    expect(card.get_by_label("Wrong 1"), f"after a {status}").to_be_checked()
    page.unroute(answer_url)


def _a_wrong_answer_is_marked_and_next_moves_on(page: Page, card: Locator) -> None:
    feedback = page.locator("#revision-feedback")
    _press_check_answer(page)
    expect(feedback, "focus moves to the feedback").to_be_focused()
    result = feedback.get_by_test_id("revision-result")
    expect(result).to_contain_text("Not quite. The answer is Right 1.")
    expect(result.get_by_text(EXPLANATION)).to_be_visible()
    expect(result.get_by_role("link", name="Revisit: Write Errors")).to_be_visible()
    # Each marked option carries its result as a tint; the unmarked callout does too.
    assert _is_tinted(feedback.locator('li[data-result="wrong"]')), "wrong option"
    assert _is_tinted(feedback.locator('li[data-result="correct"]')), "right option"
    assert _is_tinted(result), "result callout"
    # The option list shares the card's left edge instead of being indented.
    assert _box(feedback.locator("ul"))["x"] == _box(result)["x"], "option list indent"
    assert (
        feedback.locator("ul").evaluate("el => getComputedStyle(el).listStyleType")
        == "none"
    ), "option list markers"

    click_next(page)
    expect(page.get_by_text("Question number 2?")).to_be_visible()


def _a_guessed_answer_survives_a_reload(page: Page, card: Locator) -> None:
    feedback = page.locator("#revision-feedback")
    answer_multiple_choice_question(page, "Right 2")
    _press_check_answer(page)
    guessed = feedback.get_by_role("button", name="I guessed")
    expect(guessed, "before guessing").to_have_attribute("aria-pressed", "false")
    guessed.click()
    expect(guessed, "after guessing").to_have_attribute("aria-pressed", "true")

    page.reload()
    expect(feedback.get_by_test_id("revision-result")).to_contain_text("Correct.")
    expect(guessed, "after a reload").to_have_attribute("aria-pressed", "true")


def _guessed_toggle_and_next_share_a_row(page: Page) -> None:
    """At 375px the toggle and its help line used to push Next onto a line of
    its own."""
    feedback = page.locator("#revision-feedback")
    help_line = feedback.get_by_text("We'll ask you this one again sooner.")
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        toggle_box, next_box, help_box = boxes_in_one_layout(
            feedback.get_by_test_id("revision-guessed"),
            feedback.get_by_test_id("revision-next"),
            help_line,
        )
        assert next_box["y"] < toggle_box["y"] + toggle_box["height"], viewport
        assert toggle_box["y"] < next_box["y"] + next_box["height"], viewport
        assert next_box["x"] > toggle_box["x"], viewport
        assert help_box["y"] >= toggle_box["y"] + toggle_box["height"], viewport
    page.set_viewport_size(QA_VIEWPORTS[-1])


def _the_done_card_counts_the_session(page: Page, card: Locator) -> None:
    click_next(page)
    expect(page.get_by_text("Question number 3?")).to_be_visible()
    answer_multiple_choice_question(page, "Right 3")
    _press_check_answer(page)
    click_next(page)

    expect(card.get_by_role("heading", name="Revision done")).to_be_visible()
    expect(page.get_by_test_id("revision-answered")).to_have_text(
        "You answered 3 questions."
    )
    expect(page.get_by_test_id("revision-knew")).to_have_text("1")
    expect(page.get_by_test_id("revision-hard")).to_have_text("1")
    expect(page.get_by_test_id("revision-forgot")).to_have_text("1")
    back = card.get_by_role("link", name="Back to the course")
    assert _box(back)["width"] == pytest.approx(_content_width(card), abs=1), (
        "Back to the course does not span the card"
    )

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)

    back.click()
    expect(page.get_by_role("heading", name="Write Errors")).to_be_visible()


def test_learner_works_through_a_revision_session(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
) -> None:
    page = logged_in_page
    course = CourseFactory(title="Revision Course", slug="revision-course")
    topic = TopicFactory(title="Write Errors", slug="write-errors")
    ContentCollectionItemFactory(collection_object=course, child_object=topic, order=0)
    LearnerCourseRegistrationFactory(
        learner__user=logged_in_user, course=course, is_active=True
    )
    topic_completion(course, logged_in_user, topic, complete_time=timezone.now())
    bank_page = FormPageFactory(form=FormFactory())
    _bank_question(bank_page, topic, 1, explanation=EXPLANATION)
    _bank_question(bank_page, topic, 2)
    _bank_question(bank_page, topic, 3)
    card = page.locator("#revision-card")
    outline = page.locator("#course-toc-region")
    answer_url = str(
        reverse_url(
            live_server,
            "learner_interface:course_revision_answer",
            kwargs={"course_slug": course.slug},
        )
    )

    page.goto(
        str(
            reverse_url(
                live_server,
                "learner_interface:view_course_item",
                kwargs={"course_slug": course.slug, "index": 1},
            )
        )
    )
    _outline_entry_opens_the_dashboard(card, outline)
    _starting_shows_the_first_question(page, card, outline)
    _an_empty_check_shows_the_error(page, card)
    answer_multiple_choice_question(page, "Wrong 1")
    # 403 also goes through the CSRF refusal handling, so either can fail alone.
    _a_refused_answer_keeps_the_page(page, card, answer_url, 403)
    _a_refused_answer_keeps_the_page(page, card, answer_url, 404)
    # The course player has no #main-content, so the swapped cards must not send
    # the panel framework's focus fallback looking for one. The block starts here
    # because the refused and empty answers log failed requests.
    with no_console_errors(page):
        _a_wrong_answer_is_marked_and_next_moves_on(page, card)
    _a_guessed_answer_survives_a_reload(page, card)
    _guessed_toggle_and_next_share_a_row(page)
    _the_done_card_counts_the_session(page, card)

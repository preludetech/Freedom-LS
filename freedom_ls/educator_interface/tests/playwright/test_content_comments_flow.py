"""Browser flow for commenting inside a content preview: select text, press the
comment icon, type beside the text.

Selections, highlights, where a card sits and what guards unsaved text are
browser state the Django test client never runs.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import cast

import pytest
from playwright.sync_api import Dialog, Locator, Page, Request, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.factories import (
    ContentCommentFactory,
    ContentCommentStatusChangeFactory,
)
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_comments.services import reopen_comment, resolve_comment
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.form_engine.factories import FormFactory, FormPageFactory
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_site_role
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
)

from .helpers import interface_url, named_failures, no_console_errors

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

FILLER = "\n\n".join(f"Filler paragraph number {n}." for n in range(1, 13))
CONTENT = (
    f"Say the main point first.\n\n{FILLER}\n\n"
    "In a letter, put the main point first as well."
)

FLASHCARD = """<c-flashcard>
<c-slot name="front">

Why write letters?

</c-slot>
<c-slot name="back">

To be read.

</c-slot>
</c-flashcard>"""

#: Selects the nth use of a phrase in the previewed content, as a drag would.
SELECT = """([phrase, nth]) => {
    const root = document.querySelector("[data-comment-content]");
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let seen = 0;
    while (walker.nextNode()) {
        const node = walker.currentNode;
        const at = node.data.indexOf(phrase);
        if (at === -1 || (seen += 1) < nth) continue;
        const range = document.createRange();
        range.setStart(node, at);
        range.setEnd(node, at + phrase.length);
        node.parentElement.scrollIntoView({ block: "center" });
        const selection = document.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        return;
    }
    throw new Error(`"${phrase}" is not in the preview`);
}"""

#: The text around each highlighted range: what comes before it in its block.
HIGHLIGHTS = """(name) => Array.from(CSS.highlights.get(name) || [], (range) => [
    range.startContainer.data.slice(0, range.startOffset).trim(),
    range.toString(),
])"""

#: How far a card's top is from the top of a phrase's first highlighted range.
OFFSET_FROM_HIGHLIGHT = """(card) => {
    const [range] = [
        ...(CSS.highlights.get("content-comment-active") || []),
        ...(CSS.highlights.get("content-comment") || []),
    ];
    return Math.abs(card.getBoundingClientRect().top - range.getBoundingClientRect().top);
}"""

#: The space between the "Show resolved" row and the highest card under it.
GAP_BELOW_SHOW_RESOLVED = """() => {
    const row = document.querySelector("[data-show-resolved-box]");
    const tops = Array.from(
        document.querySelectorAll("[data-comment-list] > [data-comment]:not([hidden])"),
        (card) => card.getBoundingClientRect().top,
    );
    return Math.min(...tops) - row.getBoundingClientRect().bottom;
}"""

#: How far below the sticky "Comments" heading a card's top is; negative when
#: the heading covers it.
GAP_BELOW_HEADING = """(card) => {
    const heading = document.getElementById("content-comments-heading").parentElement;
    return card.getBoundingClientRect().top - heading.getBoundingClientRect().bottom;
}"""


@pytest.fixture
def course(educator_user: AbstractBaseUser) -> Course:
    """A course of an organisation the educator administers: a part holding the
    topic "Letters", then the topic "After"."""
    organisation = OrganisationFactory(name="Org A", slug="org-a")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    course = cast(Course, CourseFactory(title="Algebra"))
    LearnerCourseRegistrationFactory(
        learner=LearnerFactory(organisation=organisation), course=course
    )
    part = CoursePartFactory(title="Chapter One")
    ContentCollectionItemFactory(collection_object=course, child_object=part, order=0)
    ContentCollectionItemFactory(
        collection_object=part,
        child_object=TopicFactory(title="Letters", content=CONTENT),
        order=0,
    )
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(title="After"), order=1
    )
    return course


@pytest.fixture
def open_preview(
    live_server: LiveServer, educator_logged_in_page: Page, course: Course
) -> Callable[[str], Page]:
    """Loads the course's Content tab, opens "Chapter One" and previews a topic."""

    def open_topic(title: str) -> Page:
        page = educator_logged_in_page
        page.goto(
            interface_url(live_server, "org-a", f"courses/{course.pk}/__tabs/content")
        )
        _visible(
            page.get_by_role("button", name="Chapter One", exact=True)
        ).first.click()
        _preview(page, title)
        return page

    return open_topic


def _preview(page: Page, title: str) -> None:
    """Previews a topic from the Content tab already on the page."""
    _visible(page.get_by_role("link", name=f"Preview {title}")).click()
    expect(page.locator("[data-comment-list][data-placed]")).to_be_attached()


def _close_preview(page: Page) -> None:
    page.keyboard.press("Escape")
    expect(page.locator("#app-modal")).to_be_hidden()


def _visible(locator: Locator) -> Locator:
    return locator.locator("visible=true")


def _box(page: Page) -> Locator:
    return page.locator("[data-comment-box]")


def _start_comment(page: Page, phrase: str, nth: int = 1) -> None:
    page.evaluate(SELECT, [phrase, nth])
    page.locator("[data-comment-selection]").click()
    expect(_box(page).get_by_role("textbox", name="Comment")).to_be_focused()


def _submit(page: Page) -> None:
    _box(page).get_by_role("button", name="Comment", exact=True).click()


def _add_topics(course: Course, contents: dict[str, str]) -> dict[str, Topic]:
    """A topic after "After" for each title, so each check has its comments to
    itself."""
    topics: dict[str, Topic] = {}
    for order, (title, content) in enumerate(contents.items(), start=2):
        topics[title] = cast(Topic, TopicFactory(title=title, content=content))
        ContentCollectionItemFactory(
            collection_object=course, child_object=topics[title], order=order
        )
    return topics


def _comment_on_selected_text(page: Page) -> None:
    previews: list[str] = []

    def note_preview(request: Request) -> None:
        if "__actions/preview_content" in request.url:
            previews.append(request.url)

    page.on("request", note_preview)

    with no_console_errors(page):
        _start_comment(page, "the main point first", nth=2)
        assert _box(page).evaluate(OFFSET_FROM_HIGHLIGHT) < 40
        page.keyboard.type("Nice work")
        _submit(page)

        card = page.get_by_test_id("content-comment")
        expect(card).to_contain_text("Nice work")
        expect(card).to_be_focused()
        expect(_box(page)).to_be_hidden()
        page.wait_for_function(
            f"card => ({OFFSET_FROM_HIGHLIGHT})(card) < 40", arg=card.element_handle()
        )
        assert page.evaluate(HIGHLIGHTS, "content-comment-active") == [
            ["In a letter, put", "the main point first"]
        ]

    comment = ContentComment.objects.get(text="Nice work")
    assert (comment.quote, comment.tags) == ("the main point first", [])
    assert comment.quote_prefix.endswith("In a letter, put")
    assert comment.quote_suffix.startswith("as well.")
    assert previews == []
    page.remove_listener("request", note_preview)


def _closing_keeps_the_part_open_with_the_new_count(page: Page) -> None:
    count = _visible(page.get_by_test_id("open-comments"))
    expect(count).to_have_attribute("title", "1 open comment")

    _close_preview(page)

    expect(count).to_be_visible()
    expect(_visible(page.get_by_role("link", name="Preview Letters"))).to_be_focused()


def _a_count_opens_the_preview_and_takes_focus_back(page: Page) -> None:
    _visible(page.get_by_role("link", name="1 open comment on Letters")).click()
    expect(page.locator("#app-modal").get_by_test_id("content-comment")).to_be_visible()
    _start_comment(page, "the main point first")
    page.keyboard.type("Say it sooner.")
    _submit(page)
    expect(page.get_by_test_id("content-comment")).to_have_count(2)
    count = _visible(page.locator("[aria-label^='2 open comments on Letters']"))
    expect(count).to_be_visible()

    _close_preview(page)

    expect(count).to_be_focused()


def _open_groups_stay_open_over_a_refresh(
    page: Page, course: Course, poll: Form
) -> None:
    """Comments on a page of a form inside the part, so two groups are open
    when the rows behind the dialog refresh."""
    # On a form itself only, which the refresh puts on its row.
    ContentCommentFactory(course=course, anchor=poll)
    part_toggle = _visible(page.get_by_role("button", name="Chapter One", exact=True))
    form_toggle = _visible(page.get_by_role("button", name="Survey", exact=True))
    form_toggle.click()
    page_preview = _visible(page.get_by_role("link", name="Preview Survey: About you"))
    page_preview.click()
    expect(page.locator("[data-comment-list][data-placed]")).to_be_attached()
    fetched: list[str] = []

    def note_fetched_rows(request: Request) -> None:
        if "outline-children=" in request.url:
            fetched.append(request.url)

    page.on("request", note_fetched_rows)
    page.get_by_role("button", name="Comment on the whole page").click()
    page.keyboard.type("Too short.")
    _submit(page)
    expect(page.get_by_test_id("content-comment")).to_contain_text("Too short.")
    # The rows behind the dialog have refreshed with the new count.
    page_count = _visible(page.locator("[aria-label^='1 open comment on About you']"))
    expect(page_count).to_be_visible()

    _close_preview(page)

    expect(part_toggle).to_have_attribute("aria-expanded", "true")
    expect(form_toggle).to_have_attribute("aria-expanded", "true")
    expect(page_preview).to_be_focused()
    assert fetched == []
    page.remove_listener("request", note_fetched_rows)


def _a_closed_parts_total_opens_it(page: Page) -> None:
    """Starts and ends with "Chapter One" and "Survey" open."""
    part_toggle = _visible(page.get_by_role("button", name="Chapter One", exact=True))
    part_toggle.click()
    expect(part_toggle).to_have_attribute("aria-expanded", "false")

    _visible(
        page.get_by_role("button", name="4 open comments in Chapter One, show rows")
    ).click()

    expect(part_toggle).to_have_attribute("aria-expanded", "true")
    expect(part_toggle).to_be_focused()
    expect(
        _visible(page.get_by_role("link", name="Preview Survey: About you"))
    ).to_be_visible()


def _focus_moves_to_a_closed_form_whose_count_became_a_total(page: Page) -> None:
    """A closed form's own count turns into a total once a page of it has a
    comment, so the count that opened the preview is gone."""
    poll_toggle = _visible(page.get_by_role("button", name="Poll", exact=True))
    _visible(page.get_by_role("link", name="1 open comment on Poll")).click()
    page.locator("#app-modal").get_by_role("link", name="Next").click()
    expect(page.locator("#app-modal")).to_contain_text("First question")
    expect(page.locator("[data-comment-list][data-placed]")).to_be_attached()
    page.get_by_role("button", name="Comment on the whole page").click()
    page.keyboard.type("Unclear.")
    _submit(page)
    expect(page.get_by_test_id("content-comment")).to_contain_text("Unclear.")
    total = _visible(page.locator("[aria-label='2 open comments in Poll, show rows']"))
    expect(total).to_be_visible()

    _close_preview(page)

    expect(poll_toggle).to_be_focused()
    expect(poll_toggle).to_have_attribute("aria-expanded", "false")


def _a_reply_is_written_in_the_card(page: Page) -> None:
    _preview(page, "Letters")
    card = page.get_by_test_id("content-comment").filter(has_text="Say it sooner.")

    with no_console_errors(page):
        card.get_by_role("button", name="Reply").click()
        expect(card.get_by_role("textbox", name="Reply")).to_be_focused()
        page.keyboard.type("Shortened.")
        card.locator("[data-reply-box] button[type=submit]").click()

        expect(card.get_by_test_id("content-comment-reply")).to_contain_text(
            "Shortened."
        )
        expect(card.locator("[data-reply-box]")).to_be_hidden()


def _the_icon_at_the_top_quotes_the_selected_text(page: Page) -> None:
    page.evaluate(SELECT, ["Filler", 1])
    expect(page.locator("[data-comment-selection]")).to_be_visible()

    page.get_by_role("button", name="Comment on the whole page").click()

    expect(_box(page).locator("[name=quote]")).to_have_value("Filler")


def _selecting_other_text_moves_a_started_comment(page: Page) -> None:
    _start_comment(page, "the main point first")
    page.keyboard.type("Half written")

    _start_comment(page, "number 3")

    expect(_box(page).get_by_role("textbox", name="Comment")).to_have_value(
        "Half written"
    )
    expect(_box(page).locator("input[name=quote]")).to_have_value("number 3")

    _box(page).get_by_role("button", name="Cancel").click()
    _close_preview(page)


def _a_comment_on_the_whole_page_keeps_its_tags(page: Page) -> None:
    _preview(page, "Whole page")

    page.get_by_role("button", name="Comment on the whole page").click()
    page.keyboard.type("Good length.")
    tags = _box(page).get_by_role("group", name="Tags, optional")
    tags.get_by_text("Error", exact=True).click()
    tags.get_by_text("Urgent", exact=True).click()
    tags.get_by_text("Error", exact=True).click()
    expect(tags.get_by_role("checkbox", name="Urgent")).to_be_checked()
    _submit(page)

    expect(page.get_by_test_id("content-comment")).to_contain_text("Good length.")
    comment = ContentComment.objects.get(text="Good length.")
    assert (comment.quote, comment.tags) == ("", ["urgent"])
    _close_preview(page)


def _saving_a_comment_leaves_the_content_where_it_was(page: Page) -> None:
    viewport = page.viewport_size
    assert viewport is not None
    _preview(page, "Middle")
    page.set_viewport_size({"width": 1280, "height": 480})
    _start_comment(page, "The middle")
    text = page.get_by_text("The middle.")
    page.keyboard.type("Nice work")
    expect(
        _box(page).get_by_role("button", name="Comment", exact=True)
    ).to_be_in_viewport(ratio=1)
    before = text.bounding_box()

    _submit(page)

    expect(page.get_by_test_id("content-comment")).to_be_focused()
    assert text.bounding_box() == before
    # Some browsers scroll to a sticky heading that takes focus, even in passing.
    expect(page.locator("#content-comments-heading")).not_to_have_attribute(
        "tabindex", "-1"
    )
    _close_preview(page)
    page.set_viewport_size(viewport)


def _a_reply_saved_low_in_a_short_preview_stays_in_view(
    page: Page, course: Course, short: Topic
) -> None:
    """The comments are far taller than the text, so the preview only scrolls
    as far as they reach."""
    viewport = page.viewport_size
    assert viewport is not None
    for number in range(8):
        ContentCommentFactory(course=course, anchor=short, text=f"Point {number}.")
    _preview(page, "Short")
    page.set_viewport_size({"width": 1280, "height": 600})
    card = page.get_by_test_id("content-comment").last
    card.get_by_role("button", name="Reply").click()
    page.keyboard.type("Agreed.")

    card.locator("[data-reply-box] button[type=submit]").click()

    expect(card.get_by_test_id("content-comment-reply")).to_be_in_viewport()
    _close_preview(page)
    page.set_viewport_size(viewport)


def _text_on_a_flashcard_can_be_selected_with_the_mouse(page: Page) -> None:
    _preview(page, "Flashcard")
    text = page.get_by_text("Why write letters?")
    text.scroll_into_view_if_needed()
    box = text.bounding_box()
    assert box is not None
    middle = box["y"] + box["height"] / 2
    page.mouse.move(box["x"] + box["width"] / 2 - 40, middle)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2 + 40, middle, steps=5)
    page.mouse.up()

    expect(page.locator("[data-comment-selection]")).to_be_visible()
    expect(page.get_by_role("button", name="Flip card")).to_have_attribute(
        "aria-pressed", "false"
    )
    _close_preview(page)


def _a_selection_over_the_limit_cannot_be_sent(page: Page) -> None:
    _preview(page, "Long")

    page.locator("[data-comment-content] p").first.click(click_count=3)
    page.locator("[data-comment-selection]").click()

    expect(_box(page).get_by_text("Select less text")).to_be_visible()
    expect(
        _box(page).get_by_role("button", name="Comment", exact=True)
    ).to_be_disabled()
    _box(page).get_by_role("button", name="Cancel").click()
    _close_preview(page)


def _a_quote_across_an_equation_is_found_again(page: Page) -> None:
    _preview(page, "Equation")
    expect(page.locator("[data-comment-content] .katex").first).to_be_visible()
    page.evaluate(
        """() => {
            const paragraphs = document.querySelectorAll("[data-comment-content] p");
            const range = document.createRange();
            range.setStartBefore(paragraphs[0]);
            range.setEndAfter(paragraphs[paragraphs.length - 1]);
            document.getSelection().removeAllRanges();
            document.getSelection().addRange(range);
        }"""
    )
    page.locator("[data-comment-selection]").click()
    page.keyboard.type("Across the equation.")
    _submit(page)
    expect(page.get_by_test_id("content-comment")).to_be_visible()
    assert "x^2" not in ContentComment.objects.get(text="Across the equation.").quote
    _close_preview(page)
    # No highlight is left over to satisfy the wait after opening again.
    page.wait_for_function("!CSS.highlights.has('content-comment')")

    _preview(page, "Equation")

    page.wait_for_function("CSS.highlights.has('content-comment')")
    _close_preview(page)


def _on_a_phone_the_box_is_pinned_below_the_text(page: Page) -> None:
    viewport = page.viewport_size
    assert viewport is not None
    _preview(page, "Phone")
    page.set_viewport_size({"width": 375, "height": 812})

    _start_comment(page, "the main point first")

    # Read together, so both come from the same layout after the resize.
    dialog_bottom, box_top, box_bottom, highlight_bottom = page.evaluate(
        """() => {
            const dialog = document.querySelector("#app-modal").getBoundingClientRect();
            const box = document.querySelector("[data-comment-box]").getBoundingClientRect();
            const [range] = [...CSS.highlights.get("content-comment-active")];
            return [dialog.bottom, box.top, box.bottom, range.getBoundingClientRect().bottom];
        }"""
    )
    assert abs(dialog_bottom - box_bottom) <= 2
    assert highlight_bottom < box_top
    page.keyboard.type("Nice work")
    _submit(page)
    expect(page.get_by_test_id("content-comment")).to_be_in_viewport()
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )
    _close_preview(page)
    page.set_viewport_size(viewport)


def _a_comment_on_content_no_longer_available_keeps_its_words(page: Page) -> None:
    """Removes every course item, so nothing can follow it."""
    _preview(page, "Letters")
    _start_comment(page, "the main point first")
    page.keyboard.type("Half written")
    ContentCollectionItem.objects.all().delete()

    _submit(page)

    expect(
        _box(page).get_by_text("Your changes could not be saved. Try again.")
    ).to_be_visible()
    expect(_box(page).get_by_role("textbox", name="Comment")).to_have_value(
        "Half written"
    )


def test_an_educator_comments_and_replies_on_previewed_text(
    open_preview: Callable[[str], Page], course: Course
) -> None:
    topics = _add_topics(
        course,
        {
            "Middle": f"{FILLER}\n\nThe middle.\n\n{FILLER}",
            "Short": "A short topic.",
            "Flashcard": FLASHCARD,
            "Whole page": "Read this first.",
            "Phone": CONTENT,
            "Long": "word " * 500,
            "Equation": "Before it.\n\n<c-equation>x^2 + y^2</c-equation>\n\nAfter it.",
        },
    )
    survey = FormFactory(title="Survey")
    for order, title in enumerate(["About you", "Your thoughts"]):
        FormPageFactory(form=survey, title=title, order=order)
    poll = cast(Form, FormFactory(title="Poll"))
    for order, title in enumerate(["First question", "Second question"]):
        FormPageFactory(form=poll, title=title, order=order)
    for order, form in enumerate([survey, poll], start=1):
        ContentCollectionItemFactory(
            collection_object=CoursePart.objects.get(), child_object=form, order=order
        )
    page = open_preview("Letters")

    with named_failures("commenting on selected text"):
        _comment_on_selected_text(page)
    with named_failures("closing after a comment"):
        _closing_keeps_the_part_open_with_the_new_count(page)
    with named_failures("opening from a count"):
        _a_count_opens_the_preview_and_takes_focus_back(page)
    with named_failures("commenting with two groups open"):
        _open_groups_stay_open_over_a_refresh(page, course, poll)
    with named_failures("opening a closed part from its total"):
        _a_closed_parts_total_opens_it(page)
    with named_failures("a closed form's count becoming a total"):
        _focus_moves_to_a_closed_form_whose_count_became_a_total(page)
    with named_failures("replying"):
        _a_reply_is_written_in_the_card(page)
    with named_failures("the icon at the top with a selection"):
        _the_icon_at_the_top_quotes_the_selected_text(page)
    with named_failures("selecting other text"):
        _selecting_other_text_moves_a_started_comment(page)
    with named_failures("commenting on the whole page"):
        _a_comment_on_the_whole_page_keeps_its_tags(page)
    with named_failures("saving low in the content"):
        _saving_a_comment_leaves_the_content_where_it_was(page)
    with named_failures("replying low in a short preview"):
        _a_reply_saved_low_in_a_short_preview_stays_in_view(
            page, course, topics["Short"]
        )
    with named_failures("selecting on a flashcard"):
        _text_on_a_flashcard_can_be_selected_with_the_mouse(page)
    with named_failures("selecting over the limit"):
        _a_selection_over_the_limit_cannot_be_sent(page)
    with named_failures("quoting across an equation"):
        _a_quote_across_an_equation_is_found_again(page)
    with named_failures("commenting on a phone"):
        _on_a_phone_the_box_is_pinned_below_the_text(page)
    with named_failures("commenting on removed content"):
        _a_comment_on_content_no_longer_available_keeps_its_words(page)


def _a_saved_comment_marks_the_use_of_the_phrase_it_was_made_on(page: Page) -> None:
    page.wait_for_function("CSS.highlights.has('content-comment')")
    assert page.evaluate(HIGHLIGHTS, "content-comment") == [
        ["In a letter, put", "the main point first"]
    ], "highlighted use of the phrase"
    _close_preview(page)


def _a_comment_whose_text_is_gone_sits_first(page: Page) -> None:
    """The sticky "Comments" heading used to end where the first card starts,
    covering the top edge of the ring that marks an active card."""
    viewport_before = page.viewport_size
    assert viewport_before is not None
    _preview(page, "Gone")

    cards = page.get_by_test_id("content-comment")
    expect(cards, "order of the cards").to_have_text(
        [re.compile("Lost"), re.compile("Found")]
    )
    expect(
        cards.first.get_by_text("A line edited away"), "quote of the lost text"
    ).to_be_in_viewport()
    page.wait_for_function(
        "([first, second]) => first.getBoundingClientRect().bottom"
        " <= second.getBoundingClientRect().top",
        arg=cards.element_handles(),
    )
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        # The ring is a shadow 1px outside the card's border.
        gap = cards.first.evaluate(GAP_BELOW_HEADING)
        assert gap >= 1, f"heading over the ring at {viewport['width']}px: {gap}"
    _close_preview(page)
    page.set_viewport_size(viewport_before)


def _crowding_comments_stay_in_the_column(page: Page) -> None:
    _preview(page, "Crowded")
    comments = page.get_by_test_id("content-comment")

    comments.last.click(position={"x": 100, "y": 20})

    expect(comments.last, "clicked card").to_have_attribute("data-active", "")
    expect(comments.first, "card above it").to_have_css("top", "0px")
    _close_preview(page)


def _clicking_commented_text_brings_its_comment_forward(page: Page) -> None:
    _preview(page, "Clicked")

    page.locator("[data-comment-content]").get_by_text(
        "Filler paragraph number 1.", exact=True
    ).click(position={"x": 10, "y": 8})

    active = page.locator("[data-comment][data-active]")
    expect(active, "active cards").to_have_count(1)
    expect(active, "active card").to_contain_text("Filler paragraph number 1.")
    _close_preview(page)


def _show_resolved_keeps_comments_newest_first(page: Page) -> None:
    """Hidden resolved comments used to drift to the front of the list, so
    showing them put an old one above newer open ones."""
    _preview(page, "Resolved")
    cards = page.get_by_test_id("content-comment")
    tick = page.get_by_role("checkbox", name="Show resolved (1)")
    newest_first = [
        re.compile("Newest and open."),
        re.compile("Older and open."),
        re.compile("Oldest, handled."),
    ]

    tick.check()
    expect(cards, "order when first shown").to_have_text(newest_first)

    tick.uncheck()
    tick.check()
    expect(cards, "order when shown again").to_have_text(newest_first)


def _show_resolved_stays_ticked_after_saving_a_comment(page: Page) -> None:
    """Starts with "Show resolved" ticked."""
    tick = page.get_by_role("checkbox", name="Show resolved (1)")
    resolved = page.get_by_text("Oldest, handled.")

    with no_console_errors(page):
        _start_comment(page, "Say the main point first.")
        page.keyboard.type("A new thought.")
        _submit(page)

        expect(
            page.get_by_text("A new thought.").first, "saved comment"
        ).to_be_visible()
        expect(tick, "Show resolved after saving").to_be_checked()
        expect(resolved, "resolved comment after saving").to_be_visible()

        for viewport in QA_VIEWPORTS:
            page.set_viewport_size(viewport)
            at = f"at {viewport['width']}px"
            expect(resolved, f"resolved comment {at}").to_be_visible()
            gap = page.evaluate(GAP_BELOW_SHOW_RESOLVED)
            assert round(gap) == 12, f"gap below Show resolved {at}: {gap}"


def test_saved_comments_sit_beside_their_text_and_resolved_ones_show_on_request(
    open_preview: Callable[[str], Page], course: Course
) -> None:
    topics = _add_topics(
        course,
        {"Gone": CONTENT, "Crowded": CONTENT, "Clicked": CONTENT, "Resolved": CONTENT},
    )
    ContentCommentFactory(
        course=course,
        anchor=Topic.objects.get(title="Letters"),
        quote="the main point first",
        quote_prefix="Filler paragraph number 12. In a letter, put ",
        quote_suffix=" as well.",
    )
    for text, quote in (
        ("Found", "Say the main point"),
        ("Lost", "A line edited away"),
    ):
        ContentCommentFactory(
            course=course, anchor=topics["Gone"], text=text, quote=quote
        )
    for quote in ("Filler", "paragraph", "number 1."):
        ContentCommentFactory(
            course=course, anchor=topics["Crowded"], text=quote, quote=quote
        )
    for quote in ("Say the main point", "Filler paragraph number 1."):
        ContentCommentFactory(
            course=course, anchor=topics["Clicked"], text=quote, quote=quote
        )
    handled = ContentCommentFactory(
        course=course,
        anchor=topics["Resolved"],
        text="Oldest, handled.",
        status=ContentComment.Status.RESOLVED,
    )
    ContentCommentStatusChangeFactory(comment=handled, note="Handled.")
    for text in ("Older and open.", "Newest and open."):
        ContentCommentFactory(course=course, anchor=topics["Resolved"], text=text)
    page = open_preview("Letters")

    with named_failures("a repeated phrase"):
        _a_saved_comment_marks_the_use_of_the_phrase_it_was_made_on(page)
    with named_failures("a comment whose text is gone"):
        _a_comment_whose_text_is_gone_sits_first(page)
    with named_failures("crowding comments"):
        _crowding_comments_stay_in_the_column(page)
    with named_failures("clicking commented text"):
        _clicking_commented_text_brings_its_comment_forward(page)
    with named_failures("the order with resolved comments shown"):
        _show_resolved_keeps_comments_newest_first(page)
    with named_failures("saving with resolved comments shown"):
        _show_resolved_stays_ticked_after_saving_a_comment(page)


def _keep_editing(page: Page) -> None:
    _visible(
        page.locator("#app-modal").get_by_role("button", name="Keep editing")
    ).click()


def _escape_closes_an_empty_box_and_then_the_preview(page: Page) -> None:
    _start_comment(page, "the main point first")

    page.keyboard.press("Escape")
    expect(_box(page), "comment box").to_be_hidden()
    expect(page.locator("#app-modal"), "preview").to_be_visible()

    page.keyboard.press("Escape")
    expect(page.locator("#app-modal"), "preview").to_be_hidden()


def _closing_asks_before_dropping_a_started_comment(page: Page) -> None:
    """Leaves the started comment in the box."""
    _preview(page, "Letters")
    _start_comment(page, "the main point first")
    page.keyboard.type("Half written")

    page.keyboard.press("Escape")

    _keep_editing(page)
    expect(
        _box(page).get_by_role("textbox", name="Comment"), "started comment"
    ).to_have_value("Half written")


def _next_asks_before_dropping_a_started_comment(page: Page, letters: Topic) -> None:
    """Starts with a comment typed on "Letters" and not sent."""
    guard = page.get_by_role("alertdialog", name="Discard your comment?")
    next_link = page.locator("#app-modal").get_by_role("link", name="Next")

    next_link.click()
    guard.get_by_role("button", name="Keep editing").click()
    expect(
        _box(page).get_by_role("textbox", name="Comment"), "started comment"
    ).to_have_value("Half written")

    next_link.click()
    guard.get_by_role("button", name="Discard").click()
    expect(
        page.get_by_role("dialog", name=re.compile("After")), "next preview"
    ).to_be_visible()
    assert not ContentComment.objects.filter(object_id=letters.pk).exists(), (
        "the discarded comment was saved"
    )
    _close_preview(page)


def _a_cancelled_comment_or_reply_leaves_nothing_to_discard(page: Page) -> None:
    _preview(page, "Reply")
    card = page.get_by_test_id("content-comment")

    def close_and_reopen() -> None:
        _close_preview(page)
        _preview(page, "Reply")

    _start_comment(page, "the main point first")
    page.keyboard.type("Half written")
    _box(page).get_by_role("button", name="Cancel").click()
    close_and_reopen()

    card.get_by_role("button", name="Reply").click()
    page.keyboard.type("Half written")
    card.get_by_role("button", name="Cancel").click()
    close_and_reopen()

    _start_comment(page, "the main point first")
    _submit(page)
    expect(
        _box(page).get_by_role("textbox", name="Comment"), "refused empty comment"
    ).to_have_attribute("aria-invalid", "true")
    _box(page).get_by_role("button", name="Cancel").click()
    _close_preview(page)


def _comments_reordered_on_opening_leave_nothing_to_discard(page: Page) -> None:
    """Putting the cards in the order of their text used to read as an edit, so
    closing asked to discard changes after the comment box was merely opened."""
    _preview(page, "Reorder")
    expect(
        page.get_by_test_id("content-comment"), "order of the cards"
    ).to_contain_text(["Say the main point first", "In a letter"])

    _start_comment(page, "the main point first")
    _box(page).get_by_role("button", name="Cancel").click()
    _close_preview(page)


def _closing_asks_before_dropping_a_refused_reply(page: Page) -> None:
    """Ends with the reply unsent."""
    _preview(page, "Reply")
    card = page.get_by_test_id("content-comment")
    card.get_by_role("button", name="Reply").click()
    reply = card.get_by_role("textbox", name="Reply")
    # Set from script, so the browser's own length limit does not apply.
    reply.evaluate("(field, text) => { field.value = text; }", "a" * 4001)
    card.locator("[data-reply-box] button[type=submit]").click()
    expect(reply, "refused reply").to_have_attribute("aria-invalid", "true")

    page.keyboard.press("Escape")

    _keep_editing(page)
    expect(reply, "refused reply").to_have_value("a" * 4001)


def test_closing_the_preview_asks_only_while_something_is_unsent(
    open_preview: Callable[[str], Page], course: Course
) -> None:
    letters = Topic.objects.get(title="Letters")
    topics = _add_topics(course, {"Reply": CONTENT, "Reorder": CONTENT})
    ContentCommentFactory(course=course, anchor=topics["Reply"])
    # The list arrives newest first, so opening has to swap these two.
    for quote in ("Say the main point first", "In a letter"):
        ContentCommentFactory(
            course=course, anchor=topics["Reorder"], quote=quote, text=quote
        )
    page = open_preview("Letters")

    with named_failures("Escape with an empty box"):
        _escape_closes_an_empty_box_and_then_the_preview(page)
    with named_failures("closing on a started comment"):
        _closing_asks_before_dropping_a_started_comment(page)
    with named_failures("Next on a started comment"):
        _next_asks_before_dropping_a_started_comment(page, letters)
    with named_failures("closing after cancelling"):
        _a_cancelled_comment_or_reply_leaves_nothing_to_discard(page)
    with named_failures("closing after the cards are reordered"):
        _comments_reordered_on_opening_leave_nothing_to_discard(page)
    with named_failures("closing on a refused reply"):
        _closing_asks_before_dropping_a_refused_reply(page)


def _quick_view_trigger(page: Page, comment_text: str) -> Locator:
    """The link in the comments list that opens the quick view of the comment
    reading `comment_text`."""
    return _visible(
        page.locator(
            "div:has(> a[aria-controls='quick-view'])", has_text=comment_text
        ).locator("a[aria-controls='quick-view']")
    )


def _preview_from_the_content_tab(page: Page, content_url: str) -> Locator:
    """Loads the Content tab, opens "Chapter One" and returns the count of open
    comments on its topic."""
    page.goto(content_url)
    _visible(page.get_by_role("button", name="Chapter One", exact=True)).first.click()
    return _visible(page.get_by_test_id("open-comments"))


def _resolving_and_reopening_move_the_comment_and_the_badge(
    page: Page, list_url: str, content_url: str, educator: User
) -> None:
    """Ends on the list, with a refused note cleared from the quick view."""
    drawer = page.locator("#quick-view")
    status = drawer.locator("dt:text-is('Status') + dd")
    row = page.locator("tr", has_text="Needs a clearer title.")

    with no_console_errors(page):
        page.goto(list_url)
        assert_canvas_holds_only_boxes(page)
        _quick_view_trigger(page, "Needs a clearer title.").click()
        expect(status, "status in the quick view").to_have_text("Open")
        drawer.get_by_role("textbox").fill("Retitled in the new draft.")
        drawer.get_by_role("button", name="Resolve").click()
        expect(status, "status after resolving").to_have_text("Resolved")
        expect(row, "resolved comment in the open list").to_have_count(0)
        expect(
            page.locator("tr", has_text="Second thoughts."), "other comment"
        ).to_have_count(1)

        badge = _preview_from_the_content_tab(page, content_url)
        expect(badge, "badge after resolving").to_have_attribute(
            "title", "1 open comment"
        )

        _preview(page, "Letters")
        expect(
            page.get_by_text("Needs a clearer title."), "resolved comment"
        ).to_be_hidden()
        page.get_by_role("checkbox", name="Show resolved (1)").check()
        resolved = page.locator("[data-comment-resolved]")
        expect(resolved, "resolved comment").to_contain_text("Needs a clearer title.")
        expect(resolved, "resolve note").to_contain_text("Retitled in the new draft.")
        expect(
            resolved.locator("[data-reply-box]"), "reply box when resolved"
        ).to_have_count(0)

        page.goto(f"{list_url}?content_comments-status=resolved")
        _quick_view_trigger(page, "Needs a clearer title.").click()
        drawer.get_by_role("button", name="Reopen").click()
        expect(status, "status after reopening").to_have_text("Open")
        expect(row, "reopened comment in the resolved list").to_have_count(0)

        page.goto(list_url)
        expect(row, "reopened comment in the open list").to_have_count(1)
        badge = _preview_from_the_content_tab(page, content_url)
        expect(badge, "badge after reopening").to_have_attribute(
            "title", "2 open comments"
        )

    # Outside the console check: the browser logs the refusal's 422 as an error.
    page.goto(list_url)
    _quick_view_trigger(page, "Second thoughts.").click()
    expect(status, "status in the quick view").to_have_text("Open")
    resolve_comment(
        comment=ContentComment.objects.get(text="Second thoughts."),
        note="Handled elsewhere.",
        changed_by=educator,
    )
    drawer.get_by_role("textbox").fill("My note.")
    drawer.get_by_role("button", name="Resolve").click()
    expect(drawer, "refusal").to_contain_text(
        "Someone else has already resolved this comment."
    )
    expect(status, "status after the refusal").to_have_text("Resolved")
    expect(drawer.get_by_role("textbox"), "refused note").to_have_value("My note.")
    drawer.get_by_role("textbox").fill("")


def _open_preview_shows_the_comment_beside_its_text(
    page: Page, list_url: str, course: Course, topic: Topic
) -> None:
    """The commented text is below the fold, the comment is resolved and tall
    comments on the whole page crowd the column, so it is out of view unless
    the preview opens at it. A tall one used to open with its top hidden under
    the sticky "Comments" heading."""
    resolved = ContentCommentFactory(
        course=course,
        anchor=topic,
        text="Say why as well.",
        quote="In a letter, put the main point first as well.",
        status=ContentComment.Status.RESOLVED,
    )
    ContentCommentStatusChangeFactory(comment=resolved, note="Done.")
    for _ in range(3):
        ContentCommentFactory(
            course=course, anchor=topic, text="A long thought.\n" * 40
        )
    resolved_url = f"{list_url}?content_comments-status=resolved"
    card = page.locator("[data-comment]", has_text="Say why as well.")
    drawer = page.locator("#quick-view")
    viewport_before = page.viewport_size
    assert viewport_before is not None

    def follow_open_preview() -> None:
        page.goto(resolved_url)
        _quick_view_trigger(page, "Say why as well.").click()
        drawer.get_by_role("link", name="Open preview").click()
        expect(page).to_have_url(re.compile(r"/__tabs/content\?linked_comment="))
        expect(page.locator("[data-comment-list][data-placed]")).to_be_attached()

    with no_console_errors(page):
        for viewport in QA_VIEWPORTS:
            page.set_viewport_size(viewport)
            follow_open_preview()
            at = f"at {viewport['width']}px"
            expect(card, f"linked comment {at}").to_be_in_viewport()
            expect(card, f"linked comment {at}").to_be_focused()
            expect(card, f"linked comment {at}").to_have_attribute("data-active", "")
            expect(
                page.get_by_role("checkbox", name="Show resolved (1)"),
                f"Show resolved {at}",
            ).to_be_checked()
            assert card.evaluate(GAP_BELOW_HEADING) >= -1, (
                f"short comment under the heading {at}"
            )
            if viewport["width"] >= 1024:
                assert card.evaluate(OFFSET_FROM_HIGHLIGHT) < 40, (
                    f"comment away from its text {at}"
                )
        assert page.evaluate(HIGHLIGHTS, "content-comment-active") == [
            ["", "In a letter, put the main point first as well."]
        ], "highlighted text of the linked comment"

        resolved.text = "Say why as well.\n" * 40
        resolved.save()
        for viewport in (*QA_VIEWPORTS, {"width": 1280, "height": 640}):
            page.set_viewport_size(viewport)
            follow_open_preview()
            expect(card, f"tall comment at {viewport['width']}px").to_be_focused()
            # Waits for the scroll: the card's top ends just under the heading.
            page.wait_for_function(
                f"""() => {{
                    const card = document.querySelector("[data-comment-linked]");
                    const gap = ({GAP_BELOW_HEADING})(card);
                    return gap >= -1 && gap < 20;
                }}""",
                timeout=5000,
            )

        page.keyboard.press("Escape")
        expect(page.locator("#app-modal"), "preview").to_be_hidden()
        page.go_back()
        expect(page, "back from the preview").to_have_url(resolved_url)

    page.set_viewport_size(viewport_before)


def _leaving_a_quick_view_with_an_unsent_note_asks_first(
    page: Page, list_url: str, course: Course, topic: Topic
) -> None:
    ContentCommentFactory(course=course, anchor=topic, text="About to be left.")
    page.goto(list_url)
    _quick_view_trigger(page, "About to be left.").click()
    drawer = page.locator("#quick-view")
    drawer.get_by_role("textbox").click()
    page.keyboard.type("Half a note")
    asked: list[str] = []

    def stay(dialog: Dialog) -> None:
        asked.append(dialog.type)
        dialog.dismiss()

    page.on("dialog", stay)
    with page.expect_event("dialog"):
        drawer.get_by_role("link", name="Open preview").click(no_wait_after=True)

    expect(drawer.get_by_role("textbox"), "unsent note").to_have_value("Half a note")
    assert asked == ["beforeunload"], f"dialogs raised: {asked}"
    expect(page, "address after staying").to_have_url(list_url)
    page.remove_listener("dialog", stay)
    drawer.get_by_role("textbox").fill("")
    page.keyboard.press("Escape")
    expect(drawer, "quick view").to_be_hidden()


def _closing_a_quick_view_asks_only_while_a_note_is_unsent(
    page: Page, list_url: str, course: Course, topic: Topic, educator: User
) -> None:
    """Ends on the discard prompt."""
    comment = ContentCommentFactory(
        course=course, anchor=topic, text="About to be closed."
    )
    page.goto(list_url)
    _quick_view_trigger(page, "About to be closed.").click()
    drawer = page.locator("#quick-view")
    prompt = drawer.locator("[data-discard-prompt]")
    box = drawer.get_by_role("textbox")

    box.click()
    page.keyboard.type("Fixed in the new draft.")
    drawer.get_by_role("button", name="Resolve").click()
    expect(
        drawer.get_by_role("button", name="Reopen"), "resolved comment"
    ).to_be_visible()
    expect(box, "sent note").to_have_value("")
    page.keyboard.press("Escape")
    expect(prompt, "discard prompt after sending").to_be_hidden()
    expect(drawer, "quick view").to_be_hidden()

    page.goto(f"{list_url}?content_comments-status=resolved")
    _quick_view_trigger(page, "About to be closed.").click()
    box.click()
    page.keyboard.type("Not quite right.")
    reopen_comment(comment=comment, changed_by=educator, note="")
    drawer.get_by_role("button", name="Reopen").click()
    expect(drawer, "refusal").to_contain_text(
        "Someone else has already reopened this comment."
    )
    page.keyboard.press("Escape")
    expect(prompt, "discard prompt on a refused note").to_be_visible()


def test_a_content_maintainer_resolves_reopens_and_follows_a_comment(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    course: Course,
    educator_user: AbstractBaseUser,
) -> None:
    educator = cast(User, educator_user)
    assign_site_role(educator, "content_maintainer")
    letters = Topic.objects.get(title="Letters")
    linked = _add_topics(course, {"Linked": CONTENT})["Linked"]
    for text in ("Needs a clearer title.", "Second thoughts."):
        ContentCommentFactory(course=course, anchor=letters, text=text)
    page = educator_logged_in_page
    page.set_viewport_size({"width": 1400, "height": 900})
    list_url = interface_url(live_server, "org-a", "content-comments")
    content_url = interface_url(
        live_server, "org-a", f"courses/{course.pk}/__tabs/content"
    )

    with named_failures("resolving and reopening"):
        _resolving_and_reopening_move_the_comment_and_the_badge(
            page, list_url, content_url, educator
        )
    with named_failures("following Open preview"):
        _open_preview_shows_the_comment_beside_its_text(page, list_url, course, linked)
    with named_failures("leaving with an unsent note"):
        _leaving_a_quick_view_with_an_unsent_note_asks_first(
            page, list_url, course, letters
        )
    with named_failures("closing a quick view"):
        _closing_a_quick_view_asks_only_while_a_note_is_unsent(
            page, list_url, course, letters, educator
        )

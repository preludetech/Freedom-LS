"""Browser flows for a learner browsing a course and its content.

The Django test client coverage of the course detail page, the outline's
statuses and the part rows' announced text lives in ``views/test_course_detail.py``.
What only a browser shows is covered here: card hit areas, the outline's
expand state and mobile sheet, flashcard and spotlight behaviour, and layout at
real widths.
"""

from __future__ import annotations

import io
import re
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import (
    Browser,
    FloatRect,
    Locator,
    Page,
    Request,
    Route,
    ViewportSize,
    expect,
)
from pytest_django.live_server_helper import LiveServer

from django.apps import apps
from django.contrib.sites.models import Site
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.content_engine.factories import (
    ArticleFactory,
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    CourseReferencePartFactory,
    FileFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, File, PriceKind
from freedom_ls.deadlines.factories import CourseDeadlineConfigFactory
from freedom_ls.deadlines.models import AfterAccessEnded
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.learner_interface.templatetags.course_storage_keys import (
    course_part_storage_key,
)
from freedom_ls.learner_interface.tests.helpers import (
    form_attempt,
    set_due_date,
    topic_completion,
)
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.site_aware_models.factories import SiteTimeZoneConfigFactory
from freedom_ls.tests.app_guards import app_not_installed
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
    contrast_ratio,
)

# The application path exists only when course_applications is installed.
course_applications_installed = not app_not_installed("freedom_ls.course_applications")

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

# Long enough that it cannot fit a 375px phone's outline, so the row has to
# truncate rather than widen the page.
LONG_TOPIC_TITLE = (
    "Understanding Advanced Assessment Design and Rubric Calibration in Practice"
)
LONG_COURSE_TITLE = "Beta Course With A Rather Long Title To Force Wrapping"
QUESTION = "Which status code for a failed write?"
PICTURE_TITLE = "Lone tree at dawn"
BEEP_MP3 = Path(__file__).parent / "fixtures" / "beep.mp3"
# Outlasts every step that expects a speak button to still be playing, so a
# slow run never sees the clip end on its own between a press and its check.
TONE_MP3 = Path(__file__).parent / "fixtures" / "tone_30s.mp3"
AUDIO_A_LABEL = "Alpha"
AUDIO_B_LABEL = "Bravo"
AUDIO_LONG_LABEL = "Good morning, how are you today?"
AUDIO_LONG_RESPELLING = "GUD MOR-ning HOW AR YOO tuh-DAY"
REVEAL_A_LABEL = "November"
REVEAL_B_LABEL = "Oscar"
PLAIN_AUDIO_LABEL = "Papa"
FRONT_AUDIO_LABEL = "Quebec"
BACK_AUDIO_LABEL = "Romeo"
FLASHCARD_PROMPT = "Which word stands for Q?"

# A five-column table and a fenced code block: between them they set a
# min-content width several times a phone's viewport.
WIDE_ANSWER = """
| Code | Meaning | Client should | Retryable | Notes |
| --- | --- | --- | --- | --- |
| `400` | Malformed request | Fix the payload | No | Syntax only |
| `409` | Conflicts with current state | Re-read, then retry | Yes | Optimistic locking |
| `422` | Well-formed but semantically invalid | Fix the values | No | Validation errors |

```json
{"errors": {"email": ["Enter a valid email address."], "role": ["Unknown role."]}}
```
"""

COURSE_GRID = """
<c-grid>
<c-course-card path="../courses/browse/course.md"></c-course-card>
<c-course-card path="../courses/long/course.md" variant="compact"></c-course-card>
</c-grid>
"""


def _box(locator: Locator) -> FloatRect:
    box = locator.bounding_box()
    assert box is not None
    return box


def _computed(locator: Locator, prop: str) -> str:
    style: str = locator.evaluate(f"el => getComputedStyle(el).{prop}")
    return style


def _card_of(link: Locator) -> Locator:
    return link.locator(
        "xpath=ancestor::*[self::article or contains(@class, 'surface')][1]"
    )


def _click_card_corner(card: Locator) -> None:
    """Click the card near its bottom-right corner, away from its title link."""
    box = _box(card)
    card.click(position={"x": box["width"] - 6, "y": box["height"] - 6})


def _assert_link_sits_inside_card(link: Locator) -> None:
    link_box = _box(link)
    card_box = _box(_card_of(link))
    assert link_box["x"] >= card_box["x"]
    assert link_box["y"] >= card_box["y"]
    assert link_box["x"] + link_box["width"] <= card_box["x"] + card_box["width"]
    assert link_box["y"] + link_box["height"] <= card_box["y"] + card_box["height"]


def _item_url(live_server: object, course: Course, index: int) -> str:
    return str(
        reverse_url(
            live_server,
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": index},
        )
    )


def _detail_url(live_server: object, course: Course) -> str:
    return str(
        reverse_url(
            live_server,
            "learner_interface:course_detail",
            kwargs={"course_slug": course.slug},
        )
    )


def _outline_row(outline: Locator, title: str) -> Locator:
    return outline.get_by_role("listitem").filter(has_text=title)


def _flashcard(size: str = "") -> str:
    attrs = f' size="{size}"' if size else ""
    return (
        f"<c-flashcard{attrs}>\n"
        f'<c-slot name="front">\n\n{QUESTION}\n\n</c-slot>\n'
        f'<c-slot name="back">\n{WIDE_ANSWER}\n</c-slot>\n'
        "</c-flashcard>"
    )


def _logo_upload() -> SimpleUploadedFile:
    buf = io.BytesIO()
    Image.new("RGB", (200, 100)).save(buf, format="PNG")
    return SimpleUploadedFile("logo.png", buf.getvalue(), content_type="image/png")


def _audio_widgets_course(user: User) -> Course:
    """A course with a topic of two c-audio-reveal widgets and a c-audio, then a
    topic of a flashcard playing audio on both faces."""
    course: Course = CourseFactory(
        title="Audio Widgets Course",
        slug="audio-widgets-course",
        file_path="courses/audio-widgets/course.md",
        access_config={"access_type": "free"},
    )
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    for name in ("november", "oscar", "papa", "quebec", "romeo"):
        FileFactory(
            file_path=f"audio/{name}.mp3",
            file=SimpleUploadedFile(
                f"{name}.mp3", BEEP_MP3.read_bytes(), content_type="audio/mpeg"
            ),
            file_type=File.FileType.AUDIO,
            mime_type="audio/mpeg",
        )
    content = (
        f'<c-audio-reveal src="audio/november.mp3" label="{REVEAL_A_LABEL}" '
        'respelling="no-VEM-ber" symbol="N"></c-audio-reveal>\n\n'
        f'<c-audio-reveal src="audio/oscar.mp3" label="{REVEAL_B_LABEL}" '
        'respelling="OS-kar" symbol="O"></c-audio-reveal>\n\n'
        f'<c-audio src="audio/papa.mp3" label="{PLAIN_AUDIO_LABEL}"></c-audio>'
    )
    topic = TopicFactory(title="Audio Widgets", slug="audio-widgets", content=content)
    ContentCollectionItemFactory(collection_object=course, child_object=topic, order=0)
    flashcard = (
        "<c-flashcard>\n"
        '<c-slot name="front">\n\n'
        f"{FLASHCARD_PROMPT}\n\n"
        "[Pronunciation guide](#pronunciation-guide)\n\n"
        f'<c-audio src="audio/quebec.mp3" label="{FRONT_AUDIO_LABEL}"></c-audio>\n\n'
        "</c-slot>\n"
        '<c-slot name="back">\n\n'
        f'<c-audio src="audio/romeo.mp3" label="{BACK_AUDIO_LABEL}" '
        'respelling="ROW-me-oh"></c-audio>\n\n'
        "</c-slot>\n"
        "</c-flashcard>"
    )
    flashcard_topic = TopicFactory(
        title="Audio Flashcard", slug="audio-flashcard", content=flashcard
    )
    ContentCollectionItemFactory(
        collection_object=course, child_object=flashcard_topic, order=1
    )
    # Items open in order, so finishing the first unlocks the flashcard topic.
    topic_completion(course, user, topic, complete_time=timezone.now())
    return course


def _browse_course(user: User) -> Course:
    """The course the flow browses.

    Its first item is a topic gridding two course cards; the second is a part
    holding a standard flashcard, a wide flashcard, a picture and two audio
    widgets; the last is a topic with a title too long for a phone's outline.
    It is discounted, so its detail page carries the widest compact price.
    """
    CourseFactory(
        title=LONG_COURSE_TITLE,
        slug="long-course",
        file_path="courses/long/course.md",
        access_config={"access_type": "free"},
    )
    course: Course = CourseFactory(
        title="Browse Course",
        slug="browse-course",
        file_path="courses/browse/course.md",
        description="A course description long enough to wrap on a phone screen.",
        access_config={"access_type": "free"},
        price_kind=PriceKind.DISCOUNTED,
        price_amount=Decimal("1499.00"),
        price_sale_amount=Decimal("999.00"),
        price_currency="ZAR",
    )
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    FileFactory(file_path="images/pic.svg")
    for name in ("alpha", "bravo"):
        FileFactory(
            file_path=f"audio/{name}.mp3",
            file=SimpleUploadedFile(
                f"{name}.mp3", TONE_MP3.read_bytes(), content_type="audio/mpeg"
            ),
            file_type=File.FileType.AUDIO,
            mime_type="audio/mpeg",
        )
    audio = (
        f'<c-audio src="audio/alpha.mp3" label="{AUDIO_A_LABEL}"></c-audio>\n\n'
        f'<c-audio src="audio/bravo.mp3" label="{AUDIO_B_LABEL}" '
        'respelling="BRAH VOH"></c-audio>\n\n'
        '<c-grid columns="2">\n\n'
        f'<c-audio src="audio/bravo.mp3" label="{AUDIO_LONG_LABEL}" '
        f'respelling="{AUDIO_LONG_RESPELLING}"></c-audio>\n\n'
        "</c-grid>"
    )
    filler = "\n\n".join(
        f"Filler paragraph {i}. " + ("lorem ipsum dolor sit amet " * 30)
        for i in range(15)
    )
    picture = (
        f'<c-picture src="images/pic.svg" alt="A demo image" title="{PICTURE_TITLE}" '
        f'description="{"This is a very long spotlight description. " * 60}">'
        "</c-picture>"
    )
    part = CoursePartFactory(title="Chapter One", slug="chapter-one")
    topics = [
        TopicFactory(
            title="Course Grid",
            slug="course-grid",
            file_path="topics/grid.md",
            content=COURSE_GRID,
        ),
        TopicFactory(
            title="Flashcard Topic", slug="flashcard-topic", content=_flashcard()
        ),
        TopicFactory(
            title="Wide Flashcard Topic",
            slug="wide-flashcard-topic",
            content=_flashcard("wide"),
        ),
        TopicFactory(
            title="Picture Topic",
            slug="picture-topic",
            content=f"{picture}\n\n{filler}",
        ),
        TopicFactory(title="Audio Topic", slug="audio-topic", content=audio),
        TopicFactory(title=LONG_TOPIC_TITLE, slug="long-title-topic", content="x"),
    ]
    ContentCollectionItemFactory(
        collection_object=course, child_object=topics[0], order=0
    )
    ContentCollectionItemFactory(collection_object=course, child_object=part, order=1)
    for order, topic in enumerate(topics[1:5]):
        ContentCollectionItemFactory(
            collection_object=part, child_object=topic, order=order
        )
    ContentCollectionItemFactory(
        collection_object=course, child_object=topics[5], order=2
    )
    set_due_date(course, topics[5], due_date=date(2000, 1, 1))
    # Still open long after its due date, so its page names when it closes.
    CourseDeadlineConfigFactory(
        course=course, close_items="on", grace_window=timedelta(days=365 * 100)
    )
    # Items open in order, so finishing the earlier ones unlocks every page.
    for topic in topics[:5]:
        topic_completion(course, user, topic, complete_time=timezone.now())
    return course


def _assert_a_date_only_due_date_reads_as_its_calendar_date(
    browser: Browser, live_server: LiveServer, user: User, url: str
) -> None:
    """A date-only deadline is a calendar date, never converted to the browser's zone."""
    zone_config = SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    abroad = browser.new_context(timezone_id="America/New_York", locale="en-US")
    try:
        page = abroad.new_page()
        sign_in(page, live_server, user)
        due = page.get_by_test_id("outline-deadline").locator(
            '[data-testid="deadline-label"]:not([data-closes]) time'
        )

        page.goto(url)
        expect(due, "date in another zone").to_have_text("1 Jan 2000")

        zone_config.show_time_zone_to_learners = True
        zone_config.save()
        page.reload()
        expect(due, "date with the time zone shown").to_have_text("1 Jan 2000")
    finally:
        abroad.close()


def _assert_the_sign_up_price_and_tax_note_stay_in_the_panel(
    page: Page, live_server: LiveServer
) -> None:
    """At 1024px the panel is at its narrowest beside the content column."""
    unregistered: Course = CourseFactory(
        title="Priced Course",
        slug="priced-course",
        file_path="courses/priced/course.md",
        price_kind=PriceKind.DISCOUNTED,
        price_amount=Decimal("1499.00"),
        price_sale_amount=Decimal("999.00"),
        price_currency="ZAR",
        price_tax_note="incl. VAT",
    )
    page.set_viewport_size({"width": 1024, "height": 768})
    page.goto(_detail_url(live_server, unregistered))
    panel = page.get_by_role("complementary")
    price = panel.get_by_test_id("course-price")
    expect(price).to_contain_text("incl. VAT")
    panel_box = _box(panel)
    price_box = _box(price)
    assert price_box["x"] + price_box["width"] <= panel_box["x"] + panel_box["width"]


def test_learner_browses_a_course(
    live_server: LiveServer,
    browser: Browser,
    logged_in_page: Page,
    logged_in_user: User,
) -> None:
    """A learner browses a course and its content.

    - A course card opens its course from anywhere on the card.
    - The outline's part opens, closes and stays open across pages.
    - Flashcards keep wide answers in a phone-width card and flip on prose.
    - A picture's spotlight locks the background scroll when open.
    - Speak buttons load on press, play one at a time and describe themselves.
    - Back closes the mobile outline sheet without leaving the page.
    - Layout holds at every QA viewport, and the price strip stacks on phones.
    - The sign-up panel holds a discounted price and its tax note at 1024px.
    - A missed-deadline outline row keeps its title visible at 1920px.
    - A speak button whose audio fails shows an error line and retries on the next press.
    - A date-only due date reads as its calendar date in another browser time zone.
    """
    page = logged_in_page
    course = _browse_course(logged_in_user)
    grid_url = _item_url(live_server, course, 1)
    flashcard_url = _item_url(live_server, course, 2)
    wide_flashcard_url = _item_url(live_server, course, 3)
    picture_url = _item_url(live_server, course, 4)
    audio_url = _item_url(live_server, course, 5)

    # A course card opens its course from anywhere on the card, not only the title.
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(grid_url)
    card = _card_of(page.get_by_role("link", name="Browse Course").last)
    _click_card_corner(card)
    expect(page).to_have_url(_detail_url(live_server, course))

    # The outline's part opens and closes, and stays open across pages.
    page.goto(grid_url)
    outline = page.get_by_role("navigation", name="Course outline")
    toggle = outline.get_by_role("button", name="Chapter One")
    flashcard_row = outline.get_by_text("Flashcard Topic", exact=True)
    expect(flashcard_row).to_be_hidden()
    toggle.click()
    expect(flashcard_row).to_be_visible()
    toggle.click()
    expect(flashcard_row).to_be_hidden()
    toggle.click()
    storage_key = course_part_storage_key(course.slug, 2)
    assert page.evaluate("(key) => localStorage.getItem(key)", storage_key) == "true"
    page.goto(flashcard_url)
    expect(
        page.get_by_role("navigation", name="Course outline").get_by_text(
            "Flashcard Topic", exact=True
        )
    ).to_be_visible()

    # A flashcard keeps wide answers inside a phone-width card, scrolls a table
    # instead of clipping it, and flips when its prose is clicked.
    page.set_viewport_size({"width": 375, "height": 812})
    for url in (flashcard_url, wide_flashcard_url):
        page.goto(url)
        face = page.locator(".flashcard-back")
        expect(face).to_be_attached()
        # offsetWidth, not the bounding box: the resting face is rotated in 3-D
        # and its projected box is not its layout width.
        assert face.evaluate("el => el.offsetWidth") <= 375
        assert_no_horizontal_overflow(page)
    page.goto(flashcard_url)
    back = page.locator(".flashcard-back")
    # The faces pass pointer events through to the flip trigger beneath them, so
    # a raw mouse click, not Locator.click, which would read that as obscured.
    page.mouse.click(_box(back)["x"] + 12, _box(back)["y"] + 12)
    table = page.locator(".flashcard-back table")
    metrics = table.evaluate("el => ({scroll: el.scrollWidth, client: el.clientWidth})")
    assert metrics["scroll"] > metrics["client"]
    table.evaluate("el => el.scrollLeft = 200")
    assert table.evaluate("el => el.scrollLeft") > 0
    page.goto(flashcard_url)
    trigger = page.get_by_role("button", name="Flip card")
    expect(trigger).to_have_attribute("aria-pressed", "false")
    prose = _box(page.get_by_text(QUESTION))
    page.mouse.click(prose["x"] + prose["width"] / 2, prose["y"] + prose["height"] / 2)
    expect(trigger).to_have_attribute("aria-pressed", "true")

    # A picture's closed spotlight leaves the page clickable; open, it locks the
    # background scroll and keeps a long description's heading reachable.
    page.set_viewport_size({"width": 1024, "height": 600})
    page.goto(picture_url)
    spotlight = page.get_by_role("dialog", name=PICTURE_TITLE)
    expect(spotlight).to_be_hidden()
    # A real wheel gesture scrolls the page when nothing is locked. A scripted
    # scrollTo is no proxy: overflow:hidden blocks gestures, not scripts.
    page.mouse.move(512, 300)
    page.mouse.wheel(0, 600)
    page.wait_for_function("window.scrollY > 0")
    page.evaluate("window.scrollTo(0, 0)")
    page.get_by_role("button", name="Expand").click()
    expect(spotlight).to_be_visible()
    page.mouse.move(512, 300)
    page.mouse.wheel(0, 600)
    page.evaluate(
        "new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
    )
    assert page.evaluate("window.scrollY") == 0
    page.keyboard.press("Escape")
    expect(spotlight).to_be_hidden()
    page.set_viewport_size({"width": 375, "height": 360})
    page.get_by_role("button", name="Expand").click()
    heading = page.get_by_role("heading", name=PICTURE_TITLE)
    expect(heading).to_be_visible()
    assert _box(heading)["y"] >= 0

    # A speak button loads nothing until pressed, plays on one press and stops
    # on the next.
    requested: list[str] = []
    page.on("request", lambda request: requested.append(request.url))
    page.goto(audio_url)
    button_a = page.get_by_role("button", name=f"Play pronunciation of {AUDIO_A_LABEL}")
    expect(button_a).to_have_attribute("aria-pressed", "false")
    assert not [
        url for url in requested if "/content/audio/" in url or "/media/" in url
    ]
    button_a.click()
    expect(button_a).to_have_attribute("aria-pressed", "true")
    button_b = page.get_by_role("button", name=f"Play pronunciation of {AUDIO_B_LABEL}")
    button_b.click()
    expect(button_a).to_have_attribute("aria-pressed", "false")
    expect(button_b).to_have_attribute("aria-pressed", "true")

    # The playing word's card and button stand out from an idle one.
    card_a = button_a.locator("xpath=..")
    card_b = button_b.locator("xpath=..")
    page.mouse.move(0, 0)
    assert _computed(card_b, "borderColor") != _computed(card_a, "borderColor")
    assert _computed(button_b, "backgroundColor") != _computed(
        button_a, "backgroundColor"
    )
    expect(button_b.locator("[data-icon='audio_playing']")).to_be_visible()
    expect(button_a.locator("[data-icon='audio_play']")).to_be_visible()
    button_b.click()
    expect(button_b).to_have_attribute("aria-pressed", "false")

    # Enter plays and Space stops, and the button keeps focus.
    button_a.focus()
    page.keyboard.press("Enter")
    expect(button_a).to_have_attribute("aria-pressed", "true")
    expect(button_a).to_be_focused()
    page.keyboard.press("Space")
    expect(button_a).to_have_attribute("aria-pressed", "false")
    expect(button_a).to_be_focused()

    # Pressing the same word again replays the loaded file without fetching it
    # through the redirect a second time.
    redirects_before = [url for url in requested if "/content/audio/" in url]
    page.keyboard.press("Enter")
    expect(button_a).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Space")
    expect(button_a).to_have_attribute("aria-pressed", "false")
    assert [url for url in requested if "/content/audio/" in url] == redirects_before

    # Two widgets on one file each describe their button with their own
    # respelling.
    expect(button_b).to_have_accessible_description("BRAH VOH")
    expect(
        page.get_by_role("button", name=f"Play pronunciation of {AUDIO_LONG_LABEL}")
    ).to_have_accessible_description(AUDIO_LONG_RESPELLING)
    expect(button_a).not_to_have_attribute("aria-describedby", re.compile(r".*"))

    # Back closes the mobile outline sheet without leaving the page.
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(grid_url)
    sheet = page.get_by_role("dialog", name="Course outline")
    sheet_toggle = page.get_by_role("button", name="Open course outline")
    expect(sheet).to_be_hidden()
    sheet_toggle.click()
    expect(sheet).to_be_visible()
    page.go_back()
    expect(sheet).to_be_hidden()
    expect(sheet_toggle).to_have_attribute("aria-expanded", "false")
    expect(page).to_have_url(grid_url)

    # Layout at every width.
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)

        page.goto(audio_url)
        assert_no_horizontal_overflow(page)

        page.goto(grid_url)
        for title in ("Browse Course", "Beta Course With"):
            link = page.get_by_role("link", name=title).last
            expect(link).to_be_visible()
            link.focus()
            expect(link).to_be_focused()
            _assert_link_sits_inside_card(link)
        assert_no_horizontal_overflow(page)

        page.goto(_detail_url(live_server, course))
        stat = page.get_by_test_id("price-stat")
        expect(stat).to_be_visible()
        stat_box = _box(stat)
        price_box = _box(stat.get_by_test_id("course-price"))
        assert price_box["x"] + price_box["width"] <= stat_box["x"] + stat_box["width"]
        assert_no_horizontal_overflow(page)

        if viewport["width"] == 375:
            title_span = page.get_by_role("navigation", name="Course outline").locator(
                "span.truncate", has_text=LONG_TOPIC_TITLE
            )
            expect(title_span).to_have_count(1)
            # The row fits because the title is clipped, not because it fit.
            assert title_span.evaluate("el => el.scrollWidth > el.clientWidth")

            page.goto(grid_url)
            page.get_by_role("button", name="Open course outline").click()
            sheet = page.get_by_role("dialog", name="Course outline")
            expect(sheet).to_have_css("transform", "none")
            row = sheet.locator("li").filter(has_text=LONG_TOPIC_TITLE).last
            row_title = row.locator("span.truncate")
            assert row_title.evaluate("el => el.scrollWidth > el.clientWidth")
            date_element = row.locator("time")
            expect(date_element).to_have_text(re.compile(r"^(Jan 1, 2000|1 Jan 2000)$"))
            date_box = _box(date_element)
            sheet_box = _box(sheet)
            assert date_box["x"] >= sheet_box["x"]
            assert (
                date_box["x"] + date_box["width"] <= sheet_box["x"] + sheet_box["width"]
            )
            assert _box(row)["height"] < 2 * date_box["height"] + 16

        page.goto(_item_url(live_server, course, 6))
        title_box = _box(page.locator("#page-title"))
        deadline_box = _box(page.get_by_test_id("player-item-deadline"))
        # The close date sits above the title, left-aligned, at every width.
        assert deadline_box["y"] + deadline_box["height"] <= title_box["y"]
        assert abs(deadline_box["x"] - title_box["x"]) < 2
        assert_no_horizontal_overflow(page)

    # Below md the stat cells stack, each spanning the strip so dividers line up.
    for width in (375, 640):
        page.set_viewport_size({"width": width, "height": 900})
        page.goto(_detail_url(live_server, course))
        cells = page.get_by_test_id("price-stat").locator("xpath=../*")
        expect(cells.first).to_be_visible()
        boxes = [_box(cells.nth(i)) for i in range(cells.count())]
        assert len(boxes) >= 2
        assert len({round(box["x"] + box["width"]) for box in boxes}) == 1

    _assert_the_sign_up_price_and_tax_note_stay_in_the_panel(page, live_server)

    # A missed-deadline row's chip and date used to squeeze its title to zero width.
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(grid_url)
    outline = page.get_by_role("navigation", name="Course outline")
    expect(outline.get_by_text("Missed deadline", exact=True)).to_be_visible()
    # The clipping box, not the text inside it: an overflowing text node still
    # reports its full width while the box that hides it is zero wide.
    missed_title_box = outline.locator("span.truncate", has_text=LONG_TOPIC_TITLE)
    assert _box(missed_title_box)["width"] > 0, (
        "missed-deadline outline row title has no width at 1920px"
    )

    audio_requests = re.compile(r"/content/audio/")
    page.route(audio_requests, lambda route: route.abort())
    page.goto(audio_url)
    retry_button = page.get_by_role(
        "button", name=f"Play pronunciation of {AUDIO_A_LABEL}"
    )
    error_line = page.get_by_role("status").filter(
        has_text="Audio could not be played. Try again."
    )
    expect(error_line.first).to_be_hidden()

    # A failed load returns the button to idle and shows the error line.
    retry_button.click()
    expect(error_line.first).to_be_visible()
    expect(retry_button).to_have_attribute("aria-pressed", "false")

    # The next press retries, and a load that works clears the error line.
    page.unroute(audio_requests)
    page.route(
        audio_requests,
        lambda route: route.fulfill(
            body=BEEP_MP3.read_bytes(), content_type="audio/mpeg"
        ),
    )
    retry_button.click()
    expect(retry_button).to_have_attribute("aria-pressed", "true")
    expect(error_line.first).to_be_hidden()
    page.unroute(audio_requests)

    _assert_a_date_only_due_date_reads_as_its_calendar_date(
        browser, live_server, logged_in_user, _item_url(live_server, course, 6)
    )


def test_audio_widgets_flow(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
) -> None:
    """A learner practises with the audio widgets.

    - An audio reveal loads nothing until revealed, then plays, auto-hides and hands focus back.
    - Only one sound plays at a time.
    - The widgets do not overflow and the reveal button is a touch target at every width.
    - A flashcard's face plays audio without flipping, and its respelling is legible.
    - A reveal whose audio fails still shows the answer and hides the error line with it.
    """
    page = logged_in_page
    course = _audio_widgets_course(logged_in_user)
    requested: list[str] = []
    page.on("request", lambda request: requested.append(request.url))
    # Time flows as normal; the test fast-forwards it to reach the auto-hide.
    page.clock.install()
    page.goto(_item_url(live_server, course, 1))

    # Nothing loads, and the answer is out of the accessibility tree, until the
    # eye-closed area that stands in for the answer is clicked.
    widget = page.locator("[x-data='audioReveal']").first
    reveal = widget.get_by_role("button", name="Reveal answer")
    play = page.get_by_role("button", name=f"Play pronunciation of {REVEAL_A_LABEL}")
    expect(reveal).to_have_attribute("aria-expanded", "false")
    expect(reveal.locator("[data-icon='reveal_hidden']")).to_be_visible()
    expect(reveal).to_have_css("cursor", "pointer")
    expect(play).to_have_count(0)
    assert not [url for url in requested if "/content/audio/" in url]

    # Revealing moves nothing: the card keeps its box.
    page.set_viewport_size({"width": 1280, "height": 800})
    card = widget.locator("div.rounded-lg").first
    card_before = _box(card)

    # Revealing shows the answer, plays it from the start and moves focus to
    # the play button, since the reveal button is now out of reach.
    reveal.click()
    expect(play.locator("xpath=preceding-sibling::div")).to_be_visible()
    expect(page.get_by_text(REVEAL_A_LABEL).first).to_be_visible()
    expect(reveal).to_have_count(0)
    expect(play).to_have_attribute("aria-pressed", "true")
    expect(play).to_be_focused()
    assert [url for url in requested if "/content/audio/" in url]
    assert _box(card) == card_before

    # The play button inside the answer stops and replays it.
    play.click()
    expect(play).to_have_attribute("aria-pressed", "false")
    play.click()
    expect(play).to_have_attribute("aria-pressed", "true")

    # Once the one-second clip ends, the answer stays up for 5s, and a replay
    # starts that countdown over: 3s + 3s would pass the first deadline. The
    # 2s margins leave room for real time, which keeps flowing.
    expect(play).to_have_attribute("aria-pressed", "false")
    page.clock.fast_forward(3000)
    expect(play).to_have_count(1)
    play.click()
    # Wait for playback to start: the button reads unpressed while loading.
    expect(play).to_have_attribute("aria-pressed", "true")
    expect(play).to_have_attribute("aria-pressed", "false")
    page.clock.fast_forward(3000)
    expect(play).to_have_count(1)

    # Then it hides, handing focus back to the reveal button.
    page.clock.fast_forward(2500)
    expect(play).to_have_count(0)
    expect(reveal).to_have_attribute("aria-expanded", "false")
    expect(reveal).to_be_focused()
    assert _box(card) == card_before

    # Enter and Space both reveal and play from the start.
    page.keyboard.press("Enter")
    expect(play).to_have_attribute("aria-pressed", "true")
    expect(play).to_have_attribute("aria-pressed", "false")
    page.clock.fast_forward(5500)
    expect(reveal).to_be_focused()
    page.keyboard.press("Space")
    expect(play).to_have_attribute("aria-pressed", "true")
    expect(play).to_have_attribute("aria-pressed", "false")
    page.clock.fast_forward(5500)
    expect(play).to_have_count(0)

    # Only one sound plays at a time: revealing stops the plain c-audio, and
    # revealing another widget stops the first, whose answer stays visible
    # until its own countdown ends.
    plain = page.get_by_role(
        "button", name=f"Play pronunciation of {PLAIN_AUDIO_LABEL}"
    )
    second_reveal = (
        page.locator("[x-data='audioReveal']")
        .nth(1)
        .get_by_role("button", name="Reveal answer")
    )
    plain.click()
    expect(plain).to_have_attribute("aria-pressed", "true")
    reveal.click()
    expect(plain).to_have_attribute("aria-pressed", "false")
    expect(play).to_have_attribute("aria-pressed", "true")
    second_reveal.click()
    expect(play).to_have_attribute("aria-pressed", "false")
    expect(page.get_by_text(REVEAL_A_LABEL).first).to_be_visible()
    page.clock.fast_forward(5500)
    expect(play).to_have_count(0)

    # Nothing scrolls sideways at 320px or any QA width, and the reveal button
    # is a comfortable touch target.
    for viewport in (ViewportSize(width=320, height=568), *QA_VIEWPORTS):
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)
        box = _box(reveal)
        assert box["width"] >= 44
        assert box["height"] >= 44

    # A play button on a flashcard's showing face plays without flipping the card;
    # the hidden face's button is out of reach until the card flips.
    page.goto(_item_url(live_server, course, 2))
    flip = page.get_by_role("button", name="Flip card")
    front_play = page.get_by_role(
        "button", name=f"Play pronunciation of {FRONT_AUDIO_LABEL}"
    )
    back_play = page.get_by_role(
        "button", name=f"Play pronunciation of {BACK_AUDIO_LABEL}"
    )
    expect(back_play).to_have_count(0)
    front_play.click()
    expect(front_play).to_have_attribute("aria-pressed", "true")
    expect(flip).to_have_attribute("aria-pressed", "false")

    # A link on the face follows without flipping the card.
    page.get_by_role("link", name="Pronunciation guide").click()
    expect(page).to_have_url(re.compile(r"#pronunciation-guide$"))
    expect(flip).to_have_attribute("aria-pressed", "false")

    # Prose on the face still flips it, and the answer's button is then reachable.
    prose = _box(page.get_by_text(FLASHCARD_PROMPT))
    page.mouse.click(prose["x"] + prose["width"] / 2, prose["y"] + prose["height"] / 2)
    expect(flip).to_have_attribute("aria-pressed", "true")
    expect(back_play).to_have_count(1)
    back_play.click()
    expect(back_play).to_have_attribute("aria-pressed", "true")

    # The respelling on the answer face is legible against its audio card.
    answer = page.locator(".flashcard-back")
    assert (
        contrast_ratio(
            answer.locator("span.font-mono"),
            answer.locator("[x-data='audioFile'] > div").first,
        )
        >= 4.5
    )

    audio_requests = re.compile(r"/content/audio/")
    page.route(audio_requests, lambda route: route.abort())
    page.goto(_item_url(live_server, course, 1))
    failing_widget = page.locator("[x-data='audioReveal']").first
    failing_reveal = failing_widget.get_by_role("button", name="Reveal answer")
    failing_error_line = failing_widget.get_by_role("status").filter(
        has_text="Audio could not be played. Try again."
    )
    failing_reveal.click()
    expect(page.get_by_text(REVEAL_A_LABEL).first).to_be_visible()
    expect(failing_error_line).to_be_visible()
    page.clock.fast_forward(6000)
    expect(failing_reveal).to_have_attribute("aria-expanded", "false")
    expect(failing_error_line).to_be_hidden()
    page.unroute(audio_requests)


def _reference_course(user: User) -> Course:
    """A course with a long title, whose one path part holds a topic, and three
    reference parts of 12 topics each."""
    course: Course = CourseFactory(
        title="Functionality Demo - minimum learning time", slug="reference-course"
    )
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    path_part = CoursePartFactory(title="Part ending in a quiz", slug="quiz-part")
    ContentCollectionItemFactory(
        collection_object=course, child_object=path_part, order=0
    )
    ContentCollectionItemFactory(
        collection_object=path_part,
        child_object=TopicFactory(title="Quiz", slug="quiz-topic"),
        order=0,
    )
    for part_order, part_title in enumerate(("Formulas", "Glossary", "Part 2")):
        slug = part_title.lower().replace(" ", "-")
        part = CoursePartFactory(title=part_title, slug=slug)
        CourseReferencePartFactory(course=course, course_part=part, order=part_order)
        for order in range(12):
            ContentCollectionItemFactory(
                collection_object=part,
                child_object=TopicFactory(
                    title=f"{part_title} Sheet {order}", slug=f"{slug}-sheet-{order}"
                ),
                order=order,
            )
    return course


def _assert_the_current_crumb_stays_whole_on_a_phone(page: Page, url: str) -> None:
    """The current crumb used to be squeezed to one letter; longer ancestors truncate."""
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(url)

    crumbs = page.get_by_role("navigation", name="Breadcrumb")
    current = crumbs.locator("[aria-current=page]")
    expect(current, "phone breadcrumb").to_have_text("Quiz")
    assert current.evaluate("el => el.scrollWidth <= el.clientWidth"), (
        "phone breadcrumb: current crumb is truncated"
    )
    assert crumbs.get_by_role("link").first.evaluate(
        "el => el.scrollWidth > el.clientWidth"
    ), "phone breadcrumb: ancestor crumb is not truncated"


def _assert_reference_parts_are_spaced_more_than_topics(
    page: Page, listing_url: str
) -> None:
    """The gap between one part's last topic and the next part's row exceeds the
    gap between topics inside a part, so topics read as grouped under their part."""
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        page.goto(listing_url)
        topics = page.locator("#interface-main").get_by_role(
            "navigation", name="Reference topics"
        )
        first = _box(topics.get_by_role("link", name="Formulas Sheet 0", exact=True))
        second = _box(topics.get_by_role("link", name="Formulas Sheet 1", exact=True))
        last = _box(topics.get_by_role("link", name="Formulas Sheet 11", exact=True))
        next_heading = _box(topics.get_by_role("button", name="Glossary"))
        topic_gap = second["y"] - (first["y"] + first["height"])
        part_gap = next_heading["y"] - (last["y"] + last["height"])
        assert part_gap > topic_gap, ("part spacing", viewport, part_gap, topic_gap)


def _assert_a_part_anchor_lands_on_its_part(page: Page, listing_url: str) -> None:
    """Opening the listing at a part's anchor leaves that part's row in view once
    the parts above it have opened."""
    for viewport in QA_VIEWPORTS:
        step = f"part anchor at {viewport['width']}px"
        page.set_viewport_size(viewport)
        # Leaving the listing makes the next visit a full load, not a hash change.
        page.goto("about:blank")
        page.goto(f"{listing_url}#part-2")
        listing = page.locator("#interface-main")
        for part_title in ("Formulas", "Glossary", "Part 2"):
            expect(
                listing.get_by_role("button", name=part_title), step
            ).to_have_attribute("aria-expanded", "true")
        page.evaluate(
            "new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
        )
        row = _box(page.locator("#part-2"))
        assert 0 <= row["y"] < viewport["height"], (step, row)


def _assert_reference_topics_open_from_the_mobile_outline(
    page: Page, course_url: str, course_title: str
) -> None:
    """The outline's Reference part opens to its topics, and Next swaps topics in place."""
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(course_url)
    page.get_by_role("button", name="Open course outline").click()
    reference = page.get_by_role("dialog", name="Course outline").get_by_role(
        "navigation", name="Reference"
    )
    reference.get_by_role("button", name="Formulas").click()
    expect(
        reference.get_by_role("button", name="Formulas"), "outline reference part"
    ).to_have_attribute("aria-expanded", "true")
    reference.get_by_role("link", name="Formulas Sheet 0", exact=True).click()
    expect(
        page.get_by_role("heading", name="Formulas Sheet 0", exact=True, level=1),
        "reference topic from the outline",
    ).to_be_visible()

    page.get_by_role("link", name="Next: Formulas Sheet 1").click()
    step = "Next between reference topics"
    expect(
        page.get_by_role("heading", name="Formulas Sheet 1", exact=True, level=1),
        step,
    ).to_be_visible()
    expect(page, step).to_have_url(
        re.compile(r"/reference/formulas/formulas-sheet-1/$")
    )
    page.get_by_role("button", name="Open course outline").click()
    expect(
        page.get_by_role("dialog", name="Course outline")
        .get_by_role("navigation", name="Reference")
        .locator('[aria-current="page"]'),
        "current topic in the outline",
    ).to_have_text("Formulas Sheet 1")
    page.keyboard.press("Escape")

    page.get_by_role("navigation", name="Breadcrumb").get_by_role(
        "link", name=course_title
    ).click()
    expect(page, "breadcrumb back to the course").to_have_url(course_url)


def test_learner_reads_course_reference(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
    live_server_site: Site,
) -> None:
    """A learner reads a course's reference parts.

    - The current breadcrumb keeps its full text on a phone.
    - The reference listing groups each part's topics under its row.
    - A part's anchor on the listing lands on that part.
    - The mobile outline opens a reference topic, and Next and the breadcrumb move on.
    """
    page = logged_in_page
    course = _reference_course(logged_in_user)
    course_url = _item_url(live_server, course, 1)
    listing_url = str(
        reverse_url(
            live_server,
            "learner_interface:course_reference",
            kwargs={"course_slug": course.slug},
        )
    )

    _assert_the_current_crumb_stays_whole_on_a_phone(page, course_url)
    _assert_reference_parts_are_spaced_more_than_topics(page, listing_url)
    _assert_a_part_anchor_lands_on_its_part(page, listing_url)
    _assert_reference_topics_open_from_the_mobile_outline(
        page, course_url, course.title
    )


@pytest.mark.skipif(
    app_not_installed("freedom_ls.blog"), reason="the article card needs the blog"
)
def test_learner_browses_a_grid_of_article_and_course_cards(
    live_server: LiveServer,
    page: Page,
    live_server_site: Site,
    mock_site_context: Site,
) -> None:
    ArticleFactory(
        title="Card Target Article",
        slug="card-target-article",
        file_path="articles/card.md",
    )
    CourseFactory(
        title="Alpha Course",
        slug="alpha-course",
        file_path="courses/alpha/course.md",
        description="A course description long enough to wrap on a phone screen.",
        access_config={"access_type": "free"},
    )
    host = ArticleFactory(
        title="Host Article",
        slug="host-article",
        file_path="articles/host.md",
        content=(
            "<c-grid>\n"
            '<c-article-card path="../articles/card.md"></c-article-card>\n'
            '<c-course-card path="../courses/alpha/course.md"></c-course-card>\n'
            "</c-grid>"
        ),
    )
    host_url = str(
        reverse_url(live_server, "blog:article_detail", kwargs={"slug": host.slug})
    )

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        page.goto(host_url)
        for title in ("Alpha Course", "Card Target Article"):
            link = page.get_by_role("link", name=title)
            expect(link).to_be_visible()
            link.focus()
            expect(link).to_be_focused()
            _assert_link_sits_inside_card(link)
        assert_no_horizontal_overflow(page)

        _click_card_corner(
            _card_of(page.get_by_role("link", name="Card Target Article"))
        )
        expect(page).to_have_url(
            reverse_url(
                live_server,
                "blog:article_detail",
                kwargs={"slug": "card-target-article"},
            )
        )
        page.goto(host_url)
        _click_card_corner(_card_of(page.get_by_role("link", name="Alpha Course")))
        expect(page).to_have_url(
            reverse_url(
                live_server,
                "learner_interface:course_detail",
                kwargs={"course_slug": "alpha-course"},
            )
        )


def _boxes_overlap(a: FloatRect, b: FloatRect) -> bool:
    return not (
        a["x"] >= b["x"] + b["width"]
        or b["x"] >= a["x"] + a["width"]
        or a["y"] >= b["y"] + b["height"]
        or b["y"] >= a["y"] + a["height"]
    )


def _assert_deadline_line_ends_the_card(page: Page) -> None:
    """The dated card's deadline sits below its progress bar, whole inside the card,
    with the Details link beside or below it and nothing over the mark."""
    card = page.get_by_test_id("section-card-grid").locator(
        "article", has_text="Dated Course"
    )
    line = card.get_by_test_id("course-deadline-line")
    expect(line).to_be_visible()
    expect(line).to_contain_text("Missed deadline")
    expect(line).to_contain_text(LONG_TOPIC_TITLE)
    card_box = _box(card)
    line_box = _box(line)
    date_box = _box(line.locator("time"))
    for box in (line_box, date_box):
        assert box["x"] >= card_box["x"]
        assert box["x"] + box["width"] <= card_box["x"] + card_box["width"]
    assert line_box["y"] + line_box["height"] <= card_box["y"] + card_box["height"]
    progress_box = _box(card.get_by_role("progressbar"))
    assert progress_box["y"] + progress_box["height"] <= line_box["y"]
    details_box = _box(card.get_by_role("link", name=re.compile(r"^Details")))
    assert details_box["y"] >= line_box["y"] or details_box["x"] >= (
        line_box["x"] + line_box["width"]
    )
    mark_box = _box(
        card.get_by_test_id("organisation-byline").locator(":scope > *").first
    )
    assert not _boxes_overlap(line_box, mark_box)


def _dashboard_courses(user: User) -> None:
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


def _assert_available_courses_page_as_rows_below_lg(
    page: Page, dashboard_url: str
) -> None:
    section = page.locator("#section-page-available")
    heading = page.get_by_role("heading", name="Available courses")
    rows = section.get_by_test_id("section-row-list")

    for width in (375, 768):
        step = f"rows at {width}px"
        page.set_viewport_size({"width": width, "height": 900})
        page.goto(dashboard_url)
        expect(rows, step).to_be_visible()
        expect(section.get_by_test_id("section-card-grid"), step).to_be_hidden()
        pager = _box(section.get_by_role("navigation"))
        first_row = _box(rows.locator("li").first)
        assert pager["y"] + pager["height"] <= first_row["y"], (step, pager, first_row)
        # The rows line up with the heading, not indented by the list's margin.
        assert first_row["x"] == _box(heading)["x"], (step, first_row)
        browse_all = rows.get_by_role("link", name="Browse all courses")
        expect(browse_all, step).to_be_visible()
        link_box = _box(browse_all)
        section_box = _box(section.locator(".."))
        link_centre = link_box["x"] + link_box["width"] / 2
        assert abs(link_centre - (section_box["x"] + section_box["width"] / 2)) <= 4, (
            step,
            link_box,
            section_box,
        )

    page.set_viewport_size({"width": 375, "height": 900})
    page.goto(dashboard_url)
    expect(rows.get_by_text("Free Course D"), "first page of rows").to_have_count(0)
    section.get_by_role("link", name="Next page").click()
    expect(
        rows.get_by_role("link", name="Free Course D", exact=True),
        "second page of rows",
    ).to_be_visible()
    expect(heading, "second page of rows").to_be_visible()


def _assert_courses_show_as_cards_from_lg(page: Page, dashboard_url: str) -> None:
    section = page.locator("#section-page-available")
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(dashboard_url)
    expect(section.get_by_test_id("section-card-grid"), "cards").to_be_visible()
    expect(section.get_by_test_id("section-row-list"), "cards").to_be_hidden()

    # 1024 is the narrowest card grid: three cards a row.
    viewports: tuple[ViewportSize, ...] = (
        *QA_VIEWPORTS,
        {"width": 1024, "height": 768},
    )
    for viewport in viewports:
        page.set_viewport_size(viewport)
        page.goto(dashboard_url)
        assert_no_horizontal_overflow(page)
        # Cards replace the rows from the lg breakpoint.
        if viewport["width"] >= 1024:
            _assert_deadline_line_ends_the_card(page)


def _assert_a_learner_continues_a_course_from_the_dashboard(
    page: Page, live_server: LiveServer, dashboard_url: str, user: User
) -> None:
    """The button keeps one width for "Start" and "Continue", so "Details" lines
    up from row to row, and a course with nothing dated leaves no empty line
    above its controls."""
    course = CourseFactory(title="Carried On Course", slug="carried-on-course")
    done = TopicFactory(title="Done Topic", slug="done-topic")
    waiting = TopicFactory(title="Waiting Topic", slug="waiting-topic")
    for order, topic in enumerate((done, waiting)):
        ContentCollectionItemFactory(
            collection_object=course, child_object=topic, order=order
        )
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    topic_completion(course, user, done, complete_time=timezone.now())
    course_progress_record(course, user, progress_percentage=50)
    next_item_url = _item_url(live_server, course, 2)

    for viewport, layout in (
        ({"width": 1920, "height": 1080}, "section-card-grid"),
        ({"width": 375, "height": 812}, "section-row-list"),
    ):
        step = f"continue a course at {viewport['width']}px"
        page.set_viewport_size(viewport)
        page.goto(dashboard_url)
        courses = page.locator("#current-courses").get_by_test_id(layout)
        article = courses.locator("article", has_text="Carried On Course")
        button = article.get_by_test_id("course-primary-button")
        start = courses.locator("article", has_text="Dated Course").get_by_test_id(
            "course-primary-button"
        )
        expect(button, step).to_be_visible()
        expect(button, step).to_have_attribute("data-action", "continue")
        expect(start, step).to_have_attribute("data-action", "start")
        assert_no_horizontal_overflow(page)

        # Both labels fit inside the minimum width, so neither stretches its button.
        min_width = float(_computed(button, "minWidth").removesuffix("px"))
        widths = (_box(button)["width"], _box(start)["width"])
        assert widths == (min_width, min_width), (step, widths, min_width)

        footer = _box(article.get_by_test_id("course-footer-line"))
        controls = _box(article.get_by_test_id("course-controls"))
        assert abs(controls["y"] - footer["y"]) <= 1, (step, footer, controls)
        assert abs(controls["height"] - footer["height"]) <= 1, (step, footer, controls)

        button.click()
        expect(page, step).to_have_url(next_item_url)


def _assert_an_application_row_title_is_as_heavy_as_a_course_row_title(
    page: Page, dashboard_url: str, user: User
) -> None:
    # Resolved through the app registry: learner_interface tests may not import
    # course_applications directly.
    application_model = apps.get_model(
        "freedom_ls_course_applications", "CourseApplication"
    )
    applied = CourseFactory(
        title="Applied Course",
        slug="applied-course",
        access_config={"access_type": "application_gated"},
    )
    application_model.objects.create(
        user=user,
        course=applied,
        organisation=get_default_organisation(applied.site),
        state=application_model.State.DRAFT,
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
    assert _computed(application_title, "fontWeight") == _computed(
        course_title, "fontWeight"
    ), "application row title weight"


def _assert_back_returns_to_where_the_learner_came_from(
    page: Page, live_server: LiveServer, dashboard_url: str
) -> None:
    course = Course.objects.get(slug="free-course-a")
    courses_url = str(reverse_url(live_server, "learner_interface:courses"))
    detail_url = _detail_url(live_server, course)
    details = page.locator("article", has_text=course.title).get_by_role(
        "link", name="Details"
    )
    back = page.get_by_role("link", name="Back")
    page.set_viewport_size({"width": 1280, "height": 800})

    for came_from, url in (("dashboard", dashboard_url), ("courses", courses_url)):
        step = f"Back to the {came_from}"
        page.goto(url)
        details.click()
        expect(page, step).to_have_url(detail_url)
        back.click()
        expect(page, step).to_have_url(url)

    page.goto(detail_url)
    back.click()
    expect(page, "Back with no referrer").to_have_url(dashboard_url)

    # A modified click is the browser's gesture: a new tab, and this one stays put.
    step = "modified click on Back"
    details.click()
    expect(page, step).to_have_url(detail_url)
    with page.context.expect_page() as new_page_info:
        back.click(modifiers=["ControlOrMeta"])
    expect(new_page_info.value, step).to_have_url(dashboard_url)
    expect(page, step).to_have_url(detail_url)
    new_page_info.value.close()

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        page.goto(detail_url)
        assert_no_horizontal_overflow(page)


def _assert_a_page_with_no_outline_takes_no_desktop_column(
    page: Page, live_server: LiveServer, user: User
) -> None:
    """The results page of a course whose access has ended has no outline."""
    course = CourseFactory(
        title="Ended Course", slug="ended-course", time_limit_days=30
    )
    form = FormFactory()
    ContentCollectionItemFactory(collection_object=course, child_object=form, order=0)
    CourseDeadlineConfigFactory(
        course=course,
        end_course_access="on",
        after_access_ended=AfterAccessEnded.NOTHING,
    )
    long_ago = timezone.now() - timedelta(days=365)
    course_progress_record(course, user, created_at=long_ago)
    form_attempt(course, user, form, completed_time=long_ago)
    results_url = str(
        reverse_url(
            live_server,
            "learner_interface:course_form_complete",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    for viewport in QA_VIEWPORTS:
        step = f"page with no outline at {viewport['width']}px"
        page.set_viewport_size(viewport)
        page.goto(results_url)
        expect(page.locator("#interface-main"), step).to_be_visible()
        assert_no_horizontal_overflow(page)
        if viewport["width"] >= 1024:
            outline = page.locator("dialog.side-panel-dialog")
            assert outline.evaluate("el => !el.open"), step
            wrapper = page.locator("[data-storage-key='sidebar-course-toc']")
            assert _box(page.locator("#interface-main"))["x"] == wrapper.evaluate(
                "el => el.getBoundingClientRect().left"
                " + parseFloat(getComputedStyle(el).paddingLeft)"
            ), step


def _assert_the_previous_application_link_stays_on_one_line(
    page: Page, live_server: LiveServer, user: User
) -> None:
    """The "View your previous application" label used to wrap at 375px."""
    # Resolved through the app registry: learner_interface tests may not import
    # course_applications directly.
    application_model = apps.get_model(
        "freedom_ls_course_applications", "CourseApplication"
    )
    course = CourseFactory(
        title="Closed Application Course",
        slug="closed-application-course",
        access_config={"access_type": "application_gated"},
    )
    application_model.objects.create(
        user=user,
        course=course,
        organisation=get_default_organisation(course.site),
        state=application_model.State.WITHDRAWN,
        withdrawn_at=timezone.now(),
    )

    for viewport in QA_VIEWPORTS:
        step = f"previous application link at {viewport['width']}px"
        page.set_viewport_size(viewport)
        page.goto(_detail_url(live_server, course))
        link = page.get_by_role("link", name="View your previous application")
        expect(link, step).to_be_visible()
        line_height = link.evaluate("el => parseFloat(getComputedStyle(el).lineHeight)")
        padding = link.evaluate(
            "el => parseFloat(getComputedStyle(el).paddingTop)"
            " + parseFloat(getComputedStyle(el).paddingBottom)"
        )
        height = _box(link)["height"]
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
    detail_url = _detail_url(live_server, course)

    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(dashboard_url)
    page.locator("article", has_text=course.title).get_by_role(
        "link", name="Details"
    ).click()
    expect(page, "application: course page").to_have_url(detail_url)
    page.get_by_role("link", name="Apply now").click()
    page.get_by_role("link", name="Cancel").click()
    expect(page, "application: cancelled").to_have_url(detail_url)

    page.get_by_role("link", name="Back").click()

    expect(page, "application: Back after cancelling").to_have_url(dashboard_url)


def test_learner_browses_courses_from_the_dashboard(
    live_server: LiveServer,
    logged_in_page: Page,
    logged_in_user: User,
    mock_site_context: Site,
) -> None:
    """A learner finds courses on the dashboard and comes back to it.

    - Available courses page as rows on phones and tablets, and show as cards from lg.
    - A started course opens at its next item from its button, on desktop and phone.
    - Back on a course page returns to where the learner came from.
    - A results page with no outline takes no desktop column.
    - Where course_applications is installed, application rows and links read
      well, and cancelling an application leaves Back working.
    """
    page = logged_in_page
    _dashboard_courses(logged_in_user)
    dashboard_url = str(reverse_url(live_server, "learner_interface:dashboard"))

    # Runs before any other course is added: more courses change the paging.
    _assert_available_courses_page_as_rows_below_lg(page, dashboard_url)
    _assert_courses_show_as_cards_from_lg(page, dashboard_url)
    _assert_a_learner_continues_a_course_from_the_dashboard(
        page, live_server, dashboard_url, logged_in_user
    )
    if course_applications_installed:
        _assert_an_application_row_title_is_as_heavy_as_a_course_row_title(
            page, dashboard_url, logged_in_user
        )
    _assert_back_returns_to_where_the_learner_came_from(
        page, live_server, dashboard_url
    )
    _assert_a_page_with_no_outline_takes_no_desktop_column(
        page, live_server, logged_in_user
    )
    if course_applications_installed:
        _assert_the_previous_application_link_stays_on_one_line(
            page, live_server, logged_in_user
        )
        _assert_back_leaves_the_course_after_a_cancelled_application(
            page, live_server, dashboard_url
        )


def _long_page_course(user: User) -> Course:
    """A completed topic far taller than a screen, then a started form with a
    deadline, so the form's outline row shows the In progress chip and a date."""
    course: Course = CourseFactory(title="Long Course", slug="long-course")
    topic = TopicFactory(
        title="Long Topic",
        slug="long-topic",
        content="\n\n".join(f"Paragraph {n} of the long topic." for n in range(300)),
    )
    form = FormFactory(title="Knowledge Check")
    ContentCollectionItemFactory(collection_object=course, child_object=topic, order=0)
    ContentCollectionItemFactory(collection_object=course, child_object=form, order=1)
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    topic_completion(course, user, topic, complete_time=timezone.now())
    set_due_date(course, form, due_date=date(2999, 1, 1))
    form_attempt(course, user, form)
    return course


# Stand-ins for a theme whose font and chip padding set the chip taller, or
# wider, than FLS's own.
TALL_CHIP = '[data-testid="outline-row-in-progress"] { padding-block: 0.5rem; }'
WIDE_CHIP = '[data-testid="outline-row-in-progress"] { letter-spacing: 0.5em; }'


def _desktop_outline_row(page: Page, title: str) -> Locator:
    return _outline_row(page.locator("dialog.side-panel-dialog").first, title)


def _assert_number_and_icon_sit_beside_the_title(row: Locator, step: str) -> FloatRect:
    title = _box(row.locator("span.truncate").filter(has_text="Knowledge Check"))
    title_middle = title["y"] + title["height"] / 2
    for part in (row.locator(".toc-counter"), row.locator("svg").first):
        box = _box(part)
        assert abs(box["y"] + box["height"] / 2 - title_middle) <= 3, (step, title, box)
    return title


def _assert_the_chip_and_date_leave_the_title_readable(page: Page) -> None:
    """A row with an In progress chip and a date used to squeeze its title to one letter."""
    row = _desktop_outline_row(page, "Knowledge Check")
    expect(
        row.get_by_test_id("outline-row-in-progress"), "chip and date: chip"
    ).to_be_visible()
    expect(
        row.get_by_test_id("outline-row-date"), "chip and date: date"
    ).to_be_visible()
    title = row.locator("span.truncate").filter(has_text="Knowledge Check")
    assert _box(title)["width"] >= 100, ("chip and date: title width", _box(title))


def _assert_a_reload_keeps_the_outline_viewport_high(page: Page) -> None:
    """The outline used to grow to the page's height when a reload restored a scroll."""
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_function("window.scrollY > 1000")
    page.reload()
    page.wait_for_function("window.scrollY > 1000")

    outline = page.locator("dialog.side-panel-dialog").first
    expect(outline, "reload of a scrolled page: outline").to_be_visible()
    box = _box(outline)
    assert box["height"] <= 1080, ("reload of a scrolled page: outline height", box)
    assert box["y"] >= 0, ("reload of a scrolled page: outline top", box)


def _assert_a_tall_chip_keeps_the_number_and_icon_beside_the_title(page: Page) -> None:
    """A chip taller than the title's line must not leave the number and icon above the title."""
    page.add_style_tag(content=TALL_CHIP)
    row = _desktop_outline_row(page, "Knowledge Check")

    title = _assert_number_and_icon_sit_beside_the_title(row, "tall chip")

    chip = _box(row.get_by_test_id("outline-row-in-progress"))
    assert chip["y"] < title["y"] + title["height"], ("tall chip", title, chip)


def _assert_a_wrapped_chip_keeps_the_number_and_icon_beside_the_title(
    page: Page,
) -> None:
    """A chip wide enough to wrap under the title must not pull the number and icon down with it."""
    page.add_style_tag(content=TALL_CHIP + WIDE_CHIP)
    row = _desktop_outline_row(page, "Knowledge Check")

    title = _assert_number_and_icon_sit_beside_the_title(row, "wrapped chip")

    chip = _box(row.get_by_test_id("outline-row-in-progress"))
    assert chip["y"] >= title["y"] + title["height"], ("wrapped chip", title, chip)


def test_desktop_outline_rows_stay_readable_beside_a_long_page(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    page = logged_in_page
    url = _item_url(live_server, _long_page_course(logged_in_user), 1)

    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(url)
    _assert_the_chip_and_date_leave_the_title_readable(page)

    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(url)
    _assert_a_reload_keeps_the_outline_viewport_high(page)
    _assert_a_tall_chip_keeps_the_number_and_icon_beside_the_title(page)

    # A fresh load drops the tall-chip style.
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(url)
    _assert_a_wrapped_chip_keeps_the_number_and_icon_beside_the_title(page)


def _long_outline_course(user: User) -> Course:
    """A part of one topic, then 30 topics, all complete, under an organisation
    with a logo."""
    course: Course = CourseFactory(title="Long Outline", slug="long-outline")
    part = CoursePartFactory(title="Part Beta")
    course.items.create(child=part, order=0)
    topics = [TopicFactory(title="Beta One")]
    part.items.create(child=topics[0], order=0)
    for order in range(1, 31):
        topics.append(TopicFactory(title=f"Extra {order}"))
        course.items.create(child=topics[-1], order=order)
    LearnerCourseRegistrationFactory(
        learner__user=user,
        learner__organisation=OrganisationFactory(
            name="Acme Corp", logo=_logo_upload()
        ),
        course=course,
        is_active=True,
    )
    # Every item is complete, so any row can be opened. Beta One is item 1.
    for topic in topics:
        topic_completion(course, user, topic, complete_time=timezone.now())
    return course


def _assert_part_links_show_without_javascript_and_collapse_with_it(
    browser: Browser, page: Page, url: str
) -> None:
    """A part's rows are plain links without script, and stay collapsed with it.

    The rows used to carry x-cloak, which only Alpine lifts, so with script off
    the links inside a part were hidden and its header button did nothing.
    """
    no_script = browser.new_context(
        java_script_enabled=False, storage_state=page.context.storage_state()
    )
    try:
        plain = no_script.new_page()
        plain.goto(url)
        expect(
            plain.locator("#course-toc-region a", has_text="Beta One"),
            "part link with JavaScript off",
        ).to_be_visible()
    finally:
        no_script.close()

    page.goto(url)
    page.wait_for_load_state()
    expect(
        page.locator("#course-toc-region a", has_text="Beta One"),
        "part link with JavaScript on",
    ).to_be_hidden()


# The outline's nearest scrolling ancestor; it reads -1 when nothing scrolls.
OUTLINE_SCROLL_TOP = """() => {
    let el = document.querySelector('#course-toc-region');
    while (el && el.scrollHeight <= el.clientHeight + 1) el = el.parentElement;
    return el && el !== document.documentElement ? el.scrollTop : -1;
}"""


def _assert_a_step_keeps_the_scroll_position_and_opened_parts(page: Page) -> None:
    """A step to a row already in view leaves a long outline where it was
    scrolled to, and a part the learner opened by hand stays open."""
    outline = page.locator("#course-toc-region")
    part_toggle = outline.get_by_role("button", name=re.compile("Part Beta"))
    part_toggle.click()
    # The opening animation grows the content above the row, and the browser moves
    # the scroll position to follow it, so the press waits for the part to finish.
    expect(
        outline.locator("[data-part-children]"), "outline step: part open"
    ).to_have_attribute("style", re.compile("height: auto"))
    # Playwright scrolls a row into view to click it, so the position to hold is the
    # one at the press.
    page.evaluate(
        f"""() => document.addEventListener("click", () => {{
            window.__scrollAtPress = ({OUTLINE_SCROLL_TOP})();
        }}, true)"""
    )

    outline.get_by_role("link", name="Extra 19").click()

    expect(page, "outline step: title").to_have_title(re.compile("Extra 19"))
    expect(
        page.locator("#outline-row-20 [aria-current='page']"),
        "outline step: current row",
    ).to_have_count(1)
    expect(page.locator("#player-status"), "outline step: idle").to_have_text("")
    at_press = page.evaluate("window.__scrollAtPress")
    assert at_press > 0, "outline step: the outline is scrolled when the step starts"
    # Rows sit at fractional offsets, so the browser can round the position a pixel
    # either way when they are swapped. A lost position is off by whole rows.
    after_step = page.evaluate(OUTLINE_SCROLL_TOP)
    assert abs(after_step - at_press) <= 1, (
        "outline step: scroll position held",
        at_press,
        after_step,
    )
    expect(part_toggle, "outline step: opened part stays open").to_have_attribute(
        "aria-expanded", "true"
    )


def _assert_the_outline_sheet_and_drawer_stay_within_the_viewport(
    page: Page, url: str
) -> None:
    """A sheet taller than the screen clamps and scrolls rather than running off
    the top, taking the first thing in the panel with it."""
    viewport_height = 812
    page.set_viewport_size({"width": 375, "height": viewport_height})
    page.goto(url)
    sheet = page.get_by_role("dialog", name="Course outline")
    page.get_by_role("button", name="Open course outline").click()
    expect(sheet, "outline sheet: open").to_be_visible()
    # The sheet slides up on open; measuring mid-flight reads a transient offset.
    expect(sheet, "outline sheet: settled").to_have_css("transform", "none")
    sheet_box = _box(sheet)
    assert sheet_box["y"] >= 0, ("outline sheet: top", sheet_box)
    assert sheet_box["height"] <= viewport_height * 0.85 + 1, (
        "outline sheet: height",
        sheet_box,
    )
    chip_box = _box(page.locator("#course-organisation-chip"))
    assert chip_box["y"] >= 0, ("outline sheet: organisation chip", chip_box)
    assert chip_box["y"] + chip_box["height"] <= viewport_height, (
        "outline sheet: organisation chip",
        chip_box,
    )
    # The overflow the clamp creates has somewhere to go.
    assert page.locator(".side-panel-body").evaluate(
        "el => el.scrollHeight > el.clientHeight"
    ), "outline sheet: body scrolls"

    # The drawer presentation caps at 24rem instead of taking 80% of the screen.
    # No shipped page selects it, so the variant is switched on the element.
    page.keyboard.press("Escape")
    expect(sheet, "outline sheet: closed by Escape").to_be_hidden()
    page.set_viewport_size({"width": 900, "height": 812})
    dialog = page.locator(".side-panel-dialog")
    dialog.evaluate("el => el.setAttribute('data-variant', 'side-drawer')")
    page.get_by_role("button", name="Open course outline").click()
    expect(dialog, "outline drawer: open").to_be_visible()
    expect(dialog, "outline drawer: settled").to_have_css("transform", "none")
    drawer_box = _box(dialog)
    assert drawer_box["width"] <= 384, ("outline drawer: width", drawer_box)
    # It is the cap doing the work, not a narrow viewport.
    assert drawer_box["width"] < 900 * 0.8, ("outline drawer: width", drawer_box)


def test_learner_moves_around_a_long_outline(
    live_server: LiveServer,
    browser: Browser,
    logged_in_page: Page,
    logged_in_user: User,
) -> None:
    page = logged_in_page
    course = _long_outline_course(logged_in_user)
    early_url = _item_url(live_server, course, 2)

    # Runs first: opening the part by hand, below, is remembered in localStorage.
    _assert_part_links_show_without_javascript_and_collapse_with_it(
        browser, page, early_url
    )

    page.set_viewport_size({"width": 1280, "height": 500})
    page.goto(_item_url(live_server, course, 19))
    page.wait_for_load_state()
    _assert_a_step_keeps_the_scroll_position_and_opened_parts(page)

    # An early item: on a late one the current row is scrolled into view, which
    # can push the organisation chip off the panel.
    _assert_the_outline_sheet_and_drawer_stay_within_the_viewport(page, early_url)


# Records every htmx error event on the document, with whether the requesting
# element is still attached and whether the outline target exists, so a failed
# out-of-band swap says why it failed.
HTMX_ERROR_RECORDER = """
window.__htmxErrors = [];
for (const type of [
    "htmx:oobErrorNoTarget", "htmx:swapError", "htmx:targetError",
    "htmx:responseError", "htmx:sendError", "htmx:onLoadError",
]) {
    document.addEventListener(type, (e) => {
        const elt = e.detail && e.detail.elt;
        window.__htmxErrors.push({
            type: type,
            lookedFor: e.detail && (e.detail.content ? e.detail.content.id : e.detail.target),
            eltAttached: !!elt && document.contains(elt),
            outlinePresent: !!document.getElementById("course-toc-region"),
        });
    });
}
"""


def _parted_course(user: User) -> Course:
    """Two parts, of two topics and one, none complete, the learner registered."""
    course: Course = CourseFactory(title="Parted Course", slug="parted-course")
    alpha = CoursePartFactory(title="Part Alpha", slug="part-alpha")
    beta = CoursePartFactory(title="Part Beta", slug="part-beta")
    course.items.create(child=alpha, order=0)
    course.items.create(child=beta, order=1)
    for part, order, title in (
        (alpha, 0, "Alpha One"),
        (alpha, 1, "Alpha Two"),
        (beta, 0, "Beta One"),
    ):
        part.items.create(
            child=TopicFactory(title=title, slug=title.lower().replace(" ", "-")),
            order=order,
        )
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    return course


# Every step of the parted course, and nothing else: the courses list does not match.
PARTED_COURSE_URL = re.compile(r"/parted-course/")
HELD_STEP_BODY = '<div id="interface-main">The step failed.</div>'


def _hold_boosted_requests(page: Page) -> list[Route]:
    """Hold every htmx request for a step, returning the list the held routes join."""
    held: list[Route] = []

    def hold(route: Route) -> None:
        if route.request.headers.get("hx-request") == "true":
            held.append(route)
        else:
            route.continue_()

    page.route(PARTED_COURSE_URL, hold)
    return held


def _assert_player_idle(page: Page, control: Locator, step: str) -> None:
    expect(control, step).not_to_have_attribute("data-busy", "")
    expect(control, step).not_to_have_attribute("aria-disabled", "true")
    expect(page.locator("#interface-main"), step).not_to_have_attribute(
        "aria-busy", "true"
    )
    expect(page.locator("#player-status"), step).to_have_text("")


def _assert_next_shows_busy_until_its_request_ends(page: Page) -> None:
    """A second press on a busy Next sends nothing, and a failure clears the state."""
    sent: list[Request] = []

    def record(request: Request) -> None:
        if request.headers.get("hx-request") == "true" and PARTED_COURSE_URL.search(
            request.url
        ):
            sent.append(request)

    page.on("request", record)
    held = _hold_boosted_requests(page)
    # Its accessible name becomes "Loading..." while busy, so find it by its form name.
    next_button = page.locator("button[name=mark_complete]")

    with page.expect_request(PARTED_COURSE_URL):
        next_button.click()

    step = "busy Next"
    expect(next_button, step).to_have_attribute("data-busy", "")
    expect(next_button, step).to_have_attribute("aria-disabled", "true")
    expect(next_button.get_by_text("Loading..."), step).to_be_visible()
    expect(page.locator("#interface-main"), step).to_have_attribute("aria-busy", "true")
    expect(page.locator("#player-status"), step).to_have_text("Loading")

    next_button.click(force=True)
    held[0].fulfill(status=500, body=HELD_STEP_BODY)
    _assert_player_idle(page, next_button, "Next after an error response")
    assert len(sent) == 1, "a second press on a busy Next sends nothing"
    page.remove_listener("request", record)
    page.unroute(PARTED_COURSE_URL)

    held = _hold_boosted_requests(page)
    with page.expect_request(PARTED_COURSE_URL):
        next_button.click()
    expect(next_button, "Next pressed again").to_have_attribute("data-busy", "")
    held[0].abort()
    _assert_player_idle(page, next_button, "Next after an aborted request")
    page.unroute(PARTED_COURSE_URL)


def _assert_the_outline_follows_next_and_previous(
    page: Page, live_server: LiveServer, course: Course
) -> None:
    """The outline shows what a reload shows after each boosted step."""
    outline = page.locator("#course-toc-region")
    alpha_one = page.locator("#outline-row-1")
    alpha_two = page.locator("#outline-row-2")
    beta_one = page.locator("#outline-row-3")
    expect(alpha_one, "before the first step").to_contain_text("In progress")
    expect(outline, "before the first step").to_contain_text("0% complete")

    # The mark_complete form: POST, 302, GET.
    step = "Next from an unfinished topic"
    page.get_by_role("button", name="Next").click()
    expect(page, step).to_have_url(_item_url(live_server, course, 2))
    expect(outline, step).to_contain_text("33% complete")
    expect(alpha_one, step).to_contain_text("Completed")
    expect(alpha_two, step).to_contain_text("In progress")
    expect(beta_one, step).to_contain_text("Locked")
    expect(alpha_one, step).not_to_contain_text("Locked")
    expect(alpha_two, step).not_to_contain_text("Locked")

    # Previous, then a plain Next link over the completed topic.
    for name, index in (("Previous", 1), ("Next", 2)):
        step = f"{name} over a completed topic"
        page.get_by_role("link", name=name).click()
        expect(page, step).to_have_url(_item_url(live_server, course, index))
        expect(outline, step).to_contain_text("33% complete")
        expect(alpha_one, step).to_contain_text("Completed")
        expect(alpha_two, step).to_contain_text("In progress")
        expect(alpha_one, step).not_to_contain_text("Locked")
        expect(alpha_two, step).not_to_contain_text("Locked")

    # An outline link swaps like Previous does: no reload, URL pushed, title
    # updated and focus on the content region.
    step = "outline link step"
    alpha_one.get_by_role("link").click()
    expect(page, step).to_have_url(_item_url(live_server, course, 1))
    expect(page, step).to_have_title(re.compile("Alpha One"))
    expect(page.locator("#main-content"), step).to_be_focused()
    assert page.evaluate("window.__noReload") is True, "the outline step did not reload"
    expect(alpha_one, step).to_contain_text("Completed")


def _assert_a_step_swaps_only_the_changed_outline_rows(
    page: Page, live_server: LiveServer, course: Course
) -> None:
    """A part the step enters opens without writing localStorage, and stays open
    after the learner steps back out of it, because its list item is never
    replaced. Back and Forward land on the right item, and no htmx error event
    fires, so the out-of-band rows found their targets."""
    outline = page.locator("#course-toc-region")
    beta_toggle = outline.get_by_role("button", name=re.compile("Part Beta"))
    expect(beta_toggle, "before entering a part").to_have_attribute(
        "aria-expanded", "false"
    )

    step = "Next within a part"
    page.get_by_role("link", name="Next").click()
    expect(page, step).to_have_url(_item_url(live_server, course, 2))
    expect(page, step).to_have_title(re.compile("Alpha Two"))
    expect(page.locator("#outline-row-2 [aria-current='page']"), step).to_have_count(1)
    expect(page.locator("#outline-row-1"), step).to_contain_text("Completed")
    expect(beta_toggle, step).to_have_attribute("aria-expanded", "false")

    step = "Next into a part"
    page.get_by_role("button", name="Next").click()
    expect(page, step).to_have_url(_item_url(live_server, course, 3))
    expect(page, step).to_have_title(re.compile("Beta One"))
    expect(beta_toggle, step).to_have_attribute("aria-expanded", "true")
    assert page.evaluate("Object.keys(localStorage).length") == 0, (
        "entering a part writes no storage key"
    )

    step = "Previous out of a part"
    page.get_by_role("link", name="Previous").click()
    expect(page, step).to_have_url(_item_url(live_server, course, 2))
    expect(page, step).to_have_title(re.compile("Alpha Two"))
    expect(beta_toggle, step).to_have_attribute("aria-expanded", "true")

    step = "outline link to an earlier topic"
    outline.get_by_role("link", name="Alpha One").click()
    expect(page, step).to_have_url(_item_url(live_server, course, 1))
    expect(page, step).to_have_title(re.compile("Alpha One"))
    expect(page.locator("#outline-row-1 [aria-current='page']"), step).to_have_count(1)

    page.go_back()
    expect(page, "Back").to_have_url(_item_url(live_server, course, 2))
    expect(page, "Back").to_have_title(re.compile("Alpha Two"))
    page.go_forward()
    expect(page, "Forward").to_have_url(_item_url(live_server, course, 1))
    expect(page, "Forward").to_have_title(re.compile("Alpha One"))

    assert page.evaluate("window.__htmxErrors") == [], "no htmx error event fired"


def _assert_an_outline_link_shows_busy_until_its_step_arrives(
    page: Page, live_server: LiveServer
) -> None:
    """The pressed outline link pulses while its step loads, and the state clears on arrival.

    Focus then lands on the main content, even when another htmx request on the page
    started and ended during the step. On a phone the outline sheet closes at once, so
    the main region pulses instead: it used to leave the old item looking idle. A
    pressed Next keeps its own spinner and the main region stays still.
    """
    page.set_viewport_size({"width": 1280, "height": 900})
    outline = page.locator("#course-toc-region")
    main = page.locator("#interface-main")
    held = _hold_boosted_requests(page)
    link = outline.get_by_role("link", name="Alpha Two")

    step = "busy outline link"
    with page.expect_request(PARTED_COURSE_URL):
        link.click()
    expect(link, step).to_have_attribute("data-busy", "")
    expect(main, step).to_have_attribute("aria-busy", "true")
    expect(main, step).to_have_css("animation-name", "none")

    page.evaluate(
        """(url) => htmx.ajax("GET", url, {target: "#player-status", swap: "none"})""",
        f"{live_server.url}{reverse('learner_interface:courses')}",
    )
    held[0].continue_()
    step = "outline link step arrived"
    expect(page.get_by_role("heading", name="Alpha Two", level=1), step).to_be_visible()
    expect(page.locator("#main-content"), step).to_be_focused()
    expect(page.locator("[data-busy]"), step).to_have_count(0)
    expect(main, step).not_to_have_attribute("aria-busy", "true")
    expect(page.locator("#player-status"), step).to_have_text("")
    page.unroute(PARTED_COURSE_URL)

    page.set_viewport_size({"width": 375, "height": 812})
    held = _hold_boosted_requests(page)
    page.get_by_role("button", name="Open course outline").click()
    step = "busy outline link on a phone"
    with page.expect_request(PARTED_COURSE_URL):
        outline.get_by_role("link", name="Alpha One").click()
    expect(outline, step).to_be_hidden()
    expect(main, step).to_have_css("animation-name", "pulse")
    expect(main, step).not_to_have_css("opacity", "1")

    held[0].continue_()
    step = "phone outline step arrived"
    expect(page.get_by_role("heading", name="Alpha One", level=1), step).to_be_visible()
    expect(main, step).to_have_css("animation-name", "none")
    expect(main, step).to_have_css("opacity", "1")
    page.unroute(PARTED_COURSE_URL)

    held = _hold_boosted_requests(page)
    next_control = page.locator(
        "#interface-main [hx-sync] button, #interface-main [hx-sync] a"
    ).last
    step = "busy Next on a phone"
    with page.expect_request(PARTED_COURSE_URL):
        next_control.click()
    expect(main, step).to_have_attribute("aria-busy", "true")
    expect(main.locator("[data-busy]"), step).to_have_count(1)
    expect(main, step).to_have_css("animation-name", "none")
    expect(main, step).to_have_css("opacity", "1")
    held[0].abort()
    page.unroute(PARTED_COURSE_URL)


def test_learner_steps_through_a_course_and_the_outline_keeps_up(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    page = logged_in_page
    course = _parted_course(logged_in_user)
    # Installed at document start, so the listener survives every boosted swap.
    page.add_init_script(HTMX_ERROR_RECORDER)
    page.goto(_item_url(live_server, course, 1))
    page.wait_for_load_state()
    assert page.evaluate("typeof window.htmx") == "object", "htmx loaded"

    _assert_next_shows_busy_until_its_request_ends(page)
    # The failed and aborted requests above fired htmx error events of their own.
    page.evaluate("window.__htmxErrors = []")
    page.evaluate("window.__noReload = true")
    _assert_the_outline_follows_next_and_previous(page, live_server, course)
    _assert_a_step_swaps_only_the_changed_outline_rows(page, live_server, course)
    _assert_an_outline_link_shows_busy_until_its_step_arrives(page, live_server)

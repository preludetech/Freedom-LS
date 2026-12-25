"""Browser flow for the longer audio clip widget (``c-audio-clip``)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, Request, Route, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site
from django.core.files.uploadedfile import SimpleUploadedFile

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    FileFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, File
from freedom_ls.learner_interface.tests.playwright.helpers import form_item_url
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

FIXTURES = Path(__file__).parent / "fixtures"
TONE_MP3 = FIXTURES / "tone_30s.mp3"
BEEP_MP3 = FIXTURES / "beep.mp3"

FIRST_CLIP = "Dialogue one"
SECOND_CLIP = "Dialogue two"
THIRD_CLIP = "Dialogue three"
TRANSCRIPT = "Anna: Good morning. Ben: Good morning, how are you?"
LOAD_ERROR = "This audio couldn't load."


def _audio_file(name: str, source: Path, duration_seconds: float | None) -> None:
    FileFactory(
        file_path=f"audio/{name}.mp3",
        file=SimpleUploadedFile(
            f"{name}.mp3", source.read_bytes(), content_type="audio/mpeg"
        ),
        file_type=File.FileType.AUDIO,
        mime_type="audio/mpeg",
        duration_seconds=duration_seconds,
    )


def _clip_course(user: User, third_clip_duration: float | None = None) -> Course:
    """A free course whose one topic holds three clips and one speak button.

    The third clip's stored duration is ``third_clip_duration``, null by default.
    """
    course: Course = CourseFactory(
        title="Clip Course",
        slug="clip-course",
        file_path="courses/clip/course.md",
        access_config={"access_type": "free"},
    )
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    _audio_file("one", TONE_MP3, 30.0)
    _audio_file("two", TONE_MP3, 30.0)
    _audio_file("three", TONE_MP3, third_clip_duration)
    _audio_file("beep", BEEP_MP3, None)
    content = (
        f'<c-audio-clip src="audio/one.mp3" title="{FIRST_CLIP}">\n\n{TRANSCRIPT}\n\n'
        "</c-audio-clip>\n\n"
        f'<c-audio-clip src="audio/two.mp3" title="{SECOND_CLIP}"></c-audio-clip>\n\n'
        f'<c-audio-clip src="audio/three.mp3" title="{THIRD_CLIP}"></c-audio-clip>\n\n'
        '<c-audio src="audio/beep.mp3" label="Beep"></c-audio>'
    )
    topic = TopicFactory(title="Clip Topic", slug="clip-topic", content=content)
    ContentCollectionItemFactory(collection_object=course, child_object=topic, order=0)
    return course


def _seek_bar(page: Page, title: str = FIRST_CLIP) -> Locator:
    return page.get_by_role("slider", name=f"Seek {title}")


def _elapsed(page: Page, title: str = FIRST_CLIP) -> Locator:
    return page.get_by_role("group", name=title).locator("[x-text='elapsedText']")


def _serve_with_ranges(route: Route) -> None:
    """Answer a media request the way a real media server does, honouring Range.

    The live server's static handler ignores Range, so a seek past the buffered
    part of the file cannot be satisfied without this. The route sits on the
    audio endpoint and answers with the file itself: a browser does not route
    the redirect's target.
    """
    body = TONE_MP3.read_bytes()
    requested = route.request.headers.get("range")
    headers = {"Content-Type": "audio/mpeg", "Accept-Ranges": "bytes"}
    if requested is None:
        route.fulfill(status=200, headers=headers, body=body)
        return
    start_text, _, end_text = requested.removeprefix("bytes=").partition("-")
    start = int(start_text)
    end = int(end_text) if end_text else len(body) - 1
    headers["Content-Range"] = f"bytes {start}-{end}/{len(body)}"
    route.fulfill(status=206, headers=headers, body=body[start : end + 1])


def _serve_without_ranges(route: Route) -> None:
    """Answer every media request with the whole file as a plain 200, ignoring Range."""
    route.fulfill(
        status=200,
        headers={"Content-Type": "audio/mpeg"},
        body=TONE_MP3.read_bytes(),
    )


def _to_seconds(clock: str) -> int:
    minutes, seconds = clock.split(":")
    return int(minutes) * 60 + int(seconds)


def _transcript_toggle(page: Page, title: str = FIRST_CLIP) -> Locator:
    return page.get_by_role("group", name=title).get_by_role(
        "button", name=re.compile("transcript$")
    )


def _assert_vertically_centred(inner: Locator, outer: Locator, step: str) -> None:
    inner_box = inner.bounding_box()
    outer_box = outer.bounding_box()
    assert inner_box, step
    assert outer_box, step
    inner_middle = inner_box["y"] + inner_box["height"] / 2
    outer_middle = outer_box["y"] + outer_box["height"] / 2
    assert abs(inner_middle - outer_middle) <= 1, step


def _play_button(page: Page, title: str = FIRST_CLIP) -> Locator:
    # A failed clip's button is renamed, so this locator only finds a working one.
    return page.get_by_role("button", name=f"Play {title}")


def _play_and_pause_without_loading_audio_first(page: Page, url: str) -> None:
    requested: list[str] = []

    def record(request: Request) -> None:
        requested.append(request.url)

    page.on("request", record)
    page.goto(url)
    play = _play_button(page)
    elapsed = _elapsed(page)

    expect(play, "a clip starts paused").to_have_attribute("aria-pressed", "false")
    assert not [
        url for url in requested if "/content/audio/" in url or "/media/" in url
    ], "no audio is requested at page load"
    page.remove_listener("request", record)

    play.click()
    expect(play, "Play starts the clip").to_have_attribute("aria-pressed", "true")
    expect(
        play.locator("[data-icon='media_pause']"), "a playing clip offers Pause"
    ).to_be_visible()
    expect(elapsed, "the elapsed time moves").not_to_have_text("0:00")

    play.click()
    expect(play, "Pause stops the clip").to_have_attribute("aria-pressed", "false")
    expect(
        play.locator("[data-icon='media_play']"), "a paused clip offers Play"
    ).to_be_visible()


def _open_and_close_the_transcript(page: Page) -> None:
    toggle = _transcript_toggle(page)
    text = page.get_by_text(TRANSCRIPT)

    expect(toggle, "the transcript starts closed").to_have_text("Show transcript")
    expect(toggle, "the transcript starts closed").to_have_attribute(
        "aria-expanded", "false"
    )
    expect(text, "the transcript starts hidden").to_be_hidden()

    # The toggle and the panel must agree on one id.
    controlled = toggle.get_attribute("aria-controls")
    assert controlled, "the transcript toggle names the panel it controls"
    panel = page.locator(f"[id='{controlled}']")
    expect(panel, "the controlled panel exists once").to_have_count(1)
    expect(panel, "the controlled panel holds the transcript").to_contain_text(
        TRANSCRIPT
    )

    toggle.click()
    expect(toggle, "the toggle offers to hide").to_have_text("Hide transcript")
    expect(toggle, "the toggle says it is open").to_have_attribute(
        "aria-expanded", "true"
    )
    expect(text, "the transcript opens").to_be_visible()

    toggle.click()
    expect(toggle, "the toggle says it is closed").to_have_attribute(
        "aria-expanded", "false"
    )
    expect(text, "the transcript closes").to_be_hidden()


def _check_the_transcript_chevron_lines_up_with_the_title(page: Page) -> None:
    title = page.get_by_role("group", name=FIRST_CLIP).locator(
        "[x-bind\\:id=\"$id('audio-clip-title')\"]"
    )
    chevron = _transcript_toggle(page).locator("[data-icon='dropdown']")

    title_box = title.bounding_box()
    chevron_box = chevron.bounding_box()

    assert title_box, "the clip title is on the page"
    assert chevron_box, "the transcript chevron is on the page"
    assert abs(chevron_box["x"] - title_box["x"]) <= 1, (
        "the transcript chevron lines up with the clip title"
    )


def _enable_the_seek_bar_of_a_clip_with_no_stored_duration(page: Page) -> None:
    seek = _seek_bar(page, THIRD_CLIP)
    group = page.get_by_role("group", name=THIRD_CLIP)
    play = _play_button(page, THIRD_CLIP)

    expect(seek, "a clip of unknown length cannot be seeked").to_be_disabled()
    expect(group, "a clip of unknown length shows no total").to_contain_text("--:--")

    play.click()
    expect(seek, "playing gives the seek bar a length").to_be_enabled()
    expect(group, "playing gives the clip a total").to_contain_text("0:30")

    play.click()
    expect(play, "the third clip pauses").to_have_attribute("aria-pressed", "false")


def _seek_by_keyboard_and_mouse(page: Page) -> None:
    seek = _seek_bar(page)
    elapsed = _elapsed(page)
    play = _play_button(page)

    # A seek before the first Play is kept and applied once the audio loads.
    seek.fill("10")
    expect(elapsed, "a seek before Play shows").to_have_text("0:10")
    play.click()
    expect(play, "the seeked clip plays").to_have_attribute("aria-pressed", "true")
    expect(elapsed, "the seeked clip plays").not_to_have_text("0:00")
    expect(elapsed, "playback starts from the earlier seek").not_to_have_text(
        re.compile(r"0:0\d")
    )
    play.click()
    expect(play, "the seeked clip pauses").to_have_attribute("aria-pressed", "false")

    # Seeking while paused stays paused, and the slider speaks the time.
    seek.focus()
    seek.press("Home")
    expect(elapsed, "Home seeks to the start").to_have_text("0:00")
    seek.press("ArrowRight")
    expect(elapsed, "ArrowRight seeks five seconds on").to_have_text("0:05")
    seek.press("ArrowRight")
    expect(elapsed, "ArrowRight seeks five seconds on again").to_have_text("0:10")
    seek.press("ArrowLeft")
    expect(elapsed, "ArrowLeft seeks five seconds back").to_have_text("0:05")
    expect(seek, "the slider speaks the time").to_have_attribute(
        "aria-valuetext", "5 seconds of 30 seconds"
    )
    seek.press("End")
    expect(elapsed, "End seeks to the end").to_have_text("0:30")
    expect(play, "seeking by key stays paused").to_have_attribute(
        "aria-pressed", "false"
    )

    seek.press("Home")
    box = seek.bounding_box()
    assert box is not None, "the seek bar is on the page"
    page.mouse.click(box["x"] + box["width"] - 2, box["y"] + box["height"] / 2)
    expect(elapsed, "a click at the right edge reaches the end").to_have_text(
        re.compile(r"0:(29|30)")
    )
    expect(play, "seeking by mouse stays paused").to_have_attribute(
        "aria-pressed", "false"
    )


def _play_past_the_end_and_replay(page: Page) -> None:
    play = _play_button(page)

    _seek_bar(page).fill("28")
    play.click()

    expect(play, "the clip stops at its end").to_have_attribute(
        "aria-pressed", "false", timeout=10_000
    )
    expect(_elapsed(page), "an ended clip returns to the start").to_have_text("0:00")
    expect(
        play.locator("[data-icon='media_play']"), "an ended clip offers Play"
    ).to_be_visible()

    play.click()
    expect(play, "an ended clip plays again").to_have_attribute("aria-pressed", "true")


def _cancel_a_drag_while_the_clip_plays(page: Page) -> None:
    """A drag can end without a change event, such as a touch turned into a scroll.

    Takes clip one playing from near the start, and leaves it paused.
    """
    play = _play_button(page)

    _seek_bar(page).evaluate(
        """seek => {
            seek.value = "25";
            seek.dispatchEvent(new Event("input", { bubbles: true }));
            seek.dispatchEvent(new PointerEvent("pointercancel", { bubbles: true }));
        }"""
    )

    expect(
        _elapsed(page), "the bar follows the audio after a cancelled drag"
    ).to_have_text(re.compile(r"0:0\d"), timeout=5_000)
    expect(play, "a cancelled drag leaves the clip playing").to_have_attribute(
        "aria-pressed", "true"
    )
    play.click()
    expect(play, "the dragged clip pauses").to_have_attribute("aria-pressed", "false")


def _play_one_thing_at_a_time(page: Page) -> None:
    play_a = _play_button(page)
    play_b = _play_button(page, SECOND_CLIP)
    speak = page.get_by_role("button", name="Beep")

    play_a.click()
    expect(play_a, "clip one plays").to_have_attribute("aria-pressed", "true")
    expect(_elapsed(page), "clip one moves").not_to_have_text("0:00")
    play_a.click()
    expect(play_a, "clip one pauses").to_have_attribute("aria-pressed", "false")
    paused_at = _elapsed(page).inner_text()

    play_b.click()
    expect(play_b, "clip two plays").to_have_attribute("aria-pressed", "true")
    expect(play_a, "clip one stays paused").to_have_attribute("aria-pressed", "false")
    # Read once clip two's time has moved, so a clip one still counting would show.
    expect(_elapsed(page, SECOND_CLIP), "clip two moves").not_to_have_text("0:00")
    assert _elapsed(page).inner_text() == paused_at, (
        "paused clip one keeps its place while clip two plays"
    )

    speak.click()
    expect(speak, "the speak button plays").to_have_attribute("aria-pressed", "true")
    expect(play_b, "the speak button pauses clip two").to_have_attribute(
        "aria-pressed", "false"
    )
    held = _elapsed(page, SECOND_CLIP).inner_text()
    assert held != "0:00", "clip two keeps the time it reached"

    play_a.click()
    expect(play_a, "clip one resumes").to_have_attribute("aria-pressed", "true")
    expect(speak, "a clip stops the speak button").to_have_attribute(
        "aria-pressed", "false"
    )
    expect(
        speak.locator("[data-icon='audio_play']"), "the speak button offers play"
    ).to_be_visible()
    expect(_elapsed(page), "clip one moves on from its place").not_to_have_text(
        paused_at
    )
    # A second change means a whole second has played, long enough for a clip two
    # still counting to show.
    expect(_elapsed(page), "clip one keeps moving").not_to_have_text(
        _elapsed(page).inner_text()
    )
    assert _to_seconds(_elapsed(page).inner_text()) > _to_seconds(paused_at), (
        "clip one resumes from where it paused, never from the start"
    )
    assert _elapsed(page, SECOND_CLIP).inner_text() == held, (
        "paused clip two keeps its place while clip one plays"
    )

    speak.click()
    expect(play_a, "the speak button stops a playing clip").to_have_attribute(
        "aria-pressed", "false"
    )
    expect(
        play_a.locator("[data-icon='media_play']"), "the stopped clip offers Play"
    ).to_be_visible()
    expect(speak, "the speak button takes over").to_have_attribute(
        "aria-pressed", "true"
    )

    play_a.click()
    expect(play_a, "the clip takes over again").to_have_attribute(
        "aria-pressed", "true"
    )
    expect(speak, "the clip stops the speak button again").to_have_attribute(
        "aria-pressed", "false"
    )
    play_a.click()
    expect(play_a, "clip one is left paused").to_have_attribute("aria-pressed", "false")


def _fit_every_viewport_with_the_transcript_open(page: Page) -> None:
    toggle = _transcript_toggle(page)
    text = page.get_by_text(TRANSCRIPT)
    toggle.click()
    expect(text, "the transcript opens before resizing").to_be_visible()

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        expect(_seek_bar(page), f"the seek bar shows at {viewport}").to_be_visible()
        assert_no_horizontal_overflow(page)

    toggle.click()
    expect(text, "the transcript closes after resizing").to_be_hidden()


def _open_the_transcript_at_once_with_reduced_motion(page: Page) -> None:
    page.emulate_media(reduced_motion="reduce")
    toggle = _transcript_toggle(page)
    text = page.get_by_text(TRANSCRIPT)

    toggle.click()

    # Alpine sets the open height two frames after the click, too soon for an
    # animated height to have arrived. No auto-waiting past that.
    page.evaluate(
        "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))"
    )
    assert text.is_visible(), "with reduced motion the transcript shows at once"
    height = text.evaluate("el => el.parentElement.getBoundingClientRect().height")
    assert height >= text.evaluate("el => el.parentElement.scrollHeight"), (
        "with reduced motion the transcript is at full height at once"
    )

    toggle.click()
    expect(text, "the transcript closes with reduced motion").to_be_hidden()
    page.emulate_media(reduced_motion="null")


def _seek_by_touch(
    browser: Browser, live_server: LiveServer, user: User, url: str
) -> None:
    context = browser.new_context(has_touch=True)
    page = context.new_page()
    sign_in(page, live_server, user)
    page.route("**/content/audio/**", _serve_with_ranges)
    page.goto(url)
    seek = _seek_bar(page)

    box = seek.bounding_box()
    assert box is not None, "the seek bar is on the touch page"
    page.touchscreen.tap(box["x"] + box["width"] - 2, box["y"] + box["height"] / 2)

    expect(_elapsed(page), "a tap at the right edge reaches the end").to_have_text(
        re.compile(r"0:(29|30)")
    )
    context.close()


def test_a_learner_listens_to_the_clips_of_a_topic(
    live_server: LiveServer,
    live_server_site: Site,
    mock_site_context: object,
    browser: Browser,
    logged_in_page: Page,
    logged_in_user: User,
) -> None:
    page = logged_in_page
    course = _clip_course(logged_in_user)
    url = form_item_url(live_server, course, "view_course_item")

    _play_and_pause_without_loading_audio_first(page, url)

    # Loading again gives fresh audio elements, which the seek steps need routed.
    page.route("**/content/audio/**", _serve_with_ranges)
    page.goto(url)
    # Toggling the transcript turns the chevron, so its place is read before that.
    _check_the_transcript_chevron_lines_up_with_the_title(page)
    _open_and_close_the_transcript(page)
    _enable_the_seek_bar_of_a_clip_with_no_stored_duration(page)
    _seek_by_keyboard_and_mouse(page)
    _play_past_the_end_and_replay(page)
    _cancel_a_drag_while_the_clip_plays(page)
    _play_one_thing_at_a_time(page)
    _fit_every_viewport_with_the_transcript_open(page)
    _open_the_transcript_at_once_with_reduced_motion(page)
    _seek_by_touch(browser, live_server, logged_in_user, url)


def _fail_to_load_and_offer_a_retry(page: Page) -> None:
    group = page.get_by_role("group", name=FIRST_CLIP)
    play = _play_button(page)
    try_again = page.get_by_role("button", name=f"Try again: {FIRST_CLIP}")
    status = group.get_by_role("status")

    _assert_vertically_centred(play, group, "the first play button is centred")
    _assert_vertically_centred(
        _play_button(page, SECOND_CLIP),
        page.get_by_role("group", name=SECOND_CLIP),
        "the play button of a clip without a transcript is centred",
    )

    _seek_bar(page).fill("10")
    play.click()

    expect(status, "a clip that cannot load says so").to_have_text(LOAD_ERROR)
    # The seek row leaves with a transition; measure once the card has settled.
    expect(_seek_bar(page), "a failed clip hides its seek bar").to_be_hidden()
    expect(try_again, "a failed clip offers a retry").to_be_enabled()
    expect(
        try_again.locator("[data-icon='retry']"), "the retry button shows its icon"
    ).to_be_visible()
    expect(
        page.get_by_role("button", name="Try again", exact=True),
        "the retry button names its clip",
    ).to_have_count(0)
    _assert_vertically_centred(try_again, group, "the retry button is centred")

    # Opening the transcript below leaves the button where it was.
    before = try_again.bounding_box()
    toggle = _transcript_toggle(page)
    toggle.click()
    expect(
        page.get_by_text(TRANSCRIPT), "the transcript opens on a failed clip"
    ).to_be_visible()
    assert try_again.bounding_box() == before, (
        "opening the transcript leaves the retry button in place"
    )
    toggle.click()
    expect(
        page.get_by_text(TRANSCRIPT), "the transcript closes on a failed clip"
    ).to_be_hidden()


def _announce_the_error_again_when_a_retry_fails(page: Page) -> None:
    status = page.get_by_role("group", name=FIRST_CLIP).get_by_role("status")
    try_again = page.get_by_role("button", name=f"Try again: {FIRST_CLIP}")

    try_again.click()

    expect(status, "a second failure is announced").to_have_text(LOAD_ERROR)
    expect(try_again, "a second failure still offers a retry").to_be_visible()


def _retry_from_where_the_clip_was(page: Page) -> None:
    status = page.get_by_role("group", name=FIRST_CLIP).get_by_role("status")

    page.get_by_role("button", name=f"Try again: {FIRST_CLIP}").click()

    expect(_play_button(page), "the retry plays the clip").to_have_attribute(
        "aria-pressed", "true"
    )
    expect(status, "the error clears on a good retry").to_have_text("")
    expect(_elapsed(page), "the retry keeps the position").not_to_have_text(
        re.compile(r"0:0\d")
    )
    assert _to_seconds(_elapsed(page).inner_text()) >= 10, (
        "the retry plays from the saved position"
    )


def test_a_clip_that_cannot_load_shows_an_error_and_retries(
    live_server: LiveServer,
    live_server_site: Site,
    mock_site_context: object,
    logged_in_page: Page,
    logged_in_user: User,
) -> None:
    page = logged_in_page
    course = _clip_course(logged_in_user)
    page.route("**/content/audio/**", lambda route: route.abort())
    page.goto(form_item_url(live_server, course, "view_course_item"))

    _fail_to_load_and_offer_a_retry(page)
    _announce_the_error_again_when_a_retry_fails(page)

    page.unroute("**/content/audio/**")
    page.route("**/content/audio/**", _serve_with_ranges)
    _retry_from_where_the_clip_was(page)


def _drop_a_seek_made_before_play(page: Page) -> None:
    """A host that ignores Range leaves the file unseekable, so sound starts at 0:00.

    Once the whole file has loaded the seek can never land, and the bar shows
    where the sound really is rather than staying at the chosen point.
    """
    play = _play_button(page)

    _seek_bar(page).fill("20")
    play.click()

    expect(play, "the clip plays without range support").to_have_attribute(
        "aria-pressed", "true", timeout=10_000
    )
    expect(
        _elapsed(page), "a seek made before Play gives way to the sound"
    ).to_have_text(re.compile(r"0:0\d"), timeout=5_000)


def _keep_following_the_sound_after_a_seek_while_playing(page: Page) -> None:
    """A seek the host can never serve must not freeze the bar while sound plays."""
    expect(_elapsed(page), "the clip is under way").not_to_have_text("0:00")

    _seek_bar(page).fill("28")

    # Either the seek lands and the clip ends, or the bar goes back to following the audio.
    expect(_elapsed(page), "the bar does not stick at the seek").not_to_have_text(
        "0:28", timeout=5_000
    )


def test_a_clip_from_a_host_without_range_support_still_follows_the_sound(
    live_server: LiveServer,
    live_server_site: Site,
    mock_site_context: object,
    logged_in_page: Page,
    logged_in_user: User,
) -> None:
    page = logged_in_page
    course = _clip_course(logged_in_user)
    page.route("**/content/audio/**", _serve_without_ranges)
    page.goto(form_item_url(live_server, course, "view_course_item"))

    _drop_a_seek_made_before_play(page)
    _keep_following_the_sound_after_a_seek_while_playing(page)

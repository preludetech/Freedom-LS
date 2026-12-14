"""Plain helpers for Playwright flow tests (fixtures live in ``playwright_fixtures``)."""

from __future__ import annotations

import contextlib
import re
from collections.abc import Iterator

from playwright.sync_api import (
    ConsoleMessage,
    Locator,
    Page,
    Response,
    Route,
    ViewportSize,
    expect,
)
from playwright.sync_api import Error as PlaywrightError

# Phone, tablet and desktop widths a flow's layout checks run at.
QA_VIEWPORTS: tuple[ViewportSize, ...] = (
    {"width": 375, "height": 812},
    {"width": 768, "height": 1024},
    {"width": 1920, "height": 1080},
)


def assert_no_horizontal_overflow(page: Page) -> None:
    """The document is no wider than its viewport, once layout has settled."""
    page.wait_for_function("document.documentElement.scrollWidth <= window.innerWidth")


def assert_names_whole(table: Locator, column: int, subject: str, where: str) -> None:
    """Every person in a table column shows a whole name and email: no
    ellipsised text span in the 1-based ``column``'s cells.

    ``subject`` names the people in the failure message ("Learner") and
    ``where`` says at which viewport the check ran.
    """
    texts = table.locator(f"td:nth-child({column}) span.truncate")
    rows = table.locator("tbody tr").count()
    assert texts.count() >= rows, (
        f"Found {texts.count()} name and email texts in {rows} {subject} cells {where}"
    )
    clipped = texts.evaluate_all(
        """els => els.filter(s => s.scrollWidth - s.clientWidth > 1)
        .map(s => s.textContent.trim())"""
    )
    assert not clipped, f"{subject} text is cut off {where}: {clipped}"


# The left edge of what is drawn inside the elements a selector matches: text and
# anything with a border, background or replaced content. Empty wrappers are
# ignored, so a centred narrow column inside a wide wrapper reports the column.
_INK_LEFT = """(selector) => {
    let left = Infinity;
    const shown = (el) => {
        const style = getComputedStyle(el);
        const rect = el.getBoundingClientRect();
        return style.visibility !== "hidden" && rect.width > 0 && rect.height > 0;
    };
    const paints = (el) => {
        const style = getComputedStyle(el);
        return ["IMG", "svg", "INPUT", "BUTTON"].includes(el.tagName)
            || parseFloat(style.borderLeftWidth) > 0
            || parseFloat(style.borderTopWidth) > 0
            || !/rgba\\(.*,\\s*0\\)$|transparent/.test(style.backgroundColor);
    };
    for (const root of document.querySelectorAll(selector)) {
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
        for (let node = walker.currentNode; node; node = walker.nextNode()) {
            if (node.nodeType === Node.TEXT_NODE) {
                if (!node.textContent.trim() || !shown(node.parentElement)) continue;
                const range = document.createRange();
                range.selectNodeContents(node);
                for (const rect of range.getClientRects()) left = Math.min(left, rect.left);
            } else if (shown(node) && paints(node)) {
                left = Math.min(left, node.getBoundingClientRect().left);
            }
        }
    }
    return left;
}"""


def assert_header_lines_up_with_content(page: Page) -> None:
    """The content header (breadcrumbs, title) starts where the page's content starts."""
    header_left = page.evaluate(_INK_LEFT, "#interface-main > div:first-of-type")
    content_left = page.evaluate(_INK_LEFT, "#interface-main > :not(div:first-of-type)")
    assert abs(header_left - content_left) <= 2, (
        f"header starts at x={header_left}, content at x={content_left}"
    )


# Space left under a form's visible children: the form's content-box bottom minus the
# lowest bottom edge (margin included) among its children that generate a box.
_SPACE_BELOW_LAST_CHILD = """(form) => {
    const style = getComputedStyle(form);
    const contentBottom = form.getBoundingClientRect().bottom
        - parseFloat(style.paddingBottom) - parseFloat(style.borderBottomWidth);
    let lowest = -Infinity;
    for (const child of form.children) {
        if (getComputedStyle(child).display === "none") continue;
        const bottom = child.getBoundingClientRect().bottom
            + parseFloat(getComputedStyle(child).marginBottom);
        lowest = Math.max(lowest, bottom);
    }
    return contentBottom - lowest;
}"""


def assert_no_space_below_field_row(form: Locator) -> None:
    """The form's last visible child ends where the form's content box ends."""
    space = form.evaluate(_SPACE_BELOW_LAST_CHILD)
    assert abs(space) <= 1, f"{space}px of space under the form's last visible child"


# An element's computed colours as sRGB. Painting a colour on a 1x1 canvas and
# reading the pixel back makes the browser convert whatever notation the
# computed value uses (oklch(), color-mix(), color(srgb ...)) to 8-bit channels.
# The background is the element's fill and each ancestor's under it, painted over
# white, so a translucent fill resolves to the colour a reader sees.
_SRGB_COLOURS = """(el) => {
    const context = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
    context.canvas.width = 1;
    context.canvas.height = 1;
    const toRgb = () => Array.from(context.getImageData(0, 0, 1, 1).data.slice(0, 3));
    const paint = (colour) => {
        context.fillStyle = colour;
        context.fillRect(0, 0, 1, 1);
    };
    paint("white");
    paint(getComputedStyle(el).color);
    const color = toRgb();
    paint("white");
    const chain = [];
    for (let node = el; node; node = node.parentElement) chain.unshift(node);
    for (const node of chain) paint(getComputedStyle(node).backgroundColor);
    return { color, background: toRgb() };
}"""


def _relative_luminance(rgb: list[int]) -> float:
    """WCAG 2 relative luminance of an 8-bit sRGB colour."""
    red, green, blue = (
        channel / 255 / 12.92
        if channel / 255 <= 0.04045
        else ((channel / 255 + 0.055) / 1.055) ** 2.4
        for channel in rgb
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(text: Locator, background: Locator) -> float:
    """The WCAG contrast ratio of ``text``'s colour against ``background``'s fill."""
    foreground = _relative_luminance(text.evaluate(_SRGB_COLOURS)["color"])
    fill = _relative_luminance(background.evaluate(_SRGB_COLOURS)["background"])
    lighter, darker = max(foreground, fill), min(foreground, fill)
    return (lighter + 0.05) / (darker + 0.05)


# Every visible text node and control on the canvas with no box around it.
# A box is a card or boxed stat tile ([data-panel-box]); a raised surface
# (.panel-surface: a card, the header band, a dialog) counts too.
_LOOSE_CANVAS_CONTENT = """
() => {
    const boxed = (element) =>
        element.closest(
            "[data-panel-box], .panel-surface, dialog, template, script, style, noscript"
        ) !== null;
    const shown = (element) => {
        if (!element.checkVisibility({ visibilityProperty: true })) return false;
        const box = element.getBoundingClientRect();
        return box.width > 1 && box.height > 1;
    };
    const loose = [];
    for (const canvas of document.querySelectorAll(".panel-canvas")) {
        const walker = document.createTreeWalker(canvas, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
            const text = node.textContent.trim();
            const parent = node.parentElement;
            if (text && !boxed(parent) && shown(parent)) loose.push(text.slice(0, 80));
        }
        const controls = "button, a[href], input:not([type=hidden]), select, textarea, img, svg";
        for (const control of canvas.querySelectorAll(controls)) {
            if (boxed(control) || !shown(control)) continue;
            if (control.textContent.trim()) continue;
            loose.push(control.outerHTML.slice(0, 80));
        }
    }
    return [...new Set(loose)];
}
"""


def assert_canvas_holds_only_boxes(page: Page) -> None:
    """Nothing visible sits on the page canvas outside a box.

    A notice, a date line, a button or an empty state belongs inside the card
    it is about, never between or beside the cards.
    """
    loose = page.evaluate(_LOOSE_CANVAS_CONTENT)
    assert loose == [], f"content on the canvas outside any box: {loose}"


def assert_short_page_footer_at_viewport_bottom(page: Page) -> None:
    """On a page shorter than the screen the footer ends at the viewport's bottom.

    The document does not scroll, and the main canvas stretches down to the
    footer. The footer used to start just below the fold, so the page scrolled
    by the footer's height.
    """
    viewport_height = page.evaluate("window.innerHeight")
    scroll_height = page.evaluate("document.documentElement.scrollHeight")
    footer = page.locator("body > footer").bounding_box()
    main = page.locator("#interface-main").bounding_box()
    assert footer is not None
    assert main is not None
    assert scroll_height == viewport_height, (
        f"short page scrolls: scrollHeight {scroll_height}, viewport {viewport_height}"
    )
    assert round(footer["y"] + footer["height"]) == viewport_height, (
        f"footer bottom {footer['y'] + footer['height']} not at viewport {viewport_height}"
    )
    assert main["y"] + main["height"] >= footer["y"] - 1, (
        "main canvas stops above the footer"
    )


@contextlib.contextmanager
def no_console_errors(page: Page) -> Iterator[None]:
    """Fails the test if the page logged a console error or an uncaught
    exception while the block ran."""
    errors: list[str] = []

    def record(message: ConsoleMessage) -> None:
        if message.type == "error":
            errors.append(message.text)

    def record_exception(error: PlaywrightError) -> None:
        errors.append(str(error))

    page.on("console", record)
    page.on("pageerror", record_exception)
    try:
        yield
    finally:
        page.remove_listener("console", record)
        page.remove_listener("pageerror", record_exception)
    assert errors == [], errors


CSRF_REFRESH_URL_GLOB = "**/accounts/csrf-token/"
# The page's empty toast region is also an alert, so a CSRF callout is picked by its marker.
CSRF_CALLOUT = "[data-htmx-csrf-failure]"


def _spoil_csrf_token(route: Route) -> None:
    # Django reads the form field before the header, so both are spoiled.
    body = route.request.post_data or ""
    route.continue_(
        headers={**route.request.headers, "x-csrftoken": "garbage"},
        post_data=re.sub(r"(csrfmiddlewaretoken=)[^&]*", r"\1garbage", body),
    )


def _is_csrf_retry(response: Response) -> bool:
    return response.request.headers.get("x-fls-csrf-retry") == "1"


def assert_csrf_failure_keeps_the_form(
    page: Page, form: Locator, field: Locator, submit: Locator, url_glob: str
) -> None:
    """A CSRF refusal the page's one retry cannot fix puts one alert in front
    of the form, keeps the typed value and does not reload the page; a repeat
    refusal replaces the alert; and when the cookie is gone and no fresh token
    can be fetched, the alert names cookies.

    The field must already hold its value. `url_glob` matches the form's POST.
    """
    value = field.input_value()
    page.evaluate("window.csrfFailureMarker = true")

    # Every request is spoiled, so the retry is refused as well.
    page.route(url_glob, _spoil_csrf_token)
    alert = page.get_by_role("alert").and_(page.locator(CSRF_CALLOUT))
    previous = form.locator("xpath=preceding-sibling::*[1]")
    for attempt in ("first", "repeat"):
        with page.expect_response(_is_csrf_retry):
            submit.click()
        expect(alert, f"{attempt} refusal: not exactly one alert").to_have_count(1)
        expect(previous).to_have_attribute("data-htmx-csrf-failure", "")
        expect(field, f"{attempt} refusal cleared the field").to_have_value(value)
        assert page.evaluate("window.csrfFailureMarker") is True, (
            f"{attempt} refusal reloaded the page"
        )
    expect(alert).not_to_contain_text("Allow cookies for this site")

    page.unroute(url_glob, _spoil_csrf_token)
    page.route(CSRF_REFRESH_URL_GLOB, lambda route: route.abort())
    page.context.clear_cookies(name="csrftoken")
    submit.click()
    expect(alert).to_contain_text("Allow cookies for this site")
    expect(alert).to_have_count(1)
    expect(field).to_have_value(value)
    assert page.evaluate("window.csrfFailureMarker") is True
    page.unroute(CSRF_REFRESH_URL_GLOB)


def assert_csrf_refusal_recovers(page: Page, submit: Locator, url_glob: str) -> None:
    """A CSRF refusal the page can fix is retried once with a fresh token and
    succeeds: no alert, no reload. The caller checks what was saved.

    `url_glob` matches the form's POST.
    """
    page.evaluate("window.csrfRetryMarker = true")
    page.route(url_glob, _spoil_csrf_token, times=1)
    with page.expect_response(_is_csrf_retry) as retried:
        submit.click()
    assert retried.value.status < 400, f"retry was refused: {retried.value.status}"
    expect(page.locator(CSRF_CALLOUT)).to_have_count(0)
    assert page.evaluate("window.csrfRetryMarker") is True, (
        "the retry reloaded the page"
    )

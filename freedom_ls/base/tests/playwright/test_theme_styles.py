"""What each theme's compiled stylesheet does to disabled and busy buttons, to
panel surfaces and, in First Class, to the position of a button's label."""

from __future__ import annotations

import base64
from collections.abc import Callable
from pathlib import Path

import pytest
from django_cotton.compiler_regex import CottonCompiler
from playwright.sync_api import Page, expect

from django.core.paginator import Paginator
from django.template import Context, Template

MIN_CONTRAST = 4.5
_cotton_compiler = CottonCompiler()

DISABLED_BUTTONS_MARKUP = """
<div id="buttons" style="background-color: var(--color-surface); padding: 1rem">
  <c-button id="primary" variant="primary" disabled="disabled">Primary</c-button>
  <c-button id="secondary" variant="secondary" disabled="disabled">Secondary</c-button>
  <c-button id="ghost" variant="ghost" disabled="disabled">Ghost</c-button>
  <c-button id="link" variant="link" disabled="disabled">Link</c-button>
  <c-button id="accent" variant="accent" disabled="disabled">Accent</c-button>
  <c-button id="success" variant="success" disabled="disabled">Success</c-button>
  <c-button id="error" variant="error" disabled="disabled">Error</c-button>
  <a id="aria-primary" class="btn btn-primary" aria-disabled="true">Aria disabled</a>
</div>
"""

# One button per way a c-button turns busy: a script marks it, a script marks its
# container, htmx sends its form's request, htmx sends its own request.
BUSY_BUTTONS_MARKUP = """
<div style="background-color: var(--color-surface); padding: 1rem">
  <c-button id="busy-primary" loading="true" data-busy>Next</c-button>
  <c-button id="busy-secondary" variant="secondary" loading="true" data-busy>Previous</c-button>
  <div data-busy><c-button id="busy-container" loading="true">Next</c-button></div>
  <form class="htmx-request">
    <c-button id="busy-form" loading="true">Save</c-button>
    <c-button id="live-in-busy-form">Cancel</c-button>
  </form>
  <c-button id="busy-own-request" loading="true" class="htmx-request">Save</c-button>
  <c-button id="live" loading="true">Next</c-button>
</div>
"""
BUSY_BUTTON_IDS = [
    "busy-primary",
    "busy-secondary",
    "busy-container",
    "busy-form",
    "busy-own-request",
]
BUTTON_IDS = [
    "primary",
    "secondary",
    "ghost",
    "link",
    "accent",
    "success",
    "error",
    "aria-primary",
]

# Computed colours of one button, with transparent backgrounds resolved to the
# first opaque ancestor background, as [r, g, b] triples. Running colour
# transitions are finished first so the read is the settled value.
READ_COLOURS = """
(id) => {
    document.getAnimations()
        .filter((animation) => animation instanceof CSSTransition)
        .forEach((transition) => transition.finish());
    // Painted, not parsed: a color-mix() token computes to an oklab() string.
    const parse = (value) => {
        const context = document.createElement("canvas").getContext("2d");
        context.fillStyle = value;
        context.fillRect(0, 0, 1, 1);
        const [r, g, b, alpha] = context.getImageData(0, 0, 1, 1).data;
        return { rgb: [r, g, b], alpha: alpha / 255 };
    };
    const el = document.getElementById(id);
    const text = parse(getComputedStyle(el).color).rgb;
    let node = el;
    let background = null;
    while (node && !background) {
        const bg = parse(getComputedStyle(node).backgroundColor);
        if (bg.alpha === 1) background = bg.rgb;
        node = node.parentElement;
    }
    return {
        text,
        background: background || [255, 255, 255],
        raw: getComputedStyle(el).backgroundColor,
        cursor: getComputedStyle(el).cursor,
    };
}
"""


def _luminance(rgb: list[float]) -> float:
    channels = [c / 255 for c in rgb]
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(foreground: list[float], background: list[float]) -> float:
    lighter, darker = sorted(
        (_luminance(foreground), _luminance(background)), reverse=True
    )
    return (lighter + 0.05) / (darker + 0.05)


# A single page, so both arrows of the section pager are disabled.
DISABLED_PAGER_MARKUP = """
<c-section-pagination :page_obj="page_obj" nav_label="Courses pages" />
"""


def _render(markup: str, context: dict[str, object] | None = None) -> str:
    processed = _cotton_compiler.process(markup)
    return Template(processed).render(Context(context or {}))


# A themed panel, and one probe per neutral surface token.
SURFACE_MARKUP = """
<div id="panel" class="panel-surface">content</div>
<div id="probe-surface" style="background-color: var(--color-surface)"></div>
<div id="probe-surface-2" style="background-color: var(--color-surface-2)"></div>
"""
WHITE = "rgb(255, 255, 255)"

_BACKGROUND = "(el) => getComputedStyle(el).backgroundColor"

_VARIANTS = ["primary", "secondary", "ghost", "link", "accent", "success", "error"]
_FIXTURE_FONT = Path(__file__).parents[1] / "fonts/DMSans-SemiBold.ttf"


def _font_base64() -> str:
    return base64.b64encode(_FIXTURE_FONT.read_bytes()).decode()


def _button(variant: str, extra: str = "") -> str:
    return (
        f'<button class="btn btn-{variant} {extra}" data-variant="{variant}">'
        f'<span class="label">Save changes</span></button>'
    )


def _fixture_page() -> str:
    default = "".join(_button(v) for v in _VARIANTS)
    small = "".join(_button(v, "btn-sm") for v in _VARIANTS)
    in_table = "".join(_button(v) for v in _VARIANTS)
    in_footer = "".join(_button(v) for v in _VARIANTS)
    return f"""
    <div id="default">{default}</div>
    <div id="small">{small}</div>
    <table class="panel-data-table"><tbody><tr><td id="table">{in_table}</td></tr></tbody></table>
    <div data-modal-footer id="footer">{in_footer}</div>
    """


_MEASURE_LABEL_OFFSETS = """(containerId) => {
    const canvas = document.createElement("canvas").getContext("2d");
    return [...document.querySelectorAll(`#${containerId} .btn`)].map((button) => {
        const label = button.querySelector(".label");
        const probe = document.createElement("span");
        probe.style.cssText = "display: inline-block; height: 0; width: 0";
        label.appendChild(probe);
        const baseline = probe.getBoundingClientRect().bottom;
        probe.remove();
        const style = getComputedStyle(label);
        canvas.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
        const capHeight = canvas.measureText("H").actualBoundingBoxAscent;
        const box = button.getBoundingClientRect();
        return {
            variant: button.dataset.variant,
            offset: baseline - capHeight / 2 - (box.top + box.height / 2),
        };
    });
}"""

_CONTAINERS = ("default", "small", "table", "footer")


def _label_problems(page: Page) -> list[str]:
    """Buttons whose label's cap-height centre is over 1px from the button's centre."""
    problems = []
    for container in _CONTAINERS:
        for result in page.evaluate(_MEASURE_LABEL_OFFSETS, container):
            if abs(result["offset"]) > 1:
                problems.append(
                    f"{container}/{result['variant']} label off centre "
                    f"by {result['offset']:.2f}px"
                )
    return problems


def _themed_fixture_html() -> str:
    pager = _render(
        DISABLED_PAGER_MARKUP, {"page_obj": Paginator(["course"], 1).page(1)}
    )
    return (
        _render(DISABLED_BUTTONS_MARKUP)
        + _render(BUSY_BUTTONS_MARKUP)
        + pager
        + SURFACE_MARKUP
    )


def _check_disabled_labels_are_readable(page: Page) -> None:
    ratios = {
        button_id: _contrast(colours["text"], colours["background"])
        for button_id in BUTTON_IDS
        for colours in [page.evaluate(READ_COLOURS, button_id)]
    }
    unreadable = {
        name: round(ratio, 2) for name, ratio in ratios.items() if ratio < MIN_CONTRAST
    }
    assert unreadable == {}, "disabled button labels with too little contrast"


def _check_disabled_buttons_show_the_not_allowed_cursor(page: Page) -> None:
    cursors = {
        button_id: page.evaluate(READ_COLOURS, button_id)["cursor"]
        for button_id in BUTTON_IDS
    }
    assert set(cursors.values()) == {"not-allowed"}, f"disabled cursors: {cursors}"


def _check_disabled_fill_differs_from_the_neutral_surfaces(page: Page) -> None:
    disabled = page.evaluate(READ_COLOURS, "primary")["background"]
    for surface_id in ("probe-surface", "probe-surface-2"):
        surface = page.evaluate(READ_COLOURS, surface_id)["background"]
        assert disabled != surface, f"disabled fill is the {surface_id} colour"


def _check_busy_buttons_look_disabled(page: Page) -> None:
    disabled = page.evaluate(READ_COLOURS, "primary")
    live = page.evaluate(READ_COLOURS, "live")

    assert disabled != live, "a live button looks disabled"
    for button_id in BUSY_BUTTON_IDS:
        assert page.evaluate(READ_COLOURS, button_id) == disabled, (
            f"busy button {button_id} does not look disabled"
        )
        expect(
            page.locator(f"#{button_id} [data-loading-label]"),
            f"busy button {button_id} shows no loading label",
        ).to_be_visible()
    # A button with no spinner to show stays live while its form is busy.
    assert page.evaluate(READ_COLOURS, "live-in-busy-form") == live, (
        "a button without a spinner looks busy with its form"
    )


def _check_disabled_pager_arrows_are_not_faded(page: Page) -> None:
    """The shared muted colours mark them; an opacity fade on top washes them out."""
    arrows = page.locator('nav [aria-disabled="true"]')

    expect(arrows, "disabled pager arrows").to_have_count(2)
    for arrow in arrows.all():
        expect(arrow, "a disabled pager arrow is faded").to_have_css("opacity", "1")


def _check_panel_surface(page: Page, theme_slug: str) -> None:
    """A theme's own `.panel-surface` rule wins over the framework stylesheet."""
    panel = page.locator("#panel").evaluate(_BACKGROUND)
    surface = page.locator("#probe-surface").evaluate(_BACKGROUND)

    if theme_slug == "first_class":
        assert (panel, surface != WHITE) == (WHITE, True), (
            f"First Class panel {panel} is not white over surface token {surface}"
        )
    else:
        assert panel == surface, f"panel {panel} is not the surface token {surface}"


def _check_hover_leaves_disabled_colours(page: Page) -> None:
    changed = []
    for button_id in BUTTON_IDS:
        before = page.evaluate(READ_COLOURS, button_id)
        page.locator(f"#{button_id}").hover(force=True)
        after = page.evaluate(READ_COLOURS, button_id)
        if before != after:
            changed.append(button_id)

    assert changed == [], "disabled buttons that change colour on hover"


def _check_button_labels_are_centred(page: Page, css: str) -> None:
    page.set_content(_fixture_page())
    page.add_style_tag(content=css)
    page.evaluate("document.fonts.ready")
    assert _label_problems(page) == [], "button labels with the fallback font"

    page.add_style_tag(
        content='@font-face { font-family: "DM Sans"; font-weight: 100 900; '
        f'src: url("data:font/ttf;base64,{_font_base64()}"); }}'
    )
    page.evaluate('document.fonts.load("600 14px \\"DM Sans\\"")')
    page.evaluate("document.fonts.ready")
    assert _label_problems(page) == [], "button labels with DM Sans"


@pytest.mark.playwright
@pytest.mark.parametrize("theme_slug", ["default", "first_class"])
def test_a_theme_styles_disabled_busy_buttons_and_panels(
    page: Page, theme_css: Callable[[str], str], theme_slug: str
) -> None:
    css = theme_css(theme_slug)
    page.set_content(_themed_fixture_html())
    page.add_style_tag(content=css)

    _check_disabled_labels_are_readable(page)
    _check_disabled_buttons_show_the_not_allowed_cursor(page)
    _check_disabled_fill_differs_from_the_neutral_surfaces(page)
    _check_busy_buttons_look_disabled(page)
    _check_disabled_pager_arrows_are_not_faded(page)
    _check_panel_surface(page, theme_slug)
    # Last, because it leaves the pointer resting on a button.
    _check_hover_leaves_disabled_colours(page)

    if theme_slug == "first_class":
        _check_button_labels_are_centred(page, css)

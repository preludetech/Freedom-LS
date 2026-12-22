"""A disabled `.btn` keeps its label readable and ignores hover, in every theme."""

from __future__ import annotations

import pytest
from django_cotton.compiler_regex import CottonCompiler
from playwright.sync_api import Page, expect

from django.core.paginator import Paginator
from django.template import Context, Template

from freedom_ls.base.tests.tailwind_build import build_fls_css_with_theme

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
    document.getAnimations().forEach((animation) => animation.finish());
    const parse = (value) => {
        const m = value.match(/[\\d.]+/g).map(Number);
        return { rgb: m.slice(0, 3), alpha: m.length > 3 ? m[3] : 1 };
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


@pytest.fixture
def fixture_html() -> str:
    pager = _render(
        DISABLED_PAGER_MARKUP, {"page_obj": Paginator(["course"], 1).page(1)}
    )
    return _render(DISABLED_BUTTONS_MARKUP) + pager


@pytest.fixture(params=["default", "first_class"])
def themed_page(
    request: pytest.FixtureRequest,
    page: Page,
    fixture_html: str,
    tmp_path_factory: pytest.TempPathFactory,
) -> Page:
    build_dir = tmp_path_factory.mktemp(f"{request.param}_build")
    (build_dir / "built.css").write_text(
        build_fls_css_with_theme(build_dir, request.param)
    )
    page.set_content(fixture_html)
    page.add_style_tag(path=str(build_dir / "built.css"))
    return page


@pytest.mark.playwright
def test_every_disabled_button_label_has_readable_contrast(themed_page: Page) -> None:
    ratios = {
        button_id: _contrast(colours["text"], colours["background"])
        for button_id in BUTTON_IDS
        for colours in [themed_page.evaluate(READ_COLOURS, button_id)]
    }

    unreadable = {
        name: round(ratio, 2) for name, ratio in ratios.items() if ratio < MIN_CONTRAST
    }
    assert unreadable == {}


@pytest.mark.playwright
def test_a_disabled_button_shows_the_not_allowed_cursor(themed_page: Page) -> None:
    cursors = {
        button_id: themed_page.evaluate(READ_COLOURS, button_id)["cursor"]
        for button_id in BUTTON_IDS
    }

    assert set(cursors.values()) == {"not-allowed"}


@pytest.mark.playwright
def test_hovering_a_disabled_button_does_not_change_its_colours(
    themed_page: Page,
) -> None:
    changed = []
    for button_id in BUTTON_IDS:
        before = themed_page.evaluate(READ_COLOURS, button_id)
        themed_page.locator(f"#{button_id}").hover(force=True)
        after = themed_page.evaluate(READ_COLOURS, button_id)
        if before != after:
            changed.append(button_id)

    assert changed == []


@pytest.mark.playwright
def test_disabled_pager_arrows_are_not_faded(themed_page: Page) -> None:
    """The shared muted colours mark them; an opacity fade on top washed them out."""
    arrows = themed_page.locator('nav [aria-disabled="true"]')

    expect(arrows).to_have_count(2)
    for arrow in arrows.all():
        expect(arrow).to_have_css("opacity", "1")

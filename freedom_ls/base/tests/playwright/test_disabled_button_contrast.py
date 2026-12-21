"""A disabled `.btn` keeps its label readable and ignores hover, in every theme."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page
from pytest_django.fixtures import SettingsWrapper

from django.template.loader import render_to_string

from freedom_ls.base.tests.tailwind_build import build_fls_css_with_theme

MIN_CONTRAST = 4.5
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


@pytest.fixture
def fixture_html(settings: SettingsWrapper) -> str:
    templates = Path(__file__).parent / "templates"
    settings.TEMPLATES[0]["DIRS"] = [templates]
    return render_to_string("disabled_buttons.html")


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

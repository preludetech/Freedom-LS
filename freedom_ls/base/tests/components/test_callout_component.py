"""Tests for the <c-callout /> cotton component."""

import lxml.html
import pytest
from django_cotton.compiler_regex import CottonCompiler
from lxml.html import HtmlElement

from django.template import Context, Template

_cotton_compiler = CottonCompiler()


def _render(template_string: str) -> str:
    return Template(_cotton_compiler.process(template_string)).render(Context())


def _box(template_string: str) -> HtmlElement:
    [box] = lxml.html.fromstring(f"<div>{_render(template_string)}</div>").xpath("./*")
    return box


def _svg_markup(box: HtmlElement) -> str:
    [svg] = box.xpath(".//svg")
    markup: str = lxml.html.tostring(svg, encoding="unicode")
    return markup


@pytest.mark.parametrize(
    ("tone", "role"),
    [("error", "alert"), ("success", "status"), ("info", None), ("warning", None)],
)
def test_callout_takes_its_name_icon_and_role_from_its_tone(
    tone: str, role: str | None
) -> None:
    box = _box(f'<c-callout tone="{tone}">Body</c-callout>')
    expected = _box(f'<div><c-icon name="{tone}" /></div>')

    assert box.get("data-tone") == tone
    assert box.get("role") == role
    [expected_path] = expected.xpath(".//svg//path")
    [svg] = box.xpath(".//svg")
    assert svg.get("aria-hidden") == "true"
    [path] = svg.xpath(".//path")
    assert path.get("d") == expected_path.get("d")
    assert not box.xpath(".//strong")


@pytest.mark.parametrize("attrs", ['tone="purple"', ""])
def test_callout_renders_as_info_for_an_unknown_or_missing_tone(attrs: str) -> None:
    box = _box(f"<c-callout {attrs}>Body</c-callout>")
    info = _box('<c-callout tone="info">Body</c-callout>')

    assert box.get("data-tone") == "info"
    assert _svg_markup(box) == _svg_markup(info)
    assert box.get("role") is None


@pytest.mark.parametrize("component", ["c-callout", "c-panel-callout"])
def test_a_passed_role_replaces_the_role_of_the_tone(component: str) -> None:
    html = _render(f'<{component} tone="error" role="status">Body</{component}>')

    assert html.count("role=") == 1
    assert 'role="status"' in html


def test_callout_title_is_a_strong_and_not_a_heading() -> None:
    box = _box('<c-callout tone="info" title="Heads up">Body</c-callout>')

    assert [s.text for s in box.xpath(".//strong")] == ["Heads up"]
    assert not box.xpath(".//h1|.//h2|.//h3|.//h4|.//h5|.//h6")


def test_callout_puts_a_passed_class_in_the_boxs_one_class_attribute() -> None:
    box = _box(
        '<c-callout tone="warning" class="mx-auto max-w-reading">Body</c-callout>'
    )

    assert {"mx-auto", "max-w-reading"} <= set(box.get("class").split())


def test_callout_puts_id_and_data_testid_on_the_box() -> None:
    box = _box(
        '<c-callout tone="info" id="note" data-testid="note-box">Body</c-callout>'
    )

    assert box.get("id") == "note"
    assert box.get("data-testid") == "note-box"

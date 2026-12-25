"""Tests for the shared <c-outcome-header /> cotton component."""

import re

import lxml.html
from django_cotton.compiler_regex import CottonCompiler

from django.template import Context, Template

_cotton_compiler = CottonCompiler()


def _render(template_string: str) -> str:
    processed = _cotton_compiler.process(template_string)
    return Template(processed).render(Context())


def test_a_success_header_has_an_h1_a_hidden_icon_and_no_line_without_a_slot() -> None:
    result = _render(
        '<c-outcome-header icon="success" tone="success" heading="Quiz passed" />'
    )

    [header] = lxml.html.fromstring(f"<div>{result}</div>").xpath("./*")
    assert header.get("data-tone") == "success"
    assert re.search(r"<h1[^>]*>\s*Quiz passed\s*</h1>", result)
    assert 'data-icon="success"' in result
    assert 'aria-hidden="true"' in result
    assert not re.search(r"<p[ >]", result)


def test_an_error_header_renders_its_slot_as_a_line_of_its_own() -> None:
    result = _render(
        '<c-outcome-header icon="error" tone="error" heading="Quiz failed">'
        "You needed 70% to pass."
        "</c-outcome-header>"
    )

    [header] = lxml.html.fromstring(f"<div>{result}</div>").xpath("./*")
    assert header.get("data-tone") == "error"
    [line] = header.xpath(".//p")
    assert line.text_content().strip() == "You needed 70% to pass."

"""Tests for the shared <c-outcome-header /> cotton component."""

import re

import lxml.html
import pytest
from django_cotton.compiler_regex import CottonCompiler

from django.template import Context, Template

_cotton_compiler = CottonCompiler()


def _render(template_string: str) -> str:
    processed = _cotton_compiler.process(template_string)
    return Template(processed).render(Context())


class TestOutcomeHeaderComponent:
    """Tests for the icon, heading and optional line of <c-outcome-header />."""

    def test_heading_is_wrapped_in_h1(self) -> None:
        result = _render(
            '<c-outcome-header icon="success" tone="success" heading="Quiz passed" />'
        )

        assert re.search(r"<h1[^>]*>\s*Quiz passed\s*</h1>", result)

    @pytest.mark.parametrize("tone", ["success", "error"])
    def test_the_header_names_its_tone(self, tone: str) -> None:
        result = _render(
            f'<c-outcome-header icon="{tone}" tone="{tone}" heading="Quiz" />'
        )

        [header] = lxml.html.fromstring(f"<div>{result}</div>").xpath("./*")
        assert header.get("data-tone") == tone

    def test_icon_is_hidden_from_assistive_technology(self) -> None:
        result = _render(
            '<c-outcome-header icon="success" tone="success" heading="Quiz passed" />'
        )

        assert 'data-icon="success"' in result
        assert 'aria-hidden="true"' in result

    def test_slot_renders_as_a_line_of_its_own(self) -> None:
        result = _render(
            '<c-outcome-header icon="error" tone="error" heading="Quiz failed">'
            "You needed 70% to pass."
            "</c-outcome-header>"
        )

        [line] = lxml.html.fromstring(f"<div>{result}</div>").xpath(".//p")
        assert line.text_content().strip() == "You needed 70% to pass."

    def test_no_line_is_rendered_without_a_slot(self) -> None:
        result = _render(
            '<c-outcome-header icon="success" tone="success" heading="Quiz passed" />'
        )

        assert not re.search(r"<p[ >]", result)

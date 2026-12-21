"""Tests for the shared <c-outcome-header /> cotton component."""

import re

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

    def test_success_tone_colours_the_icon(self) -> None:
        result = _render(
            '<c-outcome-header icon="success" tone="success" heading="Quiz passed" />'
        )

        assert re.search(r'<svg[^>]*class="[^"]*\btext-success\b', result)

    def test_error_tone_colours_the_icon(self) -> None:
        result = _render(
            '<c-outcome-header icon="error" tone="error" heading="Quiz failed" />'
        )

        assert re.search(r'<svg[^>]*class="[^"]*\btext-error\b', result)

    def test_icon_is_hidden_from_assistive_technology(self) -> None:
        result = _render(
            '<c-outcome-header icon="success" tone="success" heading="Quiz passed" />'
        )

        assert 'data-icon="success"' in result
        assert 'aria-hidden="true"' in result

    def test_slot_renders_as_a_muted_line(self) -> None:
        result = _render(
            '<c-outcome-header icon="error" tone="error" heading="Quiz failed">'
            "You needed 70% to pass."
            "</c-outcome-header>"
        )

        assert re.search(
            r'<p class="[^"]*\btext-muted\b[^"]*">\s*You needed 70% to pass\.\s*</p>',
            result,
        )

    def test_no_line_is_rendered_without_a_slot(self) -> None:
        result = _render(
            '<c-outcome-header icon="success" tone="success" heading="Quiz passed" />'
        )

        assert not re.search(r"<p[ >]", result)

    def test_has_no_border_background_or_strip(self) -> None:
        result = _render(
            '<c-outcome-header icon="error" tone="error" heading="Quiz failed">'
            "Line</c-outcome-header>"
        )

        assert not re.search(r"\b(border|bg-|rounded|ring)", result)

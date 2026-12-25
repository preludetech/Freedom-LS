"""Tests for the shared <c-error-page /> cotton component."""

import re

import pytest
from django_cotton.compiler_regex import CottonCompiler

from django.template import Context, Template

_cotton_compiler = CottonCompiler()


def _render(template_string: str) -> str:
    processed = _cotton_compiler.process(template_string)
    t = Template(processed)
    return t.render(Context())


@pytest.mark.parametrize("level", ["neutral", "warning", "error", "info"])
def test_error_page_renders_a_hidden_mark_one_heading_and_the_slot(level: str) -> None:
    result = _render(
        f'<c-error-page status="404" level="{level}" '
        'heading="We cannot find that page">'
        "<p>Check the address for mistakes.</p></c-error-page>"
    )

    assert "404" in result
    assert len(re.findall(r"<h1[ >]", result)) == 1
    assert re.search(r"<h1[^>]*>\s*We cannot find that page\s*</h1>", result)
    assert "Check the address for mistakes." in result
    mark_svg = re.search(r'<span aria-hidden="true"[^>]*>\s*(<svg[^>]*>)', result)
    assert mark_svg is not None
    # A missing stylesheet would otherwise let the mark fill the viewport and
    # bury the heading and actions below the fold.
    assert "width=" in mark_svg.group(1)
    assert "height=" in mark_svg.group(1)

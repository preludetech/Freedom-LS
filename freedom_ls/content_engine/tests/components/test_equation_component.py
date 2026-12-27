"""Tests for the c-equation component rendered through the markdown pipeline."""

from __future__ import annotations

import pytest

from freedom_ls.content_engine.tests.components.helpers import render

pytestmark = pytest.mark.django_db


def test_c_equation_without_label_renders_a_generically_named_math_container(
    mock_site_context: object,
) -> None:
    result = render("<c-equation>E = mc^2</c-equation>")

    assert "<c-equation" not in result
    assert 'x-data="equation"' in result
    assert 'role="math"' in result
    assert 'aria-label="Equation"' in result
    assert "E = mc^2" in result


def test_c_equation_with_label_renders_label(mock_site_context: object) -> None:
    """A label drives both the accessible name and a visible reference."""
    result = render('<c-equation label="3">a + b</c-equation>')

    assert 'aria-label="Equation 3"' in result
    assert "(3)" in result

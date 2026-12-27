"""Tests for the c-grid component rendered through the markdown pipeline."""

from __future__ import annotations

import pytest

from freedom_ls.content_engine.tests.components.helpers import render

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("columns", ["2", "4"])
def test_c_grid_renders_its_children(mock_site_context: object, columns: str) -> None:
    result = render(f'<c-grid columns="{columns}">tile-content</c-grid>')

    assert "<c-grid" not in result
    assert "<div" in result  # the component rendered rather than being stripped
    assert "tile-content" in result


def test_c_grid_unknown_columns_falls_back_without_injection(
    mock_site_context: object,
) -> None:
    """An out-of-whitelist columns value never injects into the class string."""
    result = render('<c-grid columns="99">content</c-grid>')

    assert "<c-grid" not in result
    assert "<div" in result
    assert "99" not in result
    assert "content" in result


def test_card_inside_a_grid_converts_its_body(mock_site_context: object) -> None:
    result = render(
        '<c-grid>\n\n<c-card title="One">\n\n**bold**\n\n</c-card>\n\n</c-grid>'
    )

    assert "<strong>bold</strong>" in result
    assert "markdown=" not in result

"""Tests for the c-image-grid component rendered through the markdown pipeline."""

from __future__ import annotations

import pytest

from freedom_ls.content_engine.tests.components.helpers import image_file, render

pytestmark = pytest.mark.django_db


def test_c_image_grid_preserves_nested_picture_lightbox(
    mock_site_context: object,
) -> None:
    """The grid wrapper preserves each nested c-picture's lightbox button."""
    image_file("images/a.png")
    image_file("images/b.png")

    # The ![[...]] shorthand rewrites to this non-self-closing form, which
    # is the realistic authoring shape for a grid of pictures.
    result = render(
        '<c-image-grid columns="2">\n\n'
        '<c-picture src="images/a.png" alt="A"></c-picture>\n\n'
        '<c-picture src="images/b.png" alt="B"></c-picture>\n\n'
        "</c-image-grid>"
    )

    # Both nested pictures rendered with their keyboard-accessible lightbox
    # preserved (the grid uses {{ slot }}, so the rendered c-picture HTML is
    # not re-sanitised).
    assert result.count("contentLightbox") == 2
    assert result.count('type="button"') >= 2


def test_c_image_grid_renders_same_as_c_grid(mock_site_context: object) -> None:
    """The columns value reaches c-grid, so the two render identically."""
    grid = render('<c-grid columns="2">same-children</c-grid>')
    image_grid = render('<c-image-grid columns="2">same-children</c-image-grid>')

    assert "same-children" in grid
    # Compared modulo whitespace: the wrapper template adds blank lines.
    assert " ".join(image_grid.split()) == " ".join(grid.split())

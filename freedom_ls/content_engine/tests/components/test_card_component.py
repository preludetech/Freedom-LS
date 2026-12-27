"""Tests for the c-card component rendered through the markdown pipeline."""

from __future__ import annotations

import pytest

from freedom_ls.content_engine.tests.components.helpers import image_file, render

pytestmark = pytest.mark.django_db


def test_c_card_without_title_or_src_renders_only_its_body(
    mock_site_context: object,
) -> None:
    result = render("<c-card>just a body</c-card>")

    assert "<c-card" not in result
    assert "just a body" in result
    assert "<h3" not in result
    assert "<img" not in result
    assert 'data-testid="content-error"' not in result


def test_c_card_title_renders_in_heading(mock_site_context: object) -> None:
    """The title attribute renders inside an <h3> heading."""
    result = render('<c-card title="Card Title">body</c-card>')

    assert "<h3" in result
    h3_start = result.index("<h3")
    h3_end = result.index("</h3>", h3_start)
    assert "Card Title" in result[h3_start:h3_end]


def test_c_card_with_image_renders_img_with_file_url(
    mock_site_context: object,
) -> None:
    """A valid src resolves to a File and renders an <img> with its URL."""
    header = image_file("images/header.png")

    result = render('<c-card src="images/header.png" alt="A header">body</c-card>')

    assert "<img" in result
    assert header.file.url in result
    assert 'alt="A header"' in result


def test_c_card_missing_file_shows_error_fallback(
    mock_site_context: object,
) -> None:
    """An unresolved src renders a fallback box, not a crash."""
    result = render('<c-card src="nope.png" alt="x">body</c-card>')

    assert 'data-fault="image-not-found"' in result
    assert "<img" not in result

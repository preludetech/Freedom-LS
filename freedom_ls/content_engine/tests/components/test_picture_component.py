"""Tests for the c-picture component rendered through the markdown pipeline."""

from __future__ import annotations

import lxml.html
import pytest

from django.test import override_settings

from freedom_ls.content_engine.tests.components.helpers import image_file, render

pytestmark = pytest.mark.django_db


def test_c_picture_renders_a_numbered_figure_with_a_button_lightbox(
    mock_site_context: object,
) -> None:
    """The lightbox trigger is a button, so the keyboard reaches it."""
    image_file("images/cat.png")

    result = render(
        '<c-picture src="images/cat.png" alt="A cat" number="2" '
        'title="Propeller diagram" />\n\nAfter.'
    )

    assert "<button" in result
    assert 'type="button"' in result
    assert "contentLightbox" in result
    assert "<dialog" in result
    page = lxml.html.fragment_fromstring(result, create_parent="main")
    (number,) = page.xpath("//*[@data-testid='picture-number']")
    assert "2" in number.text_content()
    # Distinct from alt="A cat" so this proves the title rendered in chrome.
    assert "Propeller diagram" in result
    assert page.xpath("./p[normalize-space()='After.']")


@override_settings(MARKDOWN_TEMPLATE_RENDER_ON=False)
def test_c_picture_description_attr_survives_sanitising(
    mock_site_context: object,
) -> None:
    """title and description attributes on c-picture survive the markdown sanitiser.

    Uses MARKDOWN_TEMPLATE_RENDER_ON=False to inspect the sanitised output
    before cotton template rendering — this is the layer that must pass
    the attributes through unchanged.
    """
    result = render(
        '<c-picture src="images/cat.png" alt="A cat"'
        ' title="Fluffy cat" description="A fluffy tabby cat sitting on a mat." />'
    )

    assert 'title="Fluffy cat"' in result
    assert 'description="A fluffy tabby cat sitting on a mat."' in result


def test_c_picture_missing_file_shows_error_fallback(
    mock_site_context: object,
) -> None:
    """An unresolved src renders a fallback box, not a crash."""
    result = render('<c-picture src="nope.png" alt="x" />')

    assert 'data-fault="image-not-found"' in result
    assert "<button" not in result

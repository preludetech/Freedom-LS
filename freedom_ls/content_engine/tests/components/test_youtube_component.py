"""Tests for the c-youtube component rendered through the markdown pipeline."""

from __future__ import annotations

import pytest

from freedom_ls.content_engine.tests.components.helpers import render

pytestmark = pytest.mark.django_db


def test_c_youtube_with_title_and_caption_renders_a_captioned_embed(
    mock_site_context: object,
) -> None:
    result = render(
        '<c-youtube video_id="abc123" video_title="Test Video" '
        'caption="A helpful clip"></c-youtube>'
    )

    assert "iframe" in result
    assert "youtube.com/embed/abc123" in result
    assert "Test Video" in result
    assert "<figure" in result
    assert "<figcaption" in result
    assert "A helpful clip" in result


def test_self_closing_c_youtube_without_caption_has_no_figcaption(
    mock_site_context: object,
) -> None:
    result = render('<c-youtube video_id="dQw4w9WgXcQ" />')

    assert "iframe" in result
    assert "youtube.com/embed/dQw4w9WgXcQ" in result
    assert "<figcaption" not in result

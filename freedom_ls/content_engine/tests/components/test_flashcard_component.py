"""Tests for the c-flashcard component rendered through the markdown pipeline."""

from __future__ import annotations

import pytest

from freedom_ls.content_engine.tests.components.helpers import render

pytestmark = pytest.mark.django_db


def test_c_flashcard_renders_both_faces_behind_an_accessible_toggle(
    mock_site_context: object,
) -> None:
    """A multi-line ``{# … #}`` comment in the template would show as text."""
    result = render(
        "<c-flashcard>"
        '<c-slot name="front">**bold front**</c-slot>'
        '<c-slot name="back">**bold back**</c-slot>'
        "</c-flashcard>"
    )

    assert "<c-flashcard" not in result
    assert "<strong>bold front</strong>" in result
    assert "<strong>bold back</strong>" in result
    assert "<button" in result
    assert 'type="button"' in result
    assert "aria-pressed" in result
    assert 'x-data="flashcard"' in result
    assert 'data-size="standard"' in result
    assert "{#" not in result


def test_c_flashcard_size_wide_widens_the_card(mock_site_context: object) -> None:
    """The attribute has to survive nh3 as well as reach the template."""
    result = render(
        '<c-flashcard size="wide">'
        '<c-slot name="front">Question</c-slot>'
        '<c-slot name="back">Answer</c-slot>'
        "</c-flashcard>"
    )

    assert 'data-size="wide"' in result

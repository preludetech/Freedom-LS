"""Tests for the body of every component whose slot holds markdown."""

from __future__ import annotations

import pytest

from freedom_ls.content_engine.factories import TopicFactory
from freedom_ls.content_engine.tests.components.helpers import render, slot_widgets
from freedom_ls.markdown_rendering.markdown_utils import render_markdown

pytestmark = pytest.mark.django_db


@slot_widgets
def test_markdown_in_the_slot_renders(
    mock_site_context: object, opening: str, closing: str
) -> None:
    result = render(
        f"{opening}\n\n*soft*\n\n- one\n- two\n\n"
        "| A | B |\n|---|---|\n| 1 | 2 |\n\n"
        f"```\ncode here\n```\n\n{closing}"
    )

    assert "<em>soft</em>" in result
    assert "<li>one</li>" in result
    assert "<table" in result
    assert "<pre><code" in result


@slot_widgets
def test_unsafe_markup_in_the_slot_is_stripped(
    mock_site_context: object, opening: str, closing: str
) -> None:
    result = render(
        f"{opening}\n\n<script>alert(1)</script>\n\n"
        '<p onclick="alert(2)">text</p>\n\n'
        f"[link](javascript:alert(3))\n\n{closing}"
    )

    assert "<script" not in result
    assert "onclick" not in result
    assert "javascript:" not in result


@slot_widgets
def test_template_variable_in_the_slot_is_escaped(
    mock_site_context: object, opening: str, closing: str
) -> None:
    result = render_markdown(
        f"{opening}\n\n{{{{ payload }}}}\n\n{closing}",
        None,
        context={"content_instance": TopicFactory(), "payload": "<b>x</b>"},
    )

    assert "<b>x</b>" not in result
    assert "&lt;b&gt;x&lt;/b&gt;" in result


@slot_widgets
def test_markdown_in_the_slot_renders_under_raw_html(
    mock_site_context: object, opening: str, closing: str
) -> None:
    """Under a parent render_markdown does not mark, the widget converts its own body."""
    result = render(
        f"<div>\n\n{opening}\n\n**bold**\n\n"
        "| A | B |\n|---|---|\n| 1 | 2 |\n\n"
        f"{closing}\n\n</div>"
    )

    assert "<strong>bold</strong>" in result

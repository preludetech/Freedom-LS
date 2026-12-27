"""Tests for the c-table component rendered through the markdown pipeline."""

from __future__ import annotations

import pytest

from freedom_ls.content_engine.tests.components.helpers import render, slot_widgets

pytestmark = pytest.mark.django_db


def test_c_table_renders_table_with_injected_caption(
    mock_site_context: object,
) -> None:
    """c-table renders a markdown table with a spliced-in caption."""
    result = render(
        '<c-table caption="Plan comparison">\n'
        "| Plan | Price |\n"
        "|------|-------|\n"
        "| Free | 0 |\n"
        "</c-table>"
    )

    assert "<table" in result
    assert "<caption" in result
    assert "Plan comparison" in result
    # Caption is the first child of the table.
    assert result.index("<table") < result.index("<caption") < result.index("<th")


def test_c_table_without_caption_still_renders_table(
    mock_site_context: object,
) -> None:
    """A caption-less c-table renders the table and no <caption>."""
    result = render("<c-table>\n| A | B |\n|---|---|\n| 1 | 2 |\n</c-table>")

    assert "<table" in result
    assert "<caption" not in result


@slot_widgets
def test_nested_table_keeps_its_labelled_scroll_region(
    mock_site_context: object, opening: str, closing: str
) -> None:
    """A c-table in a markdown slot keeps its labelled scroll region because the slot body is converted once, before the widget renders."""
    result = render(
        f'{opening}\n\n<c-table caption="Nested plans">\n\n'
        "| Plan | Price |\n|------|-------|\n| Free | 0 |\n\n"
        f"</c-table>\n\n{closing}"
    )

    assert 'role="group"' in result
    assert "<caption>Nested plans</caption>" in result

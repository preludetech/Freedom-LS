"""Tests for the c-accordion component rendered through the markdown pipeline."""

from __future__ import annotations

import pytest

from freedom_ls.content_engine.tests.components.helpers import render

pytestmark = pytest.mark.django_db


def test_c_accordion_is_a_closed_details_titled_by_its_summary(
    mock_site_context: object,
) -> None:
    result = render('<c-accordion title="My Section">Body text</c-accordion>')

    assert "<c-accordion" not in result
    assert "<details" in result
    assert "<details open" not in result
    summary_start = result.index("<summary")
    summary_end = result.index("</summary>", summary_start)
    assert "My Section" in result[summary_start:summary_end]


def test_c_accordion_with_bare_open_attribute_renders_open_state(
    mock_site_context: object,
) -> None:
    """A bare ``open`` attribute (no value) starts the accordion expanded.

    This is the documented authoring syntax (``<c-accordion title="…" open>``).
    The sanitiser rewrites the bare boolean into ``open=""``, so the component
    must treat the presence of the attribute as open (native <details> semantics).
    """
    result = render('<c-accordion title="Open Section" open>content</c-accordion>')

    assert "<details open" in result

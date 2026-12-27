"""Tests for the c-pull-quote component rendered through the markdown pipeline."""

from __future__ import annotations

import pytest

from freedom_ls.content_engine.tests.components.helpers import render

pytestmark = pytest.mark.django_db


def test_c_pull_quote_without_attribution_has_no_figcaption(
    mock_site_context: object,
) -> None:
    result = render("<c-pull-quote>Just the words.</c-pull-quote>")

    assert "<c-pull-quote" not in result
    assert "<figure" in result
    assert "<blockquote" in result
    assert "Just the words." in result
    assert "<figcaption" not in result


def test_c_pull_quote_cite_element_wraps_the_source_not_the_attribution(
    mock_site_context: object,
) -> None:
    result = render(
        '<c-pull-quote attribution="Robert Frost" source="A Servant to Servants">'
        "The only way out is through."
        "</c-pull-quote>"
    )

    assert "Robert Frost" in result
    assert "<cite>A Servant to Servants</cite>" in result
    assert "<cite>Robert Frost" not in result


def test_c_pull_quote_cite_url_sets_blockquote_cite_attribute(
    mock_site_context: object,
) -> None:
    """A cite URL is emitted as the blockquote cite attribute."""
    result = render(
        '<c-pull-quote cite="https://example.com/poem">'
        "The only way out is through."
        "</c-pull-quote>"
    )

    assert 'cite="https://example.com/poem"' in result


def test_c_pull_quote_javascript_cite_is_not_a_usable_link(
    mock_site_context: object,
) -> None:
    """A javascript: scheme in cite must not be emitted as a usable script link."""
    result = render(
        '<c-pull-quote cite="javascript:alert(1)">Suspicious quote.</c-pull-quote>'
    )

    # The javascript: payload must not survive as an executable href/cite.
    assert "javascript:alert(1)" not in result
    assert "Suspicious quote." in result


def test_c_pull_quote_malformed_cite_does_not_crash(
    mock_site_context: object,
) -> None:
    """A malformed cite URL fails closed (no cite attr) without raising."""
    result = render('<c-pull-quote cite="http://[::1">Words.</c-pull-quote>')

    assert "<blockquote" in result
    assert "Words." in result
    assert "[::1" not in result

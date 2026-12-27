"""Tests for the c-code-block component rendered through the markdown pipeline."""

from __future__ import annotations

import pytest

from freedom_ls.content_engine.tests.components.helpers import render

pytestmark = pytest.mark.django_db


def test_c_code_block_renders_pre_code_and_preserves_entities(
    mock_site_context: object,
) -> None:
    """c-code-block renders <pre><code> and keeps author-escaped entities."""
    result = render(
        "<c-code-block>def f():\n    return &lt;tag&gt; &amp; x</c-code-block>"
    )

    assert "<c-code-block" not in result
    assert "<pre" in result
    assert "<code>" in result
    # Author-escaped entities survive verbatim (render as literal < > &).
    assert "&lt;tag&gt;" in result
    assert "&amp; x" in result


def test_c_code_block_renders_title_and_language(mock_site_context: object) -> None:
    """title and language appear in the code-block chrome."""
    result = render(
        '<c-code-block title="app.py" language="python">x = 1</c-code-block>'
    )

    assert "app.py" in result
    assert "python" in result


def test_c_code_block_wrap_toggles_wrapping(mock_site_context: object) -> None:
    """The wrap attribute is the functional toggle for line wrapping."""
    wrapped = render('<c-code-block wrap="true">long line</c-code-block>')
    unwrapped = render("<c-code-block>long line</c-code-block>")

    assert 'data-wrap="true"' in wrapped
    assert 'data-wrap="false"' in unwrapped

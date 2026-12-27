"""Tests that a component written `<c-name ... />` ends where the author closed it."""

from __future__ import annotations

import lxml.html
import pytest

from freedom_ls.content_engine.tests.components.helpers import render

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "tag",
    [
        '<c-youtube video_id="abc123" />',
        '<c-youtube video_id="abc123"/>',
        '<c-flashcard size="wide" />',
        '<c-picture src="images/cat.png" alt="a > b / c" title="Cat" number="2" />',
        '<c-pdf-embed src="docs/guide.pdf" caption="Guide" height="400" />',
        '<c-audio src="audio/cat.mp3" label="cat" respelling="kat" />',
        '<c-pull-quote cite="https://example.com/a/" />',
        "<c-pull-quote source='A > B' />",
        "<c-equation />",
    ],
)
def test_paragraph_after_the_component_stays_outside_it(
    mock_site_context: object, tag: str
) -> None:
    result = render(f"{tag}\n\nAfter.")

    page = lxml.html.fragment_fromstring(result, create_parent="main")
    (paragraph,) = page.xpath("//p[normalize-space()='After.']")
    assert paragraph.getparent() is page
    assert len(page) > 1  # the component rendered too

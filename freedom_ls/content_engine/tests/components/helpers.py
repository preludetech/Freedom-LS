"""Helpers shared by the content-widget component tests."""

from __future__ import annotations

import lxml.html
import pytest

from freedom_ls.content_engine.factories import FileFactory, TopicFactory
from freedom_ls.content_engine.models import File
from freedom_ls.markdown_rendering.markdown_utils import render_markdown


def render(markup: str) -> str:
    topic = TopicFactory()
    return str(render_markdown(markup, None, context={"content_instance": topic}))


def render_tree(markup: str) -> lxml.html.HtmlElement:
    return lxml.html.fromstring(render(markup))


def content_errors(tree: lxml.html.HtmlElement) -> list[lxml.html.HtmlElement]:
    """The red boxes naming an author's mistake."""
    return list(tree.xpath("//*[@data-testid='content-error']"))


def audio_file(file_path: str) -> File:
    file_obj: File = FileFactory(
        file_path=file_path,
        file_type=File.FileType.AUDIO,
        mime_type="audio/mpeg",
    )
    return file_obj


def image_file(file_path: str) -> File:
    file_obj: File = FileFactory(
        file_path=file_path,
        file_type=File.FileType.IMAGE,
        mime_type="image/png",
    )
    return file_obj


# Every widget whose slot holds markdown, as the markup that opens and closes it.
slot_widgets = pytest.mark.parametrize(
    ("opening", "closing"),
    [
        ('<c-accordion title="Detail">', "</c-accordion>"),
        ('<c-admonition type="note">', "</c-admonition>"),
        ('<c-card title="Card">', "</c-card>"),
        ('<c-flashcard>\n<c-slot name="back">', "</c-slot>\n</c-flashcard>"),
        ("<c-pull-quote>", "</c-pull-quote>"),
        ('<c-table caption="Plan comparison">', "</c-table>"),
    ],
    ids=["accordion", "admonition", "card", "flashcard", "pull-quote", "table"],
)

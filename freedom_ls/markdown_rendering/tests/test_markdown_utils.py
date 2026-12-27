"""Tests for markdown_utils.py: how markdown is parsed, sanitised and handed to templates.

Where a test needs a component it uses a stand-in one from `templates/cotton/`.
"""

import copy
from pathlib import Path

import lxml.html
import pytest
from pytest_django.fixtures import SettingsWrapper

from django.http import HttpRequest
from django.test import RequestFactory, override_settings
from django.utils.safestring import SafeString

from freedom_ls.markdown_rendering.config import config
from freedom_ls.markdown_rendering.markdown_utils import (
    render_inline_markdown,
    render_markdown,
)


@pytest.fixture
def mock_request(current_site: object) -> HttpRequest:
    return RequestFactory().get("/")


@pytest.fixture
def stand_in_components(settings: SettingsWrapper) -> None:
    """Allow three stand-in components: one with attributes, two with markdown bodies."""
    templates = copy.deepcopy(settings.TEMPLATES)
    templates[0]["DIRS"] = [
        Path(__file__).parent / "templates",
        *templates[0]["DIRS"],
    ]
    settings.TEMPLATES = templates
    settings.COTTON_SNAKE_CASED_NAMES = False
    settings.MARKDOWN_TEMPLATE_RENDER_ON = True
    settings.MARKDOWN_ALLOWED_TAGS = {
        "c-stand-in": {"label", "cite", "source"},
        "c-stand-in-box": set(),
        "c-stand-in-grid": set(),
    }
    settings.MARKDOWN_BODY_TAGS = ("c-stand-in-box", "c-stand-in-grid")


@pytest.mark.django_db
class TestRenderMarkdownCustomTags:
    """Tests for custom cotton tag handling in render_markdown."""

    def test_component_renders_among_converted_markdown(
        self, mock_request: HttpRequest, stand_in_components: None
    ) -> None:
        result = render_markdown(
            "# Tutorial\n\nBEFORE\n\n"
            '<c-stand-in label="A label"></c-stand-in>\n\n'
            "AFTER with **bold**.",
            mock_request,
        )

        assert isinstance(result, SafeString)
        assert 'data-testid="stand-in"' in result
        assert "A label" in result
        assert "<c-stand-in" not in result
        assert "Tutorial" in result
        assert "BEFORE" in result
        assert "AFTER with <strong>bold</strong>" in result

    @override_settings(MARKDOWN_TEMPLATE_RENDER_ON=False)
    def test_unlisted_component_attribute_is_stripped(
        self, mock_request: HttpRequest
    ) -> None:
        with override_settings(MARKDOWN_ALLOWED_TAGS={"c-stand-in": {"label"}}):
            result = render_markdown(
                '<c-stand-in label="kept" onclick="alert(1)">Words.</c-stand-in>',
                mock_request,
            )

        assert 'label="kept"' in result
        assert "onclick" not in result
        assert "alert(1)" not in result
        assert "Words." in result

    def test_disallowed_script_tag_is_stripped(self, mock_request):
        """Test that script tags are stripped for security."""
        markdown_text = '<script>alert("xss")</script>Content'
        result = render_markdown(markdown_text, mock_request)

        assert "<script>" not in result
        assert "alert" not in result
        assert "Content" in result

    def test_disallowed_iframe_tag_is_stripped(self, mock_request):
        """Test that raw iframe tags are stripped."""
        markdown_text = '<iframe src="evil.com"></iframe>Text'
        result = render_markdown(markdown_text, mock_request)

        # Direct iframe tags should be stripped
        # Only iframes from cotton components should be allowed
        assert "evil.com" not in result
        assert "Text" in result

    def test_disallowed_custom_tag_is_stripped_and_its_body_kept(self, mock_request):
        markdown_text = '<c-evil title="Note">Bad **content**</c-evil>'
        result = render_markdown(markdown_text, mock_request)

        assert "c-evil" not in result
        assert "Note" not in result
        assert "Bad <strong>content</strong>" in result

    def test_empty_string(self, mock_request):
        """Test that empty string is handled."""
        result = render_markdown("", mock_request)

        assert result == ""

    def test_blockquote_rendering(self, mock_request):
        """Test that blockquote rendering works."""
        markdown_text = "> This is a blockquote"
        result = render_markdown(markdown_text, mock_request)
        assert "<blockquote>" in result
        assert "This is a blockquote" in result

    def test_table_rendering(self, mock_request):
        """Test that table rendering works."""
        markdown_text = """
    | Header 1 | Header 2 |
    |----------|----------|
    | Cell 1   | Cell 2   |
    """
        result = render_markdown(markdown_text, mock_request)
        assert "<table>" in result
        assert "<th>Header 1</th>" in result

    def test_context_variable_is_rendered(self, mock_request):
        """Context vars passed to render_markdown are substituted into the output.

        Production callers (e.g. MarkdownContent.rendered_content) pass a
        context dict, so the template engine must process Django variables.
        """
        markdown_text = "Hello {{ name }}!"
        result = render_markdown(markdown_text, mock_request, context={"name": "Alice"})

        assert "Hello Alice!" in result
        assert "{{ name }}" not in result

    @override_settings(MARKDOWN_TEMPLATE_RENDER_ON=False)
    def test_render_off_skips_template_processing(
        self, mock_request: HttpRequest
    ) -> None:
        """When the flag is off, output is sanitised markdown without template processing.

        Cotton tags and Django variables should pass through unprocessed but the
        output must still be a SafeString and XSS must still be stripped.
        """
        markdown_text = (
            'Hello {{ name }} <c-stand-in label="abc"></c-stand-in>'
            '<script>alert("x")</script>'
        )
        with override_settings(MARKDOWN_ALLOWED_TAGS={"c-stand-in": {"label"}}):
            result = render_markdown(
                markdown_text, mock_request, context={"name": "Bob"}
            )

        assert isinstance(result, SafeString)
        assert "{{ name }}" in result
        assert "<script>" not in result
        assert '<c-stand-in label="abc">' in result

    def test_raw_html_table_scope_survives_sanitiser(self, mock_request):
        """A raw HTML table with scope/th survives the outer sanitiser.

        The comparison-table demo authors raw <table> markup with explicit
        scope= attributes, which nh3's defaults keep.
        """
        markdown_text = (
            "<table>\n"
            "<caption>Comparison</caption>\n"
            '<tr><th scope="col">Feature</th><th scope="col">A</th></tr>\n'
            '<tr><th scope="row">Speed</th><td>Fast</td></tr>\n'
            "</table>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert 'scope="col"' in result
        assert 'scope="row"' in result
        assert "<caption>Comparison</caption>" in result


@pytest.mark.django_db
class TestTaskList:
    """GitHub-style ``- [ ]`` task lists render as read-only checkbox inputs."""

    def test_task_items_render_as_disabled_checkboxes(
        self, mock_request: HttpRequest
    ) -> None:
        result = render_markdown(
            "- [ ] Back up your data\n- [x] Confirm the target environment",
            mock_request,
        )

        boxes = lxml.html.fromstring(result).xpath("//input[@type='checkbox']")
        assert [("disabled" in b.attrib, "checked" in b.attrib) for b in boxes] == [
            (True, False),
            (True, True),
        ]
        assert "[ ]" not in result
        assert "[x]" not in result

    def test_plain_list_has_no_checkbox(self, mock_request):
        """A normal bullet list is unaffected — no checkbox input is emitted."""
        result = render_markdown("- just a bullet", mock_request)

        assert "<input" not in result
        assert "just a bullet" in result

    def test_input_event_handler_attributes_are_stripped(self, mock_request):
        """Allowing <input> for task lists must not let event handlers through."""
        payload = "<input type='text' " + "on" + "focus='x' autofocus>"
        result = render_markdown(payload, mock_request)

        assert "focus" not in result
        assert "autofocus" not in result


@pytest.mark.django_db
@pytest.mark.usefixtures("stand_in_components")
class TestSlotBodies:
    """A component's body is converted by the one markdown pass, before it renders."""

    def test_markdown_in_the_slot_renders(self, mock_request: HttpRequest) -> None:
        result = render_markdown(
            "<c-stand-in-box>\n\n*soft*\n\n- one\n- two\n\n"
            "| A | B |\n|---|---|\n| 1 | 2 |\n\n"
            "```\ncode here\n```\n\n</c-stand-in-box>",
            mock_request,
        )

        assert "<em>soft</em>" in result
        assert "<li>one</li>" in result
        assert "<table" in result
        assert "<pre><code" in result

    def test_unsafe_markup_in_the_slot_is_stripped(
        self, mock_request: HttpRequest
    ) -> None:
        result = render_markdown(
            "<c-stand-in-box>\n\n<script>alert(1)</script>\n\n"
            '<p onclick="alert(2)">text</p>\n\n'
            "[link](javascript:alert(3))\n\n</c-stand-in-box>",
            mock_request,
        )

        assert "<script" not in result
        assert "onclick" not in result
        assert "javascript:" not in result

    def test_template_variable_in_the_slot_is_escaped(
        self, mock_request: HttpRequest
    ) -> None:
        result = render_markdown(
            "<c-stand-in-box>\n\n{{ payload }}\n\n</c-stand-in-box>",
            mock_request,
            context={"payload": "<b>x</b>"},
        )

        assert "<b>x</b>" not in result
        assert "&lt;b&gt;x&lt;/b&gt;" in result


@pytest.mark.django_db
class TestMarkdownBodyMarking:
    """Which opening tags get markdown="1", and which are left alone."""

    def test_body_inside_another_body_is_converted(
        self, mock_request: HttpRequest, stand_in_components: None
    ) -> None:
        result = render_markdown(
            "<c-stand-in-grid>\n\n<c-stand-in-box>\n\n**bold**\n\n"
            "</c-stand-in-box>\n\n</c-stand-in-grid>",
            mock_request,
        )

        assert "<strong>bold</strong>" in result
        assert "markdown=" not in result

    def test_fenced_block_holding_a_widget_tag_is_not_marked(
        self, mock_request: HttpRequest
    ) -> None:
        result = render_markdown("```html\n<c-card>\n```", mock_request)

        assert 'markdown="1"' not in result
        assert "&lt;c-card&gt;" in result

    def test_tag_sharing_a_prefix_is_not_marked(
        self, mock_request: HttpRequest
    ) -> None:
        result = render_markdown("<c-cardx>text</c-cardx>", mock_request)

        assert 'markdown="1"' not in result

    def test_inline_code_after_a_tag_is_not_marked(
        self, mock_request: HttpRequest
    ) -> None:
        result = render_markdown("Nest them like `<c-grid><c-card>`.", mock_request)

        assert 'markdown="1"' not in result
        assert "<code>&lt;c-grid&gt;&lt;c-card&gt;</code>" in result

    def test_project_body_tag_converts_nested_widget_body(
        self, mock_request: HttpRequest
    ) -> None:
        markup = "<c-tabs>\n\n<c-card>\n\n**bold**\n\n</c-card>\n\n</c-tabs>"

        with override_settings(
            MARKDOWN_BODY_TAGS=(*config.MARKDOWN_BODY_TAGS, "c-tabs"),
            MARKDOWN_TEMPLATE_RENDER_ON=False,
        ):
            result = render_markdown(markup, mock_request)

        assert "<strong>bold</strong>" in result


@pytest.mark.django_db
@pytest.mark.usefixtures("stand_in_components")
class TestSelfClosingComponents:
    """The `<c-name ... />` form ends the component where the author closed it."""

    @pytest.mark.parametrize(
        "tag",
        [
            "<c-stand-in />",
            "<c-stand-in/>",
            '<c-stand-in label="a > b / c" />',
            '<c-stand-in cite="https://example.com/a/" />',
            "<c-stand-in source='A > B' />",
        ],
    )
    def test_paragraph_after_the_component_stays_outside_it(
        self, mock_request: HttpRequest, tag: str
    ) -> None:
        result = render_markdown(f"{tag}\n\nAfter.", mock_request)

        page = lxml.html.fragment_fromstring(result, create_parent="main")
        (paragraph,) = page.xpath("//p[normalize-space()='After.']")
        assert paragraph.getparent() is page
        assert len(page) > 1  # the component rendered too

    @override_settings(MARKDOWN_TEMPLATE_RENDER_ON=False)
    def test_attribute_values_holding_slashes_and_brackets_are_kept(
        self, mock_request: HttpRequest
    ) -> None:
        result = render_markdown(
            '<c-stand-in cite="https://example.com/a/" source="x /> y" />\n\nAfter.',
            mock_request,
        )

        page = lxml.html.fragment_fromstring(result, create_parent="main")
        (component,) = page.xpath("./c-stand-in")
        assert component.get("cite") == "https://example.com/a/"
        assert component.get("source") == "x /> y"
        assert component.text_content() == ""

    @pytest.mark.parametrize("template", ["Write `{tag}` here.", "```html\n{tag}\n```"])
    def test_tag_quoted_in_code_stays_as_written(
        self, mock_request: HttpRequest, template: str
    ) -> None:
        tag = '<c-stand-in label="abc123" />'

        result = render_markdown(template.format(tag=tag), mock_request)

        (code,) = lxml.html.fromstring(result).xpath("//code")
        assert code.text_content().strip() == tag


def test_render_inline_markdown_bold_has_no_paragraph_and_keeps_snake_case():
    result = render_inline_markdown("**IMPORTANT:** set snake_case_word first.")

    assert result == "<strong>IMPORTANT:</strong> set snake_case_word first."
    assert isinstance(result, SafeString)


@pytest.mark.parametrize(
    ("text", "forbidden"),
    [
        ("<script>alert(1)</script>", "<script"),
        ("<img src=x onerror=alert(1)>", "onerror"),
        ("[x](javascript:alert(1))", "javascript:"),
    ],
)
def test_render_inline_markdown_strips_unsafe_html(text, forbidden):
    assert forbidden not in render_inline_markdown(text)


def test_render_inline_markdown_drops_block_tags():
    result = render_inline_markdown(
        "# Title\n\n- a\n\nbetween\n\n1. b\n\n<table><tr><td>x</td></tr></table>"
    )

    for tag in ("<h", "<ul", "<ol", "<li", "<table"):
        assert tag not in result


def test_render_inline_markdown_two_paragraphs_give_one_br():
    assert render_inline_markdown("one\n\ntwo") == "one<br>two"


def test_render_inline_markdown_none_gives_empty_string():
    assert render_inline_markdown(None) == ""


def test_render_inline_markdown_link_keeps_href_and_gains_rel():
    result = render_inline_markdown("[docs](https://example.com)")

    assert 'href="https://example.com"' in result
    assert 'rel="noopener noreferrer"' in result

"""Tests for markdown_utils.py - focusing on custom cotton tag functionality."""

import re
from pathlib import Path

import pytest

from django.http import HttpRequest
from django.test import override_settings
from django.utils.safestring import SafeString

from freedom_ls.content_engine.models import File
from freedom_ls.markdown_rendering.config import config
from freedom_ls.markdown_rendering.markdown_utils import (
    render_inline_markdown,
    render_markdown,
)


@pytest.fixture
def mock_request(site_aware_request):
    """Create a mock request object."""
    return site_aware_request.get("/")


def _flashcard(*, size: str | None = None) -> str:
    """A minimal two-slot flashcard, optionally carrying a size attribute."""
    attrs = f' size="{size}"' if size is not None else ""
    return (
        f"<c-flashcard{attrs}>"
        '<c-slot name="front">Question</c-slot>'
        '<c-slot name="back">Answer</c-slot>'
        "</c-flashcard>"
    )


@pytest.mark.django_db
class TestRenderMarkdownCustomTags:
    """Tests for custom cotton tag handling in render_markdown."""

    def test_c_youtube_tag_is_rendered(self, mock_request):
        """Test that c-youtube custom tag is rendered to iframe."""
        markdown_text = """
        BEFORE
        <c-youtube video_id="dQw4w9WgXcQ"></c-youtube>
        AFTER
        """
        result = render_markdown(markdown_text, mock_request)

        assert isinstance(result, SafeString)
        # Should be rendered by cotton component to an iframe
        assert "iframe" in result
        assert "youtube.com/embed/dQw4w9WgXcQ" in result
        assert "BEFORE" in result
        assert "AFTER" in result

    def test_c_youtube_with_title(self, mock_request):
        """Test that c-youtube with title attribute works."""
        markdown_text = (
            '<c-youtube video_id="abc123" video_title="Test Video"></c-youtube>'
        )
        result = render_markdown(markdown_text, mock_request)

        assert "iframe" in result
        assert "youtube.com/embed/abc123" in result
        assert "Test Video" in result

    @pytest.mark.parametrize("level", ["info", "warning", "error", "success"])
    def test_c_callout_renders_body_for_each_level(self, mock_request, level):
        """c-callout is stripped by nh3 (not in MARKDOWN_ALLOWED_TAGS); body text survives.

        c-callout was removed from the content allowlist. These tests verify the
        stripping behaviour so that if c-callout is accidentally re-added to the
        allowlist it will be caught. Use c-admonition for new content instead.
        """
        markdown_text = f'<c-callout level="{level}">Body text {level}</c-callout>'
        result = render_markdown(markdown_text, mock_request)

        assert "<c-callout" not in result  # tag stripped by nh3, not rendered by cotton
        assert f"Body text {level}" in result

    def test_c_callout_with_title(self, mock_request):
        """c-callout is no longer in MARKDOWN_ALLOWED_TAGS so it is stripped by nh3.

        The tag and all its attributes (including title) are removed; only the
        body text content remains in the output.
        """
        markdown_text = '<c-callout level="info" title="Note">Content here</c-callout>'
        result = render_markdown(markdown_text, mock_request)

        assert "<c-callout" not in result
        # title attribute stripped along with the tag; body text preserved
        assert "Note" not in result
        assert "Content here" in result

    def test_c_callout_with_markdown_content(self, mock_request):
        """c-callout is stripped by nh3; markdown in the body still processes.

        c-callout has been removed from the content allowlist. The <strong> tag
        appears because markdown parsing runs before nh3 stripping, not because
        the callout component renders it.
        """
        markdown_text = """<c-callout level="info">
This is **bold** text
</c-callout>"""
        result = render_markdown(markdown_text, mock_request)

        assert "<strong>bold</strong>" in result

    def test_c_youtube_with_caption_renders_figcaption(self, mock_request):
        """c-youtube with a caption wraps the embed in a figure with a figcaption."""
        markdown_text = (
            '<c-youtube video_id="abc123" caption="A helpful clip"></c-youtube>'
        )
        result = render_markdown(markdown_text, mock_request)

        assert "iframe" in result
        assert "youtube.com/embed/abc123" in result
        assert "<figure" in result
        assert "<figcaption" in result
        assert "A helpful clip" in result

    def test_c_youtube_without_caption_has_no_figcaption(self, mock_request):
        """The self-closing c-youtube (no caption) still renders the iframe and no figcaption."""
        markdown_text = '<c-youtube video_id="dQw4w9WgXcQ" />'
        result = render_markdown(markdown_text, mock_request)

        assert "iframe" in result
        assert "youtube.com/embed/dQw4w9WgXcQ" in result
        assert "<figcaption" not in result

    def test_c_pull_quote_renders_figure_and_blockquote(self, mock_request):
        """c-pull-quote renders a figure containing a blockquote."""
        markdown_text = "<c-pull-quote>The only way out is through.</c-pull-quote>"
        result = render_markdown(markdown_text, mock_request)

        assert "<c-pull-quote" not in result  # cotton tag was rendered
        assert "<figure" in result
        assert "<blockquote" in result
        assert "The only way out is through." in result

    def test_c_pull_quote_emits_attribution_and_source(self, mock_request):
        """Attribution and source text both appear in the rendered output."""
        markdown_text = (
            '<c-pull-quote attribution="Robert Frost" source="A Servant to Servants">'
            "The only way out is through."
            "</c-pull-quote>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert "Robert Frost" in result
        assert "A Servant to Servants" in result

    def test_c_pull_quote_cite_wraps_only_source_not_attribution(self, mock_request):
        """<cite> wraps the work title (source) only, never the person (attribution)."""
        markdown_text = (
            '<c-pull-quote attribution="Robert Frost" source="A Servant to Servants">'
            "The only way out is through."
            "</c-pull-quote>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert "<cite>A Servant to Servants</cite>" in result
        assert "<cite>Robert Frost" not in result

    def test_c_pull_quote_body_markdown_is_processed(self, mock_request):
        """Markdown in the pull-quote body is rendered (e.g. bold)."""
        markdown_text = "<c-pull-quote>This is **bold** advice.</c-pull-quote>"
        result = render_markdown(markdown_text, mock_request)

        assert "<strong>bold</strong>" in result

    def test_c_pull_quote_cite_url_sets_blockquote_cite_attribute(self, mock_request):
        """A cite URL is emitted as the blockquote cite attribute."""
        markdown_text = (
            '<c-pull-quote cite="https://example.com/poem">'
            "The only way out is through."
            "</c-pull-quote>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert 'cite="https://example.com/poem"' in result

    def test_c_pull_quote_javascript_cite_is_not_a_usable_link(self, mock_request):
        """A javascript: scheme in cite must not be emitted as a usable script link."""
        markdown_text = (
            '<c-pull-quote cite="javascript:alert(1)">Suspicious quote.</c-pull-quote>'
        )
        result = render_markdown(markdown_text, mock_request)

        # The javascript: payload must not survive as an executable href/cite.
        assert "javascript:alert(1)" not in result
        assert "Suspicious quote." in result

    def test_c_pull_quote_malformed_cite_does_not_crash(self, mock_request):
        """A malformed cite URL fails closed (no cite attr) without raising."""
        markdown_text = '<c-pull-quote cite="http://[::1">Words.</c-pull-quote>'
        result = render_markdown(markdown_text, mock_request)

        assert "<blockquote" in result
        assert "Words." in result
        assert "[::1" not in result

    def test_c_pull_quote_without_attribution_still_renders(self, mock_request):
        """A bare pull-quote (no attribution/source) still renders figure and blockquote."""
        markdown_text = "<c-pull-quote>Just the words.</c-pull-quote>"
        result = render_markdown(markdown_text, mock_request)

        assert "<figure" in result
        assert "<blockquote" in result
        assert "Just the words." in result
        assert "<figcaption" not in result

    def test_c_pull_quote_unknown_attribute_is_stripped(self, mock_request):
        """An attribute not on the allow list for c-pull-quote is stripped."""
        markdown_text = '<c-pull-quote onclick="alert(1)">Words.</c-pull-quote>'
        result = render_markdown(markdown_text, mock_request)

        assert "onclick" not in result
        assert "alert(1)" not in result
        assert "Words." in result

    def test_c_equation_renders_container_with_latex_source(self, mock_request):
        """c-equation renders a role=math container holding the LaTeX as text."""
        markdown_text = "<c-equation>E = mc^2</c-equation>"
        result = render_markdown(markdown_text, mock_request)

        assert "<c-equation" not in result  # cotton tag rendered
        assert 'x-data="equation"' in result
        assert 'role="math"' in result
        assert "E = mc^2" in result  # LaTeX source present as text

    def test_c_equation_without_label_has_generic_aria_label(self, mock_request):
        """Without a label the accessible name is the generic 'Equation'."""
        markdown_text = "<c-equation>a + b</c-equation>"
        result = render_markdown(markdown_text, mock_request)

        assert 'aria-label="Equation"' in result

    def test_c_equation_with_label_renders_label(self, mock_request):
        """A label drives both the accessible name and a visible reference."""
        markdown_text = '<c-equation label="3">a + b</c-equation>'
        result = render_markdown(markdown_text, mock_request)

        assert 'aria-label="Equation 3"' in result
        assert "(3)" in result

    def test_c_equation_unknown_attribute_is_stripped(self, mock_request):
        """An attribute not on the allow list for c-equation is stripped."""
        markdown_text = '<c-equation onclick="alert(1)">a</c-equation>'
        result = render_markdown(markdown_text, mock_request)

        assert "onclick" not in result
        assert "alert(1)" not in result

    def test_c_flashcard_front_slot_renders_markdown(self, mock_request):
        """c-flashcard renders the front slot with markdown processing."""
        markdown_text = (
            "<c-flashcard>"
            '<c-slot name="front">**bold front**</c-slot>'
            '<c-slot name="back">back content</c-slot>'
            "</c-flashcard>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert "<c-flashcard" not in result  # cotton tag was rendered
        assert "<strong>bold front</strong>" in result

    def test_c_flashcard_back_slot_renders_markdown(self, mock_request):
        """c-flashcard renders the back slot with markdown processing."""
        markdown_text = (
            "<c-flashcard>"
            '<c-slot name="front">front content</c-slot>'
            '<c-slot name="back">**bold back**</c-slot>'
            "</c-flashcard>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert "<strong>bold back</strong>" in result

    def test_c_flashcard_has_accessible_button_with_aria_pressed(self, mock_request):
        """c-flashcard output contains a button element with aria-pressed attribute."""
        markdown_text = (
            "<c-flashcard>"
            '<c-slot name="front">Question</c-slot>'
            '<c-slot name="back">Answer</c-slot>'
            "</c-flashcard>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert "<button" in result
        assert 'type="button"' in result
        assert "aria-pressed" in result

    def test_c_flashcard_uses_alpine_flashcard_component(self, mock_request):
        """c-flashcard output uses the Alpine flashcard x-data registration."""
        markdown_text = (
            "<c-flashcard>"
            '<c-slot name="front">Q</c-slot>'
            '<c-slot name="back">A</c-slot>'
            "</c-flashcard>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert 'x-data="flashcard"' in result

    def test_c_flashcard_template_comments_do_not_leak(self, mock_request):
        """Authoring comments in flashcard.html must not render as visible text.

        Multi-line ``{# … #}`` comments are not stripped by the template engine
        (that syntax is single-line only), so they leaked into the page. The
        component must use ``{% comment %}`` blocks instead.
        """
        markdown_text = (
            "<c-flashcard>"
            '<c-slot name="front">Question</c-slot>'
            '<c-slot name="back">Answer</c-slot>'
            "</c-flashcard>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert "{#" not in result
        assert "Full-surface flip trigger" not in result
        assert "single-cell stack" not in result

    def test_c_flashcard_defaults_to_the_standard_width(self, mock_request):
        """With no size attribute the card keeps the standard large-screen cap."""
        result = render_markdown(_flashcard(), mock_request)

        assert "lg:max-w-2xl" in result
        assert "lg:max-w-4xl" not in result

    def test_c_flashcard_size_wide_widens_the_card(self, mock_request):
        """size="wide" lifts the large-screen cap so a table has room to read.

        The attribute has to survive nh3 as well as reach the template, so this
        also pins the ``c-flashcard`` entry in ``MARKDOWN_ALLOWED_TAGS``.
        """
        result = render_markdown(_flashcard(size="wide"), mock_request)

        assert "lg:max-w-4xl" in result
        assert "lg:max-w-2xl" not in result

    def test_c_flashcard_wide_answer_face_is_left_aligned(self, mock_request):
        """A wide card's faces read left-aligned — a centred table is unreadable."""
        result = render_markdown(_flashcard(size="wide"), mock_request)

        assert "text-left" in result
        assert "text-center" not in result

    def test_c_flashcard_unknown_size_falls_back_to_standard(self, mock_request):
        """An unrecognised size renders the standard card rather than erroring."""
        result = render_markdown(_flashcard(size="enormous"), mock_request)

        assert "lg:max-w-2xl" in result
        assert "lg:max-w-4xl" not in result

    def test_c_flashcard_faces_cannot_be_widened_by_their_content(self, mock_request):
        """The faces must be free to shrink below their content's min-content width.

        Regression: both faces were grid items in a ``1fr`` track with
        the default ``min-width: auto``, so a table or code block on the answer
        face set a floor the card could not go below and it ran off a 375px
        viewport, taking the whole page's horizontal scroll with it.
        """
        result = render_markdown(_flashcard(), mock_request)

        assert "grid-cols-[minmax(0,1fr)]" in result
        # One min-w-0 per face, plus one per face's inner content box.
        assert result.count("min-w-0") == 4

    def test_c_flashcard_wide_answer_content_scrolls_inside_the_face(
        self, mock_request
    ):
        """A table or code block too wide for the face scrolls rather than stretching it."""
        result = render_markdown(_flashcard(), mock_request)

        assert ".flashcard-face :is(table, pre)" in result
        assert "overflow-x: auto" in result

    def test_c_flashcard_scrollable_content_stays_clickable_under_the_flip_trigger(
        self, mock_request
    ):
        """The faces let clicks through to the flip button, except on scrollers.

        The trigger covers the whole card. It has to sit *below* the face
        stack so a swipe on a scrolling table reaches the table, and the stack
        has to be transparent to pointer events so a tap on prose still reaches
        the trigger and flips the card.
        """
        result = render_markdown(_flashcard(), mock_request)

        assert "z-10" not in result
        assert result.count("pointer-events-none") == 1
        assert "pointer-events: auto" in result

    def _make_image_file(self, site, file_path="images/cat.png"):
        """Create a site-scoped File row so c-picture can resolve it."""
        from freedom_ls.content_engine.models import File

        return File.objects.create(
            site=site,
            file=file_path,
            file_path=file_path,
            original_filename="cat.png",
            file_type=File.FileType.IMAGE,
        )

    def test_c_picture_lightbox_trigger_is_a_button(self, mock_request, site):
        """Regression: the lightbox trigger is a real keyboard-accessible button.

        (Replaces the old non-keyboard ``<img @click>`` thumbnail.)
        """
        self._make_image_file(site)

        class FakeInstance:
            def calculate_path_from_root(self, path):
                return path

        markdown_text = '<c-picture src="images/cat.png" alt="A cat" />'
        result = render_markdown(
            markdown_text, mock_request, context={"content_instance": FakeInstance()}
        )

        assert "<button" in result
        assert 'type="button"' in result
        assert "contentLightbox" in result
        assert "<dialog" in result

    def test_c_picture_number_renders_figure_prefix(self, mock_request, site):
        """A number and title attribute survive sanitising and render a 'Figure N' prefix."""
        self._make_image_file(site)

        class FakeInstance:
            def calculate_path_from_root(self, path):
                return path

        markdown_text = (
            '<c-picture src="images/cat.png" alt="A cat" number="2" '
            'title="Propeller diagram" />'
        )
        result = render_markdown(
            markdown_text, mock_request, context={"content_instance": FakeInstance()}
        )

        assert "Figure 2" in result
        # Distinct from alt="A cat" so this proves the title rendered in chrome.
        assert "Propeller diagram" in result

    @override_settings(MARKDOWN_TEMPLATE_RENDER_ON=False)
    def test_c_picture_description_attr_survives_sanitising(self, mock_request):
        """title and description attributes on c-picture survive the markdown sanitiser.

        Uses MARKDOWN_TEMPLATE_RENDER_ON=False to inspect the sanitised output
        before cotton template rendering — this is the layer that must pass
        the attributes through unchanged.
        """
        markdown_text = (
            '<c-picture src="images/cat.png" alt="A cat"'
            ' title="Fluffy cat" description="A fluffy tabby cat sitting on a mat." />'
        )
        result = render_markdown(markdown_text, mock_request)

        assert 'title="Fluffy cat"' in result
        assert 'description="A fluffy tabby cat sitting on a mat."' in result

    def test_c_picture_missing_file_shows_error_fallback(self, mock_request, site):
        """An unresolved src renders the 'Image not found' fallback, not a crash."""

        class FakeInstance:
            def calculate_path_from_root(self, path):
                return path

        markdown_text = '<c-picture src="nope.png" alt="x" />'
        result = render_markdown(
            markdown_text, mock_request, context={"content_instance": FakeInstance()}
        )

        assert "Image not found" in result
        assert "<button" not in result

    def test_c_code_block_renders_pre_code_and_preserves_entities(self, mock_request):
        """c-code-block renders <pre><code> and keeps author-escaped entities."""
        markdown_text = (
            "<c-code-block>def f():\n    return &lt;tag&gt; &amp; x</c-code-block>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert "<c-code-block" not in result
        assert "<pre" in result
        assert "<code>" in result
        # Author-escaped entities survive verbatim (render as literal < > &).
        assert "&lt;tag&gt;" in result
        assert "&amp; x" in result

    def test_c_code_block_renders_title_and_language(self, mock_request):
        """title and language appear in the code-block chrome."""
        markdown_text = (
            '<c-code-block title="app.py" language="python">x = 1</c-code-block>'
        )
        result = render_markdown(markdown_text, mock_request)

        assert "app.py" in result
        assert "python" in result

    def test_c_code_block_wrap_toggles_wrapping(self, mock_request):
        """The wrap attribute is the functional toggle for line wrapping."""
        wrapped = render_markdown(
            '<c-code-block wrap="true">long line</c-code-block>', mock_request
        )
        unwrapped = render_markdown(
            "<c-code-block>long line</c-code-block>", mock_request
        )

        assert "whitespace-pre-wrap" in wrapped
        assert "whitespace-pre-wrap" not in unwrapped

    def test_c_table_renders_table_with_injected_caption(self, mock_request):
        """c-table renders a markdown table with a spliced-in caption."""
        markdown_text = (
            '<c-table caption="Plan comparison">\n'
            "| Plan | Price |\n"
            "|------|-------|\n"
            "| Free | 0 |\n"
            "</c-table>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert "<table" in result
        assert "<caption" in result
        assert "Plan comparison" in result
        # Caption is the first child of the table.
        assert result.index("<table") < result.index("<caption") < result.index("<th")

    def test_c_table_without_caption_still_renders_table(self, mock_request):
        """A caption-less c-table renders the table and no <caption>."""
        markdown_text = "<c-table>\n| A | B |\n|---|---|\n| 1 | 2 |\n</c-table>"
        result = render_markdown(markdown_text, mock_request)

        assert "<table" in result
        assert "<caption" not in result

    def test_c_image_grid_preserves_nested_picture_lightbox(self, mock_request, site):
        """The grid wrapper preserves each nested c-picture's lightbox button."""
        self._make_image_file(site, "images/a.png")
        self._make_image_file(site, "images/b.png")

        class FakeInstance:
            def calculate_path_from_root(self, path):
                return path

        # The ![[...]] shorthand rewrites to this non-self-closing form, which
        # is the realistic authoring shape for a grid of pictures.
        markdown_text = (
            '<c-image-grid columns="2">\n\n'
            '<c-picture src="images/a.png" alt="A"></c-picture>\n\n'
            '<c-picture src="images/b.png" alt="B"></c-picture>\n\n'
            "</c-image-grid>"
        )
        result = render_markdown(
            markdown_text, mock_request, context={"content_instance": FakeInstance()}
        )

        # Both nested pictures rendered with their keyboard-accessible lightbox
        # preserved (the grid uses {{ slot }}, so the rendered c-picture HTML is
        # not re-sanitised).
        assert result.count("contentLightbox") == 2
        assert result.count('type="button"') >= 2

    def test_c_image_grid_unknown_columns_falls_back_without_injection(
        self, mock_request
    ):
        """An out-of-whitelist columns value never injects into the class string."""
        markdown_text = '<c-image-grid columns="99">content</c-image-grid>'
        result = render_markdown(markdown_text, mock_request)

        assert "<c-image-grid" not in result  # rendered
        assert "99" not in result  # author value never reached the markup
        assert "content" in result

    @pytest.mark.parametrize("columns", ["2", "3", "4"])
    def test_c_grid_renders_its_children(self, mock_request, columns):
        markdown_text = f'<c-grid columns="{columns}">tile-content</c-grid>'
        result = render_markdown(markdown_text, mock_request)

        assert "<c-grid" not in result
        assert "<div" in result  # the component rendered rather than being stripped
        assert "tile-content" in result

    def test_c_grid_unknown_columns_falls_back_without_injection(self, mock_request):
        """An out-of-whitelist columns value never injects into the class string."""
        markdown_text = '<c-grid columns="99">content</c-grid>'
        result = render_markdown(markdown_text, mock_request)

        assert "<c-grid" not in result
        assert "<div" in result
        assert "99" not in result
        assert "content" in result

    def test_c_image_grid_renders_same_as_c_grid(self, mock_request):
        """The columns value reaches c-grid, so the two render identically."""
        grid = render_markdown(
            '<c-grid columns="2">same-children</c-grid>', mock_request
        )
        image_grid = render_markdown(
            '<c-image-grid columns="2">same-children</c-image-grid>', mock_request
        )

        assert "same-children" in grid
        # Compared modulo whitespace: the wrapper template adds blank lines.
        assert " ".join(image_grid.split()) == " ".join(grid.split())

    def test_disallowed_script_tag_is_stripped(self, mock_request):
        """Test that script tags are stripped for security."""
        markdown_text = '<script>alert("xss")</script>Content'
        result = render_markdown(markdown_text, mock_request)

        assert "<script>" not in result
        assert "alert" not in result
        assert "Content" in result

    def test_disallowed_iframe_tag_is_stripped(self, mock_request):
        """Test that raw iframe tags (not from c-youtube) are stripped."""
        markdown_text = '<iframe src="evil.com"></iframe>Text'
        result = render_markdown(markdown_text, mock_request)

        # Direct iframe tags should be stripped
        # Only iframes from cotton components should be allowed
        assert "evil.com" not in result
        assert "Text" in result

    def test_disallowed_custom_tag_is_stripped(self, mock_request):
        """Test that non-whitelisted custom tags are stripped."""
        markdown_text = "<c-evil>Bad content</c-evil>"
        result = render_markdown(markdown_text, mock_request)

        assert "<c-evil" not in result
        assert "c-evil" not in result
        assert "Bad content" in result

    def test_mixed_markdown_and_cotton_tags(self, mock_request):
        """Test that markdown and cotton tags work together."""
        markdown_text = """# Tutorial

<c-youtube video_id="abc123"></c-youtube>

Some text with **bold**."""
        result = render_markdown(markdown_text, mock_request)

        # Should have both markdown rendered and cotton component rendered
        assert "Tutorial" in result  # Heading rendered
        assert "iframe" in result  # c-youtube rendered
        assert "youtube.com/embed/abc123" in result
        assert "<strong>bold</strong>" in result

    def test_multiple_cotton_tags(self, mock_request):
        """Mixed: stripped tags (c-callout) and rendered tags (c-youtube) coexist.

        c-callout is stripped by nh3; body text survives.
        c-youtube renders normally.
        """
        markdown_text = """<c-callout level="info">First callout</c-callout>

<c-youtube video_id="test"></c-youtube>

<c-callout level="warning">Second callout</c-callout>"""
        result = render_markdown(markdown_text, mock_request)

        assert "<c-callout" not in result  # stripped by nh3, not rendered
        assert "First callout" in result
        assert "Second callout" in result
        assert "youtube.com/embed/test" in result

    def test_returns_safe_string(self, mock_request):
        """Test that result is marked as safe HTML."""
        markdown_text = "# Test"
        result = render_markdown(markdown_text, mock_request)

        assert isinstance(result, SafeString)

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

    def test_context_object_attribute_is_rendered(self, mock_request):
        """Dotted attribute access on context objects works (mirrors MarkdownContent usage)."""

        class FakeInstance:
            title = "My Topic"

        markdown_text = "Title: {{ content_instance.title }}"
        result = render_markdown(
            markdown_text, mock_request, context={"content_instance": FakeInstance()}
        )

        assert "Title: My Topic" in result

    @override_settings(MARKDOWN_TEMPLATE_RENDER_ON=False)
    def test_render_off_skips_template_processing(self, mock_request):
        """When the flag is off, output is sanitised markdown without template processing.

        Cotton tags and Django variables should pass through unprocessed but the
        output must still be a SafeString and XSS must still be stripped.
        """
        markdown_text = (
            'Hello {{ name }} <c-youtube video_id="abc"></c-youtube>'
            '<script>alert("x")</script>'
        )
        result = render_markdown(markdown_text, mock_request, context={"name": "Bob"})

        assert isinstance(result, SafeString)
        assert "{{ name }}" in result
        assert "<script>" not in result
        assert "iframe" not in result

    def test_raw_html_table_scope_survives_sanitiser(self, mock_request):
        """A raw HTML table with scope/th survives the outer sanitiser.

        The comparison-table demo authors raw <table> markup with explicit
        scope= attributes; nh3's defaults keep scope on th/td, so this needs
        no settings change (success criterion: tables have caption + scope).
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
class TestCAccordion:
    """Tests for the c-accordion cotton component."""

    def test_c_accordion_renders_details_and_summary(self, mock_request):
        """c-accordion renders a <details> element with a <summary> carrying the title."""
        markdown_text = '<c-accordion title="My Section">Body text</c-accordion>'
        result = render_markdown(markdown_text, mock_request)

        assert "<c-accordion" not in result  # cotton tag was rendered
        assert "<details" in result
        assert "<summary" in result
        assert "My Section" in result

    def test_c_accordion_without_open_attribute_is_closed(self, mock_request):
        """When open is not set, the <details> element has no open attribute."""
        markdown_text = '<c-accordion title="Closed">content</c-accordion>'
        result = render_markdown(markdown_text, mock_request)

        # The details element must not have the open attribute when not requested.
        # Checking that `<details open` does not appear (details is closed by default).
        assert "<details open" not in result
        assert "<details" in result

    def test_c_accordion_with_open_attribute_renders_open_state(self, mock_request):
        """When open is set, the <details> element has the open attribute."""
        markdown_text = (
            '<c-accordion title="Open Section" open="true">content</c-accordion>'
        )
        result = render_markdown(markdown_text, mock_request)

        assert "<details" in result
        # The native open attribute must be present so the disclosure starts expanded.
        assert "<details open" in result or "details open" in result

    def test_c_accordion_with_bare_open_attribute_renders_open_state(
        self, mock_request
    ):
        """A bare ``open`` attribute (no value) starts the accordion expanded.

        This is the documented authoring syntax (``<c-accordion title="…" open>``).
        The sanitiser rewrites the bare boolean into ``open=""``, so the component
        must treat the presence of the attribute as open (native <details> semantics).
        """
        markdown_text = '<c-accordion title="Open Section" open>content</c-accordion>'
        result = render_markdown(markdown_text, mock_request)

        assert "<details open" in result

    def test_c_accordion_body_markdown_is_rendered(self, mock_request):
        """Body content inside c-accordion has markdown processed (bold → strong)."""
        markdown_text = '<c-accordion title="Details">**bold text**</c-accordion>'
        result = render_markdown(markdown_text, mock_request)

        assert "<strong>bold text</strong>" in result

    def test_c_accordion_title_in_summary_element(self, mock_request):
        """The title attribute appears inside the <summary> element."""
        markdown_text = '<c-accordion title="Section Title">body</c-accordion>'
        result = render_markdown(markdown_text, mock_request)

        assert "<summary" in result
        # Title must be within the summary (not just anywhere in the output).
        summary_start = result.index("<summary")
        summary_end = result.index("</summary>", summary_start)
        summary_content = result[summary_start:summary_end]
        assert "Section Title" in summary_content


@pytest.mark.django_db
class TestCCard:
    """Tests for the c-card cotton component."""

    def _make_image_file(self, site, file_path="images/header.png"):
        """Create a site-scoped File row so c-card can resolve a header image."""
        from freedom_ls.content_engine.models import File

        return File.objects.create(
            site=site,
            file=file_path,
            file_path=file_path,
            original_filename="header.png",
            file_type=File.FileType.IMAGE,
        )

    def test_c_card_renders_and_consumes_tag(self, mock_request):
        """c-card is rendered to its container markup, not left as a literal tag."""
        markdown_text = "<c-card>Body text</c-card>"
        result = render_markdown(markdown_text, mock_request)

        assert "<c-card" not in result  # cotton tag was rendered
        assert "Body text" in result

    def test_c_card_body_markdown_is_rendered(self, mock_request):
        """Body content inside c-card has markdown processed (bold → strong)."""
        markdown_text = "<c-card>**bold text**</c-card>"
        result = render_markdown(markdown_text, mock_request)

        assert "<strong>bold text</strong>" in result

    def test_c_card_title_renders_in_heading(self, mock_request):
        """The title attribute renders inside an <h3> heading."""
        markdown_text = '<c-card title="Card Title">body</c-card>'
        result = render_markdown(markdown_text, mock_request)

        assert "<h3" in result
        h3_start = result.index("<h3")
        h3_end = result.index("</h3>", h3_start)
        assert "Card Title" in result[h3_start:h3_end]

    def test_c_card_without_title_has_no_heading(self, mock_request):
        """A card with no title omits the heading entirely."""
        markdown_text = "<c-card>just a body</c-card>"
        result = render_markdown(markdown_text, mock_request)

        assert "<h3" not in result
        assert "just a body" in result

    def test_c_card_with_image_renders_img_with_file_url(self, mock_request, site):
        """A valid src resolves to a File and renders an <img> with its URL."""
        self._make_image_file(site)

        class FakeInstance:
            def calculate_path_from_root(self, path):
                return path

        markdown_text = '<c-card src="images/header.png" alt="A header">body</c-card>'
        result = render_markdown(
            markdown_text, mock_request, context={"content_instance": FakeInstance()}
        )

        assert "<img" in result
        assert "images/header.png" in result
        assert 'alt="A header"' in result

    def test_c_card_missing_file_shows_error_fallback(self, mock_request, site):
        """An unresolved src renders the 'Image not found' fallback, not a crash."""

        class FakeInstance:
            def calculate_path_from_root(self, path):
                return path

        markdown_text = '<c-card src="nope.png" alt="x">body</c-card>'
        result = render_markdown(
            markdown_text, mock_request, context={"content_instance": FakeInstance()}
        )

        assert "Image not found" in result
        assert "<img" not in result

    def test_c_card_without_src_renders_no_image(self, mock_request):
        """A card with no src renders no image and no fallback."""
        markdown_text = '<c-card title="No image">body</c-card>'
        result = render_markdown(markdown_text, mock_request)

        assert "<img" not in result
        assert "Image not found" not in result

    def test_c_card_unknown_size_renders_body_gracefully(self, mock_request):
        """An unknown size falls back to the default rather than erroring."""
        markdown_text = '<c-card size="enormous">body content</c-card>'
        result = render_markdown(markdown_text, mock_request)

        assert "<c-card" not in result
        assert "body content" in result

    @override_settings(MARKDOWN_TEMPLATE_RENDER_ON=False)
    def test_c_card_disallowed_attribute_is_stripped(self, mock_request):
        """Attributes outside the c-card whitelist are stripped by the sanitiser."""
        markdown_text = '<c-card title="ok" onclick="evil()">body</c-card>'
        result = render_markdown(markdown_text, mock_request)

        assert 'title="ok"' in result
        assert "onclick" not in result


@pytest.mark.django_db
class TestTaskList:
    """GitHub-style ``- [ ]`` task lists render as read-only checkbox inputs."""

    def test_unchecked_item_renders_disabled_checkbox(self, mock_request):
        result = render_markdown("- [ ] Pre-flight inspection", mock_request)

        assert "<input" in result
        assert 'type="checkbox"' in result
        # Read-only: the checkbox is disabled, never interactive.
        assert "disabled" in result

    def test_checked_item_renders_checked_checkbox(self, mock_request):
        result = render_markdown("- [x] Completed step", mock_request)

        assert 'type="checkbox"' in result
        assert "checked" in result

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

    def test_checklist_admonition_renders_checkboxes(self, mock_request):
        """The checklist admonition body renders task items as checkbox inputs."""
        markdown_text = (
            '<c-admonition type="checklist">\n'
            "- [ ] Back up your data\n"
            "- [x] Confirm the target environment\n"
            "</c-admonition>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert 'type="checkbox"' in result
        assert "checked" in result
        # No literal markdown brackets leak through.
        assert "[ ]" not in result
        assert "[x]" not in result


class TestInjectTableCaption:
    """Unit tests for the inject_table_caption filter."""

    def test_no_table_returns_input_unchanged(self):
        from freedom_ls.content_engine.templatetags.content_tags import (
            inject_table_caption,
        )

        html = "<p>No table here</p>"
        result = inject_table_caption(html, "My caption")

        assert result == html
        assert "<caption" not in result

    def test_empty_caption_is_a_no_op(self):
        from freedom_ls.content_engine.templatetags.content_tags import (
            inject_table_caption,
        )

        html = "<table><tr><td>1</td></tr></table>"
        result = inject_table_caption(html, "")

        assert result == html

    def test_caption_is_escaped(self):
        from freedom_ls.content_engine.templatetags.content_tags import (
            inject_table_caption,
        )

        html = "<table><tr><td>1</td></tr></table>"
        result = inject_table_caption(html, '<script>alert("x")</script>')

        assert "<script>" not in result
        assert "&lt;script&gt;" in result

    def test_caption_inserted_as_first_table_child(self):
        from freedom_ls.content_engine.templatetags.content_tags import (
            inject_table_caption,
        )

        html = "<table><thead></thead></table>"
        result = inject_table_caption(html, "Cap")

        assert (
            result.index("<table") < result.index("<caption") < result.index("<thead")
        )


# Widgets whose slot is verbatim text (source code, LaTeX, link text), not a markdown
# body, so they are deliberately left out of MARKDOWN_BODY_TAGS.
_VERBATIM_SLOT_WIDGETS = {
    "c-code-block",
    "c-equation",
    "c-article-link",
    "c-content-link",
}

_COTTON_TEMPLATES = (
    Path(__file__).resolve().parents[2] / "content_engine" / "templates" / "cotton"
)

_SLOT_WIDGETS = pytest.mark.parametrize(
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


class _FakeContentInstance:
    """Resolves file paths as relative to the content root, as a topic does."""

    def calculate_path_from_root(self, path: str) -> str:
        return path


# Local rather than shared with content_engine's component helpers: content_engine
# sits above this app, and a test uses only its own app and the apps below it.
def audio_file(file_path: str) -> File:
    file_obj: File = File.objects.create(
        file=file_path,
        file_path=file_path,
        original_filename=file_path.rsplit("/", 1)[-1],
        file_type=File.FileType.AUDIO,
        mime_type="audio/mpeg",
    )
    return file_obj


def _render_in_topic(markup: str, request: HttpRequest) -> str:
    return str(
        render_markdown(
            markup, request, context={"content_instance": _FakeContentInstance()}
        )
    )


@pytest.mark.django_db
class TestSlotWidgetBodies:
    """A slot widget's body is converted by the one markdown pass, so widgets nested in it render."""

    @_SLOT_WIDGETS
    def test_nested_audio_keeps_its_player_markup(
        self, mock_request: HttpRequest, opening: str, closing: str
    ) -> None:
        audio_file("audio/bravo.mp3")

        result = _render_in_topic(
            f'{opening}\n\n<c-audio src="audio/bravo.mp3" label="Bravo"></c-audio>\n\n{closing}',
            mock_request,
        )

        assert 'x-data="audioFile"' in result
        assert "<button" in result
        assert "data-src=" in result

    @_SLOT_WIDGETS
    def test_nested_audio_keeps_every_allow_listed_attribute(
        self, mock_request: HttpRequest, opening: str, closing: str
    ) -> None:
        audio_file("audio/bravo.mp3")

        result = _render_in_topic(
            f"{opening}\n\n"
            '<c-audio src="audio/bravo.mp3" label="Bravo" respelling="BRAH-voh" symbol="B">'
            f"</c-audio>\n\n{closing}",
            mock_request,
        )

        assert "data-src=" in result
        assert "Bravo" in result
        assert "BRAH" in result
        assert ">B</span>" in result

    @_SLOT_WIDGETS
    def test_nested_table_keeps_its_labelled_scroll_region(
        self, mock_request: HttpRequest, opening: str, closing: str
    ) -> None:
        """A c-table in a markdown slot keeps its labelled scroll region because the slot body is converted once, before the widget renders."""
        result = render_markdown(
            f'{opening}\n\n<c-table caption="Nested plans">\n\n'
            "| Plan | Price |\n|------|-------|\n| Free | 0 |\n\n"
            f"</c-table>\n\n{closing}",
            mock_request,
        )

        assert 'role="group"' in result
        assert "<caption>Nested plans</caption>" in result

    @_SLOT_WIDGETS
    def test_markdown_in_the_slot_renders(
        self, mock_request: HttpRequest, opening: str, closing: str
    ) -> None:
        result = render_markdown(
            f"{opening}\n\n*soft*\n\n- one\n- two\n\n"
            "| A | B |\n|---|---|\n| 1 | 2 |\n\n"
            f"```\ncode here\n```\n\n{closing}",
            mock_request,
        )

        assert "<em>soft</em>" in result
        assert "<li>one</li>" in result
        assert "<table" in result
        assert "<pre><code" in result

    @_SLOT_WIDGETS
    def test_unsafe_markup_in_the_slot_is_stripped(
        self, mock_request: HttpRequest, opening: str, closing: str
    ) -> None:
        result = render_markdown(
            f"{opening}\n\n<script>alert(1)</script>\n\n"
            '<p onclick="alert(2)">text</p>\n\n'
            f"[link](javascript:alert(3))\n\n{closing}",
            mock_request,
        )

        assert "<script" not in result
        assert "onclick" not in result
        assert "javascript:" not in result

    @_SLOT_WIDGETS
    def test_template_variable_in_the_slot_is_escaped(
        self, mock_request: HttpRequest, opening: str, closing: str
    ) -> None:
        result = render_markdown(
            f"{opening}\n\n{{{{ payload }}}}\n\n{closing}",
            mock_request,
            context={"payload": "<b>x</b>"},
        )

        assert "<b>x</b>" not in result
        assert "&lt;b&gt;x&lt;/b&gt;" in result


@pytest.mark.django_db
class TestMarkdownBodyMarking:
    """Which opening tags get markdown="1", and which are left alone."""

    def test_card_inside_a_grid_converts_its_body(
        self, mock_request: HttpRequest
    ) -> None:
        result = render_markdown(
            '<c-grid>\n\n<c-card title="One">\n\n**bold**\n\n</c-card>\n\n</c-grid>',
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

    def test_inline_code_holding_a_widget_tag_is_not_marked(
        self, mock_request: HttpRequest
    ) -> None:
        result = render_markdown("Write `<c-card>` to start one.", mock_request)

        assert 'markdown="1"' not in result
        assert "<code>&lt;c-card&gt;</code>" in result

    def test_tag_sharing_a_prefix_is_not_marked(
        self, mock_request: HttpRequest
    ) -> None:
        result = render_markdown("<c-cardx>text</c-cardx>", mock_request)

        assert 'markdown="1"' not in result

    def test_every_slot_emitting_widget_is_marked(self) -> None:
        slot_emitters = {
            "c-" + path.stem
            for path in _COTTON_TEMPLATES.glob("*.html")
            if re.search(
                r"{{\s*(slot|front|back)\b|markdown_body\s+(slot|front|back)\b",
                path.read_text(),
            )
        }

        slot_widgets = (
            slot_emitters & set(config.MARKDOWN_ALLOWED_TAGS) - _VERBATIM_SLOT_WIDGETS
        )

        assert slot_widgets
        assert slot_widgets <= set(config.MARKDOWN_BODY_TAGS)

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


_RAW_HTML_PARENTS = pytest.mark.parametrize(
    ("parent_opening", "parent_closing"),
    [("<div>", "</div>"), ("<details>\n<summary>More</summary>", "</details>")],
    ids=["div", "details"],
)


@pytest.mark.django_db
class TestSlotWidgetUnderRawHtml:
    """Under a parent render_markdown does not mark, the widget converts its own body."""

    @_RAW_HTML_PARENTS
    @_SLOT_WIDGETS
    def test_markdown_in_the_slot_renders(
        self,
        mock_request: HttpRequest,
        parent_opening: str,
        parent_closing: str,
        opening: str,
        closing: str,
    ) -> None:
        result = render_markdown(
            f"{parent_opening}\n\n{opening}\n\n**bold**\n\n"
            "| A | B |\n|---|---|\n| 1 | 2 |\n\n"
            f"{closing}\n\n{parent_closing}",
            mock_request,
        )

        assert "<strong>bold</strong>" in result
        assert "<table" in result
        assert "**bold**" not in result
        assert "markdown=" not in result

    @_RAW_HTML_PARENTS
    @_SLOT_WIDGETS
    def test_unsafe_markup_in_the_slot_is_stripped(
        self,
        mock_request: HttpRequest,
        parent_opening: str,
        parent_closing: str,
        opening: str,
        closing: str,
    ) -> None:
        result = render_markdown(
            f"{parent_opening}\n\n{opening}\n\n<script>alert(1)</script>\n\n"
            f"[link](javascript:alert(3))\n\n{closing}\n\n{parent_closing}",
            mock_request,
        )

        assert "<script" not in result
        assert "javascript:" not in result


def test_render_inline_markdown_bold_has_no_paragraph():
    result = render_inline_markdown(
        "**IMPORTANT:** First Class will route you to a provider."
    )

    assert (
        result
        == "<strong>IMPORTANT:</strong> First Class will route you to a provider."
    )
    assert isinstance(result, SafeString)


def test_render_inline_markdown_plain_text_is_unchanged():
    assert render_inline_markdown("Just some plain words.") == "Just some plain words."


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


@pytest.mark.parametrize(
    "text",
    [
        "# Title",
        "- a\n- b",
        "1. a\n2. b",
        "<table><tr><td>x</td></tr></table>",
    ],
)
def test_render_inline_markdown_drops_block_tags(text):
    result = render_inline_markdown(text)

    for tag in ("<h", "<ul", "<ol", "<li", "<table"):
        assert tag not in result


def test_render_inline_markdown_two_paragraphs_give_one_br():
    assert render_inline_markdown("one\n\ntwo") == "one<br>two"


def test_render_inline_markdown_snake_case_is_not_italicised():
    assert render_inline_markdown("snake_case_word") == "snake_case_word"


@pytest.mark.parametrize("text", ["", None])
def test_render_inline_markdown_empty_gives_empty_string(text):
    assert render_inline_markdown(text) == ""


def test_render_inline_markdown_link_keeps_href_and_gains_rel():
    result = render_inline_markdown("[docs](https://example.com)")

    assert 'href="https://example.com"' in result
    assert 'rel="noopener noreferrer"' in result

"""Tests for markdown_utils.py - focusing on custom cotton tag functionality."""

import lxml.html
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


@pytest.mark.django_db
class TestRenderMarkdownCustomTags:
    """Tests for custom cotton tag handling in render_markdown."""

    def test_c_youtube_with_title_and_caption_renders_a_captioned_embed_among_markdown(
        self, mock_request
    ):
        markdown_text = """# Tutorial

BEFORE

<c-youtube video_id="abc123" video_title="Test Video" caption="A helpful clip"></c-youtube>

AFTER with **bold**."""
        result = render_markdown(markdown_text, mock_request)

        assert isinstance(result, SafeString)
        assert "iframe" in result
        assert "youtube.com/embed/abc123" in result
        assert "Test Video" in result
        assert "<figure" in result
        assert "<figcaption" in result
        assert "A helpful clip" in result
        assert "Tutorial" in result
        assert "BEFORE" in result
        assert "AFTER with <strong>bold</strong>" in result

    def test_self_closing_c_youtube_without_caption_has_no_figcaption(
        self, mock_request
    ):
        markdown_text = '<c-youtube video_id="dQw4w9WgXcQ" />'
        result = render_markdown(markdown_text, mock_request)

        assert "iframe" in result
        assert "youtube.com/embed/dQw4w9WgXcQ" in result
        assert "<figcaption" not in result

    def test_c_pull_quote_without_attribution_has_no_figcaption(self, mock_request):
        markdown_text = "<c-pull-quote>Just the words.</c-pull-quote>"
        result = render_markdown(markdown_text, mock_request)

        assert "<c-pull-quote" not in result
        assert "<figure" in result
        assert "<blockquote" in result
        assert "Just the words." in result
        assert "<figcaption" not in result

    def test_c_pull_quote_cite_element_wraps_the_source_not_the_attribution(
        self, mock_request
    ):
        markdown_text = (
            '<c-pull-quote attribution="Robert Frost" source="A Servant to Servants">'
            "The only way out is through."
            "</c-pull-quote>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert "Robert Frost" in result
        assert "<cite>A Servant to Servants</cite>" in result
        assert "<cite>Robert Frost" not in result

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

    def test_c_pull_quote_unknown_attribute_is_stripped(self, mock_request):
        """An attribute not on the allow list for c-pull-quote is stripped."""
        markdown_text = '<c-pull-quote onclick="alert(1)">Words.</c-pull-quote>'
        result = render_markdown(markdown_text, mock_request)

        assert "onclick" not in result
        assert "alert(1)" not in result
        assert "Words." in result

    def test_c_equation_without_label_renders_a_generically_named_math_container(
        self, mock_request
    ):
        markdown_text = "<c-equation>E = mc^2</c-equation>"
        result = render_markdown(markdown_text, mock_request)

        assert "<c-equation" not in result
        assert 'x-data="equation"' in result
        assert 'role="math"' in result
        assert 'aria-label="Equation"' in result
        assert "E = mc^2" in result

    def test_c_equation_with_label_renders_label(self, mock_request):
        """A label drives both the accessible name and a visible reference."""
        markdown_text = '<c-equation label="3">a + b</c-equation>'
        result = render_markdown(markdown_text, mock_request)

        assert 'aria-label="Equation 3"' in result
        assert "(3)" in result

    def test_c_flashcard_renders_both_faces_behind_an_accessible_toggle(
        self, mock_request
    ):
        """A multi-line ``{# … #}`` comment in the template would show as text."""
        markdown_text = (
            "<c-flashcard>"
            '<c-slot name="front">**bold front**</c-slot>'
            '<c-slot name="back">**bold back**</c-slot>'
            "</c-flashcard>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert "<c-flashcard" not in result
        assert "<strong>bold front</strong>" in result
        assert "<strong>bold back</strong>" in result
        assert "<button" in result
        assert 'type="button"' in result
        assert "aria-pressed" in result
        assert 'x-data="flashcard"' in result
        assert 'data-size="standard"' in result
        assert "{#" not in result

    def test_c_flashcard_size_wide_widens_the_card(self, mock_request):
        """The attribute has to survive nh3 as well as reach the template."""
        markdown_text = (
            '<c-flashcard size="wide">'
            '<c-slot name="front">Question</c-slot>'
            '<c-slot name="back">Answer</c-slot>'
            "</c-flashcard>"
        )
        result = render_markdown(markdown_text, mock_request)

        assert 'data-size="wide"' in result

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

    def test_c_picture_renders_a_numbered_figure_with_a_button_lightbox(
        self, mock_request, site
    ):
        """The lightbox trigger is a button, so the keyboard reaches it."""
        self._make_image_file(site)

        class FakeInstance:
            def calculate_path_from_root(self, path):
                return path

        markdown_text = (
            '<c-picture src="images/cat.png" alt="A cat" number="2" '
            'title="Propeller diagram" />\n\nAfter.'
        )
        result = render_markdown(
            markdown_text, mock_request, context={"content_instance": FakeInstance()}
        )

        assert "<button" in result
        assert 'type="button"' in result
        assert "contentLightbox" in result
        assert "<dialog" in result
        page = lxml.html.fragment_fromstring(result, create_parent="main")
        (number,) = page.xpath("//*[@data-testid='picture-number']")
        assert "2" in number.text_content()
        # Distinct from alt="A cat" so this proves the title rendered in chrome.
        assert "Propeller diagram" in result
        assert page.xpath("./p[normalize-space()='After.']")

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
        """An unresolved src renders a fallback box, not a crash."""

        class FakeInstance:
            def calculate_path_from_root(self, path):
                return path

        markdown_text = '<c-picture src="nope.png" alt="x" />'
        result = render_markdown(
            markdown_text, mock_request, context={"content_instance": FakeInstance()}
        )

        assert 'data-fault="image-not-found"' in result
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

        assert 'data-wrap="true"' in wrapped
        assert 'data-wrap="false"' in unwrapped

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

    @pytest.mark.parametrize("columns", ["2", "4"])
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
class TestCAccordion:
    """Tests for the c-accordion cotton component."""

    def test_c_accordion_is_a_closed_details_titled_by_its_summary(self, mock_request):
        markdown_text = '<c-accordion title="My Section">Body text</c-accordion>'
        result = render_markdown(markdown_text, mock_request)

        assert "<c-accordion" not in result
        assert "<details" in result
        assert "<details open" not in result
        summary_start = result.index("<summary")
        summary_end = result.index("</summary>", summary_start)
        assert "My Section" in result[summary_start:summary_end]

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

    def test_c_card_without_title_or_src_renders_only_its_body(self, mock_request):
        result = render_markdown("<c-card>just a body</c-card>", mock_request)

        assert "<c-card" not in result
        assert "just a body" in result
        assert "<h3" not in result
        assert "<img" not in result
        assert 'data-testid="content-error"' not in result

    def test_c_card_title_renders_in_heading(self, mock_request):
        """The title attribute renders inside an <h3> heading."""
        markdown_text = '<c-card title="Card Title">body</c-card>'
        result = render_markdown(markdown_text, mock_request)

        assert "<h3" in result
        h3_start = result.index("<h3")
        h3_end = result.index("</h3>", h3_start)
        assert "Card Title" in result[h3_start:h3_end]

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
        """An unresolved src renders a fallback box, not a crash."""

        class FakeInstance:
            def calculate_path_from_root(self, path):
                return path

        markdown_text = '<c-card src="nope.png" alt="x">body</c-card>'
        result = render_markdown(
            markdown_text, mock_request, context={"content_instance": FakeInstance()}
        )

        assert 'data-fault="image-not-found"' in result
        assert "<img" not in result


@pytest.mark.django_db
class TestTaskList:
    """GitHub-style ``- [ ]`` task lists render as read-only checkbox inputs."""

    def test_task_items_in_a_checklist_render_as_disabled_checkboxes(
        self, mock_request
    ):
        markdown_text = (
            '<c-admonition type="checklist">\n'
            "- [ ] Back up your data\n"
            "- [x] Confirm the target environment\n"
            "</c-admonition>"
        )
        result = render_markdown(markdown_text, mock_request)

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

    def test_caption_is_escaped_and_inserted_as_first_table_child(self):
        from freedom_ls.content_engine.templatetags.content_tags import (
            inject_table_caption,
        )

        html = "<table><thead></thead></table>"
        result = inject_table_caption(html, '<script>alert("x")</script>')

        assert "<script>" not in result
        assert "&lt;script&gt;" in result
        assert (
            result.index("<table") < result.index("<caption") < result.index("<thead")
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
    def test_nested_audio_keeps_its_player_and_every_allow_listed_attribute(
        self, mock_request: HttpRequest, opening: str, closing: str
    ) -> None:
        audio_file("audio/bravo.mp3")

        result = _render_in_topic(
            f"{opening}\n\n"
            '<c-audio src="audio/bravo.mp3" label="Bravo" respelling="BRAH-voh" symbol="B">'
            f"</c-audio>\n\n{closing}",
            mock_request,
        )

        assert 'x-data="audioFile"' in result
        assert "<button" in result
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
class TestSelfClosingComponents:
    """The `<c-name ... />` form ends the component where the author closed it."""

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
        self, mock_request: HttpRequest, tag: str
    ) -> None:
        result = _render_in_topic(f"{tag}\n\nAfter.", mock_request)

        page = lxml.html.fragment_fromstring(result, create_parent="main")
        (paragraph,) = page.xpath("//p[normalize-space()='After.']")
        assert paragraph.getparent() is page
        assert len(page) > 1  # the component rendered too

    @override_settings(MARKDOWN_TEMPLATE_RENDER_ON=False)
    def test_attribute_values_holding_slashes_and_brackets_are_kept(
        self, mock_request: HttpRequest
    ) -> None:
        result = render_markdown(
            '<c-pull-quote cite="https://example.com/a/" source="x /> y" />\n\nAfter.',
            mock_request,
        )

        page = lxml.html.fragment_fromstring(result, create_parent="main")
        (quote,) = page.xpath("./c-pull-quote")
        assert quote.get("cite") == "https://example.com/a/"
        assert quote.get("source") == "x /> y"
        assert quote.text_content() == ""

    @pytest.mark.parametrize("template", ["Write `{tag}` here.", "```html\n{tag}\n```"])
    def test_tag_quoted_in_code_stays_as_written(
        self, mock_request: HttpRequest, template: str
    ) -> None:
        tag = '<c-youtube video_id="abc123" />'

        result = render_markdown(template.format(tag=tag), mock_request)

        (code,) = lxml.html.fromstring(result).xpath("//code")
        assert code.text_content().strip() == tag


@pytest.mark.django_db
class TestSlotWidgetUnderRawHtml:
    """Under a parent render_markdown does not mark, the widget converts its own body."""

    @_SLOT_WIDGETS
    def test_markdown_in_the_slot_renders(
        self,
        mock_request: HttpRequest,
        opening: str,
        closing: str,
    ) -> None:
        result = render_markdown(
            f"<div>\n\n{opening}\n\n**bold**\n\n"
            "| A | B |\n|---|---|\n| 1 | 2 |\n\n"
            f"{closing}\n\n</div>",
            mock_request,
        )

        assert "<strong>bold</strong>" in result
        assert "<table" in result
        assert "**bold**" not in result
        assert "markdown=" not in result

    @_SLOT_WIDGETS
    def test_unsafe_markup_in_the_slot_is_stripped(
        self,
        mock_request: HttpRequest,
        opening: str,
        closing: str,
    ) -> None:
        result = render_markdown(
            f"<div>\n\n{opening}\n\n<script>alert(1)</script>\n\n"
            f"[link](javascript:alert(3))\n\n{closing}\n\n</div>",
            mock_request,
        )

        assert "<script" not in result
        assert "javascript:" not in result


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

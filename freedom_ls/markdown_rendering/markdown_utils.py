import re
from copy import deepcopy
from functools import cache

import markdown
import nh3
from django_cotton.compiler_regex import CottonCompiler
from markdown.preprocessors import Preprocessor

from django.http import HttpRequest
from django.template import engines
from django.utils.safestring import SafeString, mark_safe

from freedom_ls.markdown_rendering.config import config

_cotton_compiler = CottonCompiler()


# md_in_html converts the body of an element marked markdown="1" only when its
# parent is marked too, so a card inside a grid needs the grid marked. Under an
# unmarked parent (raw HTML such as <div>, or a widget missing from
# MARKDOWN_BODY_TAGS) the body stays raw and the element keeps markdown="1";
# the widget template sees that and converts the body itself with
# {% markdown_body %}.
#
# An opening tag counts at the start of a line or straight after another tag.
# Inline code spans are matched first and returned untouched, so a tag quoted
# in inline code (`<c-card>`) is left alone.
@cache
def _markdown_body_opening(tags: tuple[str, ...]) -> re.Pattern[str]:
    return re.compile(
        r"(?P<code>(?P<ticks>`+).*?(?P=ticks))"
        r"|(?P<lead>^|>)(?P<space>\s*)<(?P<tag>"
        + "|".join(map(re.escape, tags))
        + r")(?=[\s>/])",
        re.MULTILINE,
    )


def _mark_opening(match: re.Match[str]) -> str:
    if match["code"] is not None:
        return match["code"]
    return f'{match["lead"]}{match["space"]}<{match["tag"]} markdown="1"'


class _MarkMarkdownBodies(Preprocessor):
    """Ask md_in_html to convert the body of every widget whose body is markdown."""

    def run(self, lines: list[str]) -> list[str]:
        pattern = _markdown_body_opening(tuple(config.MARKDOWN_BODY_TAGS))
        text = pattern.sub(_mark_opening, "\n".join(lines))
        return text.split("\n")


# nh3 parses as HTML, which ignores the slash in <c-name /> and takes the rest
# of the page as the component's body. Quoted attribute values may hold / and >.
# Tags quoted in code are already escaped by the time this runs.
@cache
def _self_closing_component(tags: tuple[str, ...]) -> re.Pattern[str]:
    return re.compile(
        r"<(?P<tag>"
        + "|".join(map(re.escape, tags))
        + r""")(?=[\s/])(?P<attrs>(?:"[^"]*"|'[^']*'|[^"'>/]|/(?!>))*+)/>"""
    )


def _close_components(html: str, tags: tuple[str, ...]) -> str:
    """Rewrite each `<c-name attrs />` as `<c-name attrs></c-name>`."""
    components = tuple(tag for tag in tags if tag.startswith("c-"))
    if not components:
        return html
    return _self_closing_component(components).sub(
        r"<\g<tag>\g<attrs>></\g<tag>>", html
    )


def render_markdown(
    markdown_text: str,
    request: HttpRequest | None,
    context: dict[str, object] | None = None,
) -> SafeString:
    context = context or {}

    md = markdown.Markdown(
        extensions=[
            "fenced_code",
            "md_in_html",
            "mdx_headdown",
            "tables",
            # Renders GitHub-style `- [ ]` / `- [x]` task lists as read-only
            # (disabled) checkbox inputs. Powers the `checklist` admonition.
            "pymdownx.tasklist",
        ]
    )
    md.parser.blockprocessors.deregister("code")  # Disable indented code blocks
    # Runs after fenced_code (25) has stashed code blocks and before md_in_html's
    # raw-HTML preprocessor (20) reads the markers.
    md.preprocessors.register(_MarkMarkdownBodies(md), "mark_markdown_bodies", 22)

    for key in config.MARKDOWN_ALLOWED_TAGS:
        md.block_level_elements.append(key)

    rendered_content = md.convert(markdown_text)

    # now clean it

    allowed_attribute_tags = config.MARKDOWN_ALLOWED_TAGS

    allowed_tags = deepcopy(nh3.ALLOWED_TAGS)
    allowed_tags.update(allowed_attribute_tags.keys())

    attributes = deepcopy(nh3.ALLOWED_ATTRIBUTES)
    for k, v in allowed_attribute_tags.items():
        attributes[k] = set(v)
    # A body left unconverted under an unmarked parent keeps markdown="1", so
    # its widget template knows to convert it.
    for tag in config.MARKDOWN_BODY_TAGS:
        if tag in attributes:
            attributes[tag].add("markdown")

    # Permit the read-only checkbox markup emitted by pymdownx.tasklist. The
    # checkboxes are always rendered `disabled`, so they carry no interactive
    # capability; allowing the tag through lets `- [ ]` task lists survive
    # sanitising. The `class` hooks let the frontend style the list.
    allowed_tags.add("input")
    attributes["input"] = {"type", "checked", "disabled", "class"}
    attributes["li"] = {"class"}
    attributes["ul"] = {"class"}

    rendered_content = _close_components(
        rendered_content, tuple(allowed_attribute_tags)
    )
    rendered_content = nh3.clean(
        rendered_content, tags=allowed_tags, attributes=attributes
    )

    # do the cotton rendering

    if config.MARKDOWN_TEMPLATE_RENDER_ON:
        # Cotton's loader normally compiles `<c-foo>` to `{% cotton foo %}` when
        # reading templates from disk. Since we're rendering from a string we
        # have to invoke the compiler directly before handing the source to the
        # template engine.
        compiled = _cotton_compiler.process(rendered_content)
        template = engines["django"].from_string(compiled)
        # Template.render already returns SafeString; the backend stub types it as str.
        content = SafeString(template.render(context, request))  # nosec B703 B308  # the template source is nh3-sanitised and Django's engine autoescapes variables
    else:
        content = mark_safe(rendered_content)  # noqa: S308  # nosec B308 B703  # content is nh3.clean output  # nosemgrep: python.django.security.audit.avoid-mark-safe.avoid-mark-safe

    return content


_INLINE_MARKDOWN_TAGS = {"strong", "em", "code", "a", "br", "p"}
_PARAGRAPH_BREAK = re.compile(r"</p>\s*<p>")


def render_inline_markdown(markdown_text: str | None) -> SafeString:
    """Markdown for a one-line field: bold, italic, code and links only.

    Paragraph breaks become <br> and the <p> wrappers go, so the result sits
    inside the caller's own <p>. There is no Cotton pass: a one-line field
    holds no components.
    """
    if not markdown_text:
        return SafeString("")
    html = markdown.markdown(markdown_text)
    html = nh3.clean(html, tags=_INLINE_MARKDOWN_TAGS, attributes={"a": {"href"}})
    html = _PARAGRAPH_BREAK.sub("<br>", html)
    html = html.replace("<p>", "").replace("</p>", "")
    return SafeString(html)  # nosec B703 B308  # the HTML is nh3.clean output

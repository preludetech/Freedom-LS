from __future__ import annotations

import re
from urllib.parse import urlparse

from django import template
from django.utils.html import escape
from django.utils.safestring import SafeString

from freedom_ls.content_base.models import BaseContent
from freedom_ls.content_engine.config import config
from freedom_ls.content_engine.models import Article, File, Topic
from freedom_ls.content_engine.models.articles import ArticleQuerySet
from freedom_ls.form_engine.models import Form
from freedom_ls.icons.render import render_icon
from freedom_ls.markdown_rendering.markdown_utils import render_markdown

register = template.Library()


@register.simple_tag
def admonition_config(admonition_type: str) -> dict[str, str]:
    """Return the registry entry for *admonition_type*.

    Looks up ``config.ADMONITION_TYPES`` and returns the matching entry.
    Unknown types fall back to the ``"default"`` entry so templates never
    need to handle a missing key.

    Usage: ``{% admonition_config type as cfg %}``
    """
    registry = config.ADMONITION_TYPES
    return registry.get(admonition_type, registry["default"])


@register.simple_tag
def admonition_icon(cfg: dict[str, str], css_class: str = "size-5") -> SafeString:
    """Render an icon SVG for an admonition config dict.

    Delegates to ``render_icon`` using ``cfg["icon"]`` as the primary name
    and ``cfg["icon_fallback"]`` (optional) as the explicit fallback.
    When ``icon`` is empty or missing the ``"info"`` semantic icon is used.

    Usage: ``{% admonition_icon cfg as icon_svg %}``
    """
    return render_icon(
        cfg.get("icon", ""),
        cfg.get("icon_fallback", ""),
        default_semantic="info",
        css_class=css_class,
    )


_FIRST_TABLE_RE = re.compile(r"<table[^>]*>", re.IGNORECASE)


@register.filter
def inject_table_caption(rendered_html: str, caption: str) -> SafeString:
    """Insert a ``<caption>`` as the first child of the first ``<table>``.

    The markdown ``tables`` extension emits no caption, so this splices one in
    to give the table a real, SR-associated accessible caption. The element is
    inserted unstyled — caption styling is supplied declaratively by the
    ``<c-table>`` wrapper's ``[&_caption]:`` Tailwind variants in
    ``cotton/table.html``, alongside the rest of the table styling. The caption
    text is escaped (it is author input). If there is no ``<table>`` (or no
    caption), the input is returned unchanged.

    ``rendered_html`` is the slot of a ``<c-table>``: markup that
    ``render_markdown`` converted and nh3 sanitised before Cotton rendered the
    template, so it is trusted as such and the only untrusted input (``caption``) is
    escaped, so the assembled string is safe to return as a ``SafeString``.
    """
    if not caption:
        return SafeString(rendered_html)  # nosec B703 B308  # rendered_html is render_markdown output, already nh3-sanitised
    match = _FIRST_TABLE_RE.search(rendered_html)
    if not match:
        return SafeString(rendered_html)  # nosec B703 B308  # rendered_html is render_markdown output, already nh3-sanitised
    caption_html = f"<caption>{escape(caption)}</caption>"
    insert_at = match.end()
    return SafeString(  # nosec B703 B308  # sanitised markup plus a caption escaped on the line above
        rendered_html[:insert_at] + caption_html + rendered_html[insert_at:]
    )


@register.filter
def safe_url(value: str | None) -> str:
    """Return ``value`` only when it is a safe link target.

    Permits http(s) URLs and relative URLs; blocks dangerous schemes
    (``javascript:``, ``data:``, ``vbscript:``, …) so author-supplied values
    can be emitted into URL attributes without smuggling executable content.

    The sole consumer is the non-navigable ``blockquote[cite]`` attribute, so a
    scheme-less (relative) value is treated as safe. If reused for a navigable
    attribute (``href``/``src``), scheme-relative ``//host`` values should be
    re-evaluated for that context.
    """
    if not value:
        return ""
    try:
        scheme = urlparse(value).scheme.lower()
    except ValueError:
        # Malformed input (e.g. an unterminated IPv6 literal) fails closed.
        return ""
    if scheme in ("", "http", "https"):
        return value
    return ""


_RESPELLING_SEPARATOR_RE = re.compile(r"([^\w']+)")


@register.filter
def respelling_parts(respelling: str) -> list[tuple[str, bool]]:
    """Split a pronunciation respelling into ``(text, stressed)`` pieces.

    A syllable in capitals among lower-case ones is the stressed one:
    ``"no-VEM-ber"`` marks ``VEM``. Separators come back as their own
    unstressed pieces, so joining the texts gives the respelling as authored.
    A respelling written all in capitals marks no stress, because nothing in
    it stands out.

    Usage: ``{% for text, stressed in respelling|respelling_parts %}``
    """
    pieces = [piece for piece in _RESPELLING_SEPARATOR_RE.split(respelling) if piece]
    syllables = [piece for piece in pieces if any(char.isalpha() for char in piece)]
    has_contrast = any(not syllable.isupper() for syllable in syllables)
    return [(piece, has_contrast and piece.isupper()) for piece in pieces]


@register.filter  # (needs_context=True)
def get_file_by_path(file_path, content_instance):
    """
    Template filter to look up a File object by its file_path.

    Usage: {{ "path/to/image.jpg"|get_file_by_path }}

    """

    if not file_path:
        return None
    file_path = file_path.strip()

    if not file_path:
        return None

    final_path = content_instance.calculate_path_from_root(file_path)

    try:
        return File.objects.not_retired().get(file_path=final_path)
    except File.DoesNotExist:
        return None
    except File.MultipleObjectsReturned:
        # In case of duplicates, return the first one
        return File.objects.not_retired().filter(file_path=final_path).first()


@register.simple_tag(takes_context=True)
def markdown(context, value):
    """
    Template tag to render markdown content.

    Usage: {% markdown content %}
    """
    request = context.get("request")
    return render_markdown(value, request)


@register.simple_tag(takes_context=True)
def markdown_body(
    context: template.Context, value: str, unconverted: str
) -> SafeString | str:
    """Emit a slot widget's body, converting it only if render_markdown could not.

    render_markdown converts a widget's body in its one markdown pass, except
    under a parent it does not mark (raw HTML such as <div>, or a widget missing
    from MARKDOWN_BODY_TAGS). There the widget keeps its markdown="1" attribute
    and its body is still markdown, so it is converted here. Interactive widgets
    nested in such a body are sanitised a second time and lose their scripting.

    Usage: {% markdown_body slot markdown %}
    """
    if unconverted:
        return render_markdown(value, context.get("request"))
    return value


@register.filter
def get_content_by_path(file_path, content_instance):
    """
    Template filter to look up a content object (Topic or Form) by its file_path.

    Usage: {{ "path/to/content.md"|get_content_by_path:content_instance }}
    """
    if not file_path:
        return None

    final_path = content_instance.calculate_path_from_root(file_path)

    # Try to find as Topic first
    try:
        return Topic.objects.not_retired().get(file_path=final_path)
    except Topic.DoesNotExist:
        pass
    except Topic.MultipleObjectsReturned:
        return Topic.objects.not_retired().filter(file_path=final_path).first()

    # Try to find as Form
    try:
        return Form.objects.not_retired().get(file_path=final_path)
    except Form.DoesNotExist:
        pass
    except Form.MultipleObjectsReturned:
        return Form.objects.not_retired().filter(file_path=final_path).first()

    return None


@register.filter
def get_published_article_by_path(
    file_path: str | None, content_instance: BaseContent
) -> Article | None:
    """Look up a published Article by its file_path, relative to *content_instance*.

    Usage: ``{{ "../other.md"|get_published_article_by_path:content_instance }}``
    """
    file_path = (file_path or "").strip()
    if not file_path:
        return None

    final_path = content_instance.calculate_path_from_root(file_path)

    # Filter on the content's own site, not the thread-local one: body markdown
    # is also rendered where no request has pinned a site.
    return (
        ArticleQuerySet(model=Article)
        .filter(site_id=content_instance.site_id, file_path=final_path)
        .published()
        .not_retired()
        .first()
    )


@register.filter
def clip_time(seconds: float, total: float | None) -> str:
    """Format *seconds* as ``m:ss``, or ``h:mm:ss`` when *total* is an hour or more.

    Both values are floored so elapsed time never reads past the total at the
    end of a clip. With no *total* the result is ``m:ss``. The audio clip's
    Alpine helper applies the same rules so server and browser text agree.
    """
    whole = int(seconds)
    if total is not None and int(total) >= 3600:
        hours, remainder = divmod(whole, 3600)
        minutes, secs = divmod(remainder, 60)
        return f"{hours}:{minutes:02d}:{secs:02d}"
    minutes, secs = divmod(whole, 60)
    return f"{minutes}:{secs:02d}"


@register.filter
def spoken_duration(seconds: float) -> str:
    """Spell *seconds* out for screen readers, e.g. ``1 minute 12 seconds``.

    Floored, singular for 1, zero units left out, and ``0 seconds`` for zero.
    """
    whole = int(seconds)
    hours, remainder = divmod(whole, 3600)
    minutes, secs = divmod(remainder, 60)
    parts = [
        f"{value} {unit}{'' if value == 1 else 's'}"
        for value, unit in ((hours, "hour"), (minutes, "minute"), (secs, "second"))
        if value
    ]
    return " ".join(parts) or "0 seconds"


@register.filter
def clip_value_text(seconds: float, total: float | None) -> str:
    """The seek bar's ``aria-valuetext``: ``<elapsed> of <total>`` in words.

    With no *total* it is just the spoken elapsed time.
    """
    if total is None:
        return spoken_duration(seconds)
    return f"{spoken_duration(seconds)} of {spoken_duration(total)}"

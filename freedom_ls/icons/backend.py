from __future__ import annotations

import functools
import re
from collections.abc import Iterable

from django.utils.html import escape
from django.utils.module_loading import import_string

from freedom_ls.icons import registry
from freedom_ls.icons.config import config
from freedom_ls.icons.loader import DEFAULT_ICON_SIZE, load_iconify_data


class UnknownIconError(LookupError):
    """An icon name that no source has registered."""

    @classmethod
    def for_name(
        cls, name: str, set_name: str, registered: Iterable[str]
    ) -> UnknownIconError:
        message = f"Unknown icon name {name!r} (active icon set {set_name!r})."
        matches = registry.suggest(name, registered)
        if matches:
            message += f" Did you mean: {', '.join(matches)}?"
        message += " Add it with SEMANTIC_ICONS_NAMES, or register_names() in an AppConfig.ready()."
        return cls(message)


_DANGEROUS_SVG_PATTERN = re.compile(r"<script|<foreignObject|on\w+\s*=", re.IGNORECASE)


def _validate_svg_body(body: str) -> str:
    """Reject SVG bodies that contain potentially dangerous content."""
    if _DANGEROUS_SVG_PATTERN.search(body):
        raise ValueError("SVG body contains potentially dangerous content")
    return body


class IconBackend:
    """Base class for custom icon backends."""

    def render(
        self,
        semantic_name: str,
        variant: str = "outline",
        css_class: str = "size-5",
        aria_label: str = "",
    ) -> str:
        raise NotImplementedError("Subclasses must implement render()")


def build_svg(
    set_name: str,
    lookup_name: str,
    css_class: str,
    aria_label: str,
    data_name: str = "",
) -> str:
    """Build an SVG string from an iconify-JSON entry.

    Shared between :class:`DefaultIconBackend` (semantic-name path) and
    :func:`~freedom_ls.icons.render.render_icon` (literal-glyph path). Caller is
    responsible for having already determined the suffixed `lookup_name` to use.

    An icon with an `aria_label` is an image with that name. One without is
    decorative and hidden from assistive technology, so an icon beside a label
    or inside a named control adds nothing to what is read out. `data_name`,
    when given, is written as `data-icon` so markup can be checked for which
    icon it drew without reading the path data.
    """
    data = load_iconify_data(set_name)
    icons = data["icons"]
    if lookup_name not in icons:
        raise KeyError(f"Icon '{lookup_name}' not found in '{set_name}' Iconify JSON")
    icon_data = icons[lookup_name]

    body = _validate_svg_body(icon_data["body"])
    width = int(icon_data.get("width", data.get("width", DEFAULT_ICON_SIZE)))
    height = int(icon_data.get("height", data.get("height", DEFAULT_ICON_SIZE)))

    if aria_label:
        accessibility = f'role="img" aria-label="{escape(aria_label)}"'
    else:
        accessibility = 'aria-hidden="true"'
    data_attribute = f' data-icon="{escape(data_name)}"' if data_name else ""

    # width/height are the icon's only intrinsic size. Without them a
    # viewBox-only svg falls back to width:100% and fills its container
    # whenever the size-* class is unavailable. CSS beats these attributes,
    # so the class still wins once the stylesheet loads.
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" '
        f'class="inline {escape(css_class)}" {accessibility}{data_attribute}>'
        f"{body}</svg>"
    )


def variant_lookup_name(set_name: str, glyph: str, variant: str) -> str:
    """The glyph name to look up for `variant`, after checking the set supports it."""
    set_config = registry.icon_sets()[set_name]
    if variant not in set_config.variants:
        raise ValueError(
            f"Variant {variant!r} is not supported by icon set {set_name!r}. "
            f"Supported variants: {sorted(set_config.variants)}"
        )
    suffix = set_config.variants[variant]
    return glyph + suffix if suffix else glyph


class DefaultIconBackend(IconBackend):
    """Default backend that renders icons from iconify JSON data."""

    def render(
        self,
        semantic_name: str,
        variant: str = "outline",
        css_class: str = "size-5",
        aria_label: str = "",
    ) -> str:
        # No caching needed: attribute access on config is trivial, and
        # load_iconify_data() already caches its result.
        icon_set_name: str = config.SEMANTIC_ICONS_SET

        resolution = registry.resolve(semantic_name, icon_set_name)
        if not isinstance(resolution, registry.Glyph):
            raise TypeError(f"{semantic_name!r} did not resolve to a glyph")
        lookup_name = variant_lookup_name(icon_set_name, resolution.glyph, variant)

        try:
            return build_svg(
                set_name=icon_set_name,
                lookup_name=lookup_name,
                css_class=css_class,
                aria_label=aria_label,
                data_name=semantic_name,
            )
        except KeyError:
            # Re-raise with the semantic-name context the original exception had.
            raise KeyError(
                f"Icon '{lookup_name}' not found in '{icon_set_name}' Iconify JSON "
                f"(semantic_name={semantic_name!r}, variant={variant!r})"
            ) from None


@functools.cache
def get_icon_backend() -> IconBackend:
    """Return the configured icon backend, or the default backend.

    Result is cached for the process lifetime. In tests that use
    ``override_settings(SEMANTIC_ICONS_BACKEND=...)``, call
    ``get_icon_backend.cache_clear()`` before and after the test.
    """
    backend_path: str | None = config.SEMANTIC_ICONS_BACKEND
    if backend_path is None:
        return DefaultIconBackend()
    backend_class: type[IconBackend] = import_string(backend_path)
    return backend_class()

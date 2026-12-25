from __future__ import annotations

import functools
from collections.abc import Iterable

from django.utils.html import escape
from django.utils.module_loading import import_string

from freedom_ls.icons import registry
from freedom_ls.icons.config import config
from freedom_ls.icons.loader import DEFAULT_ICON_SIZE, IconEntry, load_iconify_data
from freedom_ls.icons.svg import _validate_svg_body


class UnknownIconError(LookupError):
    """An icon name that no source has registered.

    `suggestions` holds the registered names close to the one asked for.
    """

    def __init__(self, message: str, *, suggestions: list[str]) -> None:
        super().__init__(message)
        self.suggestions = suggestions

    @classmethod
    def for_name(
        cls, name: str, set_name: str, registered: Iterable[str]
    ) -> UnknownIconError:
        message = f"Unknown icon name {name!r} (active icon set {set_name!r})."
        # A template can pass None or another non-string as the name.
        matches = registry.suggest(name, registered) if isinstance(name, str) else []
        if matches:
            message += f" Did you mean: {', '.join(matches)}?"
        message += " Add it with SEMANTIC_ICONS_NAMES, or register_names() in an AppConfig.ready()."
        return cls(message, suggestions=matches)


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


def _number(value: float) -> str:
    # The default six significant digits would round a large or precise viewBox.
    return f"{value:.12g}"


def svg_markup(
    entry: IconEntry, css_class: str, aria_label: str, data_name: str = ""
) -> str:
    """The inline `<svg>` for an icon entry whose body has been validated.

    An icon with an `aria_label` is an image with that name. One without is
    decorative and hidden from assistive technology, so an icon beside a label
    or inside a named control adds nothing to what is read out. `data_name`,
    when given, is written as `data-icon` so markup can be checked for which
    icon it drew without reading the path data.
    """
    left = entry.get("left", 0)
    top = entry.get("top", 0)
    width = entry.get("width", DEFAULT_ICON_SIZE)
    height = entry.get("height", DEFAULT_ICON_SIZE)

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
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{_number(left)} {_number(top)} {_number(width)} {_number(height)}" '
        f'width="{_number(width)}" height="{_number(height)}" '
        f'class="inline {escape(css_class)}" {accessibility}{data_attribute}>'
        f"{entry['body']}</svg>"
    )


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
    """
    data = load_iconify_data(set_name)
    icons = data["icons"]
    if lookup_name not in icons:
        raise KeyError(f"Icon '{lookup_name}' not found in '{set_name}' Iconify JSON")
    icon_data = icons[lookup_name]

    entry: IconEntry = {
        "body": _validate_svg_body(icon_data["body"]),
        "left": icon_data.get("left", data.get("left", 0)),
        "top": icon_data.get("top", data.get("top", 0)),
        "width": int(icon_data.get("width", data.get("width", DEFAULT_ICON_SIZE))),
        "height": int(icon_data.get("height", data.get("height", DEFAULT_ICON_SIZE))),
    }
    return svg_markup(entry, css_class, aria_label, data_name)


def variant_lookup_name(set_name: str, glyph: str, variant: str) -> str:
    """The glyph name to look up for `variant`.

    A variant the set lacks but another set has draws the set's outline glyph, so a
    template written for one set still renders on another. So does a glyph with no form
    for one of the set's partial variants. A variant no set has raises.
    """
    sets = registry.icon_sets()
    set_config = sets[set_name]
    variants = set_config.variants
    if variant not in variants:
        known = any(variant in other.variants for other in sets.values())
        if not known or "outline" not in variants:
            raise ValueError(
                f"Variant {variant!r} is not supported by icon set {set_name!r}. "
                f"Supported variants: {sorted(variants)}"
            )
        variant = "outline"
    suffix = variants[variant]
    if not suffix:
        return glyph
    if (
        variant in set_config.partial_variants
        and glyph + suffix not in load_iconify_data(set_name)["icons"]
    ):
        return glyph
    return glyph + suffix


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
        if isinstance(resolution, registry.OwnSvg):
            return svg_markup(
                resolution.entry, css_class, aria_label, data_name=semantic_name
            )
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

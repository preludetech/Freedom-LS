"""The registry of every icon name the app can draw, and how each name resolves.

Names come from the built-in table and from the host's SEMANTIC_ICONS_NAMES. The
merged view is built on first read and dropped by `clear_cache()`.
"""

from __future__ import annotations

import difflib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from freedom_ls.icons.config import config
from freedom_ls.icons.loader import IconEntry
from freedom_ls.icons.mappings import ICON_SETS, IconSetConfig
from freedom_ls.icons.semantic_names import SEMANTIC_ICON_NAMES

Source = str  # "builtin" or "host"
RestyledBy = Literal["SEMANTIC_ICONS_SVG", "SEMANTIC_ICONS_OVERRIDES"]


@dataclass(frozen=True)
class OwnSvg:
    entry: IconEntry


@dataclass(frozen=True)
class Glyph:
    set_name: str
    glyph: str


Resolution = OwnSvg | Glyph


@dataclass(frozen=True)
class NameEntry:
    name: str
    source: Source
    glyphs: Mapping[str, str]
    restyled_by: RestyledBy | None


@dataclass(frozen=True)
class _MergedView:
    names: dict[str, NameEntry]
    sets: dict[str, IconSetConfig]
    overrides: dict[str, str]


_view: _MergedView | None = None


def _valid_host_names(value: object) -> dict[str, dict[str, str]]:
    """The well-formed entries of SEMANTIC_ICONS_NAMES; anything else is skipped."""
    if not isinstance(value, dict):
        return {}
    return {
        name: dict(glyphs)
        for name, glyphs in value.items()
        if isinstance(name, str)
        and isinstance(glyphs, dict)
        and all(isinstance(k, str) and isinstance(v, str) for k, v in glyphs.items())
    }


def _valid_overrides(value: object) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {k: v for k, v in value.items() if isinstance(k, str) and isinstance(v, str)}


def _build() -> _MergedView:
    sets = dict(ICON_SETS)
    overrides = _valid_overrides(config.SEMANTIC_ICONS_OVERRIDES)
    names: dict[str, NameEntry] = {}
    for name in SEMANTIC_ICON_NAMES:
        glyphs = {
            set_name: set_config.mapping[name]
            for set_name, set_config in sets.items()
            if name in set_config.mapping
        }
        names[name] = NameEntry(name, "builtin", glyphs, None)
    # A host name that is already registered keeps its existing owner.
    for name, glyphs in _valid_host_names(config.SEMANTIC_ICONS_NAMES).items():
        if name not in names:
            names[name] = NameEntry(name, "host", glyphs, None)
    for name, entry in names.items():
        if name in overrides:
            names[name] = NameEntry(
                entry.name, entry.source, entry.glyphs, "SEMANTIC_ICONS_OVERRIDES"
            )
    return _MergedView(names=names, sets=sets, overrides=overrides)


def _view_or_build() -> _MergedView:
    global _view
    if _view is None:
        _view = _build()
    return _view


def clear_cache() -> None:
    """Drop the merged view so the next read sees the current settings."""
    global _view
    _view = None


def is_registered(name: str) -> bool:
    return name in _view_or_build().names


def registered_names() -> list[str]:
    return list(_view_or_build().names)


def icon_sets() -> dict[str, IconSetConfig]:
    return dict(_view_or_build().sets)


def entries() -> dict[str, NameEntry]:
    return dict(_view_or_build().names)


def suggest(word: str, candidates: Iterable[str]) -> list[str]:
    """Up to three of `candidates` that are close to `word`, best match first."""
    return difflib.get_close_matches(word, list(candidates), n=3)


def resolve(name: str, set_name: str) -> Resolution:
    """What to draw for `name` in `set_name`: the active set's override, else the glyph."""
    from freedom_ls.icons.backend import UnknownIconError

    view = _view_or_build()
    entry = view.names.get(name)
    if entry is None:
        raise UnknownIconError.for_name(name, set_name, view.names)
    # Overrides name glyphs in the active set, so they apply to that set alone.
    if set_name == config.SEMANTIC_ICONS_SET and name in view.overrides:
        return Glyph(set_name, view.overrides[name])
    glyph = entry.glyphs.get(set_name) or view.sets[set_name].mapping.get(name)
    if glyph is None:
        raise KeyError(f"{name!r} ({entry.source}) has nothing to draw in {set_name!r}")
    return Glyph(set_name, glyph)

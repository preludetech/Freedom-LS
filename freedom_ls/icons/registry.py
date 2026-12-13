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
    host_conflicts: list[str]
    names_shape_errors: list[str]


_view: _MergedView | None = None


def _valid_host_names(value: object) -> tuple[dict[str, dict[str, str]], list[str]]:
    """The well-formed entries of SEMANTIC_ICONS_NAMES, and a message per malformed part.

    Anything malformed is skipped so the rest of the registry still builds.
    """
    if not isinstance(value, dict):
        return {}, [
            f"SEMANTIC_ICONS_NAMES must be a dict of name -> {{set: glyph}}, "
            f"not {type(value).__name__}."
        ]
    valid: dict[str, dict[str, str]] = {}
    errors: list[str] = []
    for name, glyphs in value.items():
        if not isinstance(name, str):
            errors.append(f"SEMANTIC_ICONS_NAMES key {name!r} must be a string.")
        elif not isinstance(glyphs, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in glyphs.items()
        ):
            errors.append(
                f"SEMANTIC_ICONS_NAMES[{name!r}] must be a dict of set name -> glyph "
                "name, both strings."
            )
        else:
            valid[name] = dict(glyphs)
    return valid, errors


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
    host_names, shape_errors = _valid_host_names(config.SEMANTIC_ICONS_NAMES)
    conflicts: list[str] = []
    # A host name that is already registered keeps its existing owner.
    for name, glyphs in host_names.items():
        if name in names:
            conflicts.append(name)
        else:
            names[name] = NameEntry(name, "host", glyphs, None)
    for name, entry in names.items():
        if name in overrides:
            names[name] = NameEntry(
                entry.name, entry.source, entry.glyphs, "SEMANTIC_ICONS_OVERRIDES"
            )
    return _MergedView(
        names=names,
        sets=sets,
        overrides=overrides,
        host_conflicts=conflicts,
        names_shape_errors=shape_errors,
    )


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


def host_name_conflicts() -> list[str]:
    """SEMANTIC_ICONS_NAMES keys that are already registered by another owner."""
    return list(_view_or_build().host_conflicts)


def names_shape_errors() -> list[str]:
    """What is malformed in SEMANTIC_ICONS_NAMES, found while building the registry."""
    return list(_view_or_build().names_shape_errors)


def glyph_for(name: str, set_name: str) -> str | None:
    """The glyph `name` has in `set_name` before overrides, or None when it has none."""
    view = _view_or_build()
    entry = view.names.get(name)
    if entry is None or set_name not in view.sets:
        return None
    return entry.glyphs.get(set_name) or view.sets[set_name].mapping.get(name)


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

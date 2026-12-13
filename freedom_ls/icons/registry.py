"""The registry of every icon name the app can draw, and how each name resolves.

Names come from the built-in table, from reusable apps that call `register_names()`
and from the host's SEMANTIC_ICONS_NAMES. The merged view is built on first read and
dropped by `clear_cache()`; app registrations survive it.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Collection, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from django.core.exceptions import ImproperlyConfigured

from freedom_ls.icons import svg
from freedom_ls.icons.config import CustomSetDefinition, config
from freedom_ls.icons.loader import IconEntry
from freedom_ls.icons.mappings import ICON_SETS, IconSetConfig
from freedom_ls.icons.semantic_names import SEMANTIC_ICON_NAMES

SET_NAME_PATTERN = re.compile(r"[a-z0-9_-]+")

Source = str  # "builtin", "host" or "app:<label>"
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
    own_svg: dict[str, str | Path]
    overrides: dict[str, str]
    host_conflicts: list[str]
    names_shape_errors: list[str]
    unregistered_svg_keys: list[str]
    svg_shape_errors: list[str]
    set_shape_errors: list[str]
    override_shape_errors: list[str]


# name -> (app label, {set: glyph}); changed in place, never rebound.
_app_log: dict[str, tuple[str, dict[str, str]]] = {}
_view: _MergedView | None = None
# Set once the first read has built a view; never reset by clear_cache().
_built_once = False
_isolated = False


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


def _valid_overrides(value: object) -> tuple[dict[str, str], list[str]]:
    """The well-formed entries of SEMANTIC_ICONS_OVERRIDES, and a message per malformed part."""
    if not isinstance(value, dict):
        return {}, [
            f"SEMANTIC_ICONS_OVERRIDES must be a dict of name -> glyph name, "
            f"not {type(value).__name__}."
        ]
    valid: dict[str, str] = {}
    errors: list[str] = []
    for name, glyph in value.items():
        if isinstance(name, str) and isinstance(glyph, str):
            valid[name] = glyph
        else:
            errors.append(
                f"SEMANTIC_ICONS_OVERRIDES[{name!r}] must map a name to a glyph "
                "name, both strings."
            )
    return valid, errors


def _valid_own_svg(value: object) -> tuple[dict[str, str | Path], list[str]]:
    """The well-formed entries of SEMANTIC_ICONS_SVG, and a message per malformed part."""
    if not isinstance(value, dict):
        return {}, [
            f"SEMANTIC_ICONS_SVG must be a dict of name -> file path, "
            f"not {type(value).__name__}."
        ]
    valid: dict[str, str | Path] = {}
    errors: list[str] = []
    for name, path in value.items():
        if not isinstance(name, str):
            errors.append(f"SEMANTIC_ICONS_SVG key {name!r} must be a string.")
        elif not isinstance(path, str | Path):
            errors.append(
                f"SEMANTIC_ICONS_SVG[{name!r}] must be a file path, a string or a "
                f"Path, not {type(path).__name__}."
            )
        else:
            valid[name] = path
    return valid, errors


def _valid_custom_sets(
    value: object,
) -> tuple[dict[str, IconSetConfig], list[str]]:
    """The well-formed entries of SEMANTIC_ICONS_SETS, and a message per malformed part."""
    if not isinstance(value, dict):
        return {}, [
            f"SEMANTIC_ICONS_SETS must be a dict of set name -> definition, "
            f"not {type(value).__name__}."
        ]
    valid: dict[str, IconSetConfig] = {}
    errors: list[str] = []
    for set_name, definition in value.items():
        problem = _custom_set_problem(set_name, definition)
        if problem is not None:
            errors.append(f"SEMANTIC_ICONS_SETS[{set_name!r}] {problem}")
            continue
        typed: CustomSetDefinition = definition
        valid[set_name] = IconSetConfig(
            mapping=dict(typed["mapping"]),
            variants=dict(typed.get("variants", {"outline": None})),
            data=typed["data"],
        )
    return valid, errors


def _custom_set_problem(set_name: object, definition: object) -> str | None:
    """What is wrong with one SEMANTIC_ICONS_SETS entry, or None when it is well formed."""
    if not isinstance(set_name, str):
        return "key must be a string."
    if not SET_NAME_PATTERN.fullmatch(set_name):
        return "name may use only lowercase letters, digits, '_' and '-'."
    if set_name in ICON_SETS:
        return "name is a shipped icon set; choose a different name."
    if not isinstance(definition, dict):
        return "must be a dict with 'data' and 'mapping'."
    if not isinstance(definition.get("data"), str | Path):
        return "needs 'data': the path to an Iconify JSON file."
    mapping = definition.get("mapping")
    if not isinstance(mapping, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in mapping.items()
    ):
        return "needs 'mapping': a dict of icon name -> glyph name."
    variants = definition.get("variants", {"outline": None})
    if not isinstance(variants, dict) or not all(
        isinstance(k, str) and (v is None or isinstance(v, str))
        for k, v in variants.items()
    ):
        return "'variants' must be a dict of variant name -> suffix or None."
    if "outline" not in variants:
        return "'variants' must include 'outline', the variant drawn by default."
    return None


def _build() -> _MergedView:
    custom_sets, set_errors = _valid_custom_sets(config.SEMANTIC_ICONS_SETS)
    sets = {**ICON_SETS, **{k: v for k, v in custom_sets.items() if k not in ICON_SETS}}
    overrides, override_errors = _valid_overrides(config.SEMANTIC_ICONS_OVERRIDES)
    names: dict[str, NameEntry] = {}
    for name in SEMANTIC_ICON_NAMES:
        glyphs = {
            set_name: set_config.mapping[name]
            for set_name, set_config in sets.items()
            if name in set_config.mapping
        }
        names[name] = NameEntry(name, "builtin", glyphs, None)
    for name, (app_label, app_glyphs) in _app_log.items():
        names[name] = NameEntry(name, f"app:{app_label}", dict(app_glyphs), None)
    host_names, shape_errors = _valid_host_names(config.SEMANTIC_ICONS_NAMES)
    conflicts: list[str] = []
    # A host name that is already registered keeps its existing owner.
    for name, glyphs in host_names.items():
        if name in names:
            conflicts.append(name)
        else:
            names[name] = NameEntry(name, "host", glyphs, None)
    svg_values, svg_errors = _valid_own_svg(config.SEMANTIC_ICONS_SVG)
    own_svg = {name: path for name, path in svg_values.items() if name in names}
    unregistered = [name for name in svg_values if name not in names]
    for name, entry in names.items():
        restyled_by: RestyledBy | None = None
        if name in own_svg:
            restyled_by = "SEMANTIC_ICONS_SVG"
        elif name in overrides:
            restyled_by = "SEMANTIC_ICONS_OVERRIDES"
        if restyled_by is not None:
            names[name] = NameEntry(entry.name, entry.source, entry.glyphs, restyled_by)
    return _MergedView(
        names=names,
        sets=sets,
        own_svg=own_svg,
        overrides=overrides,
        host_conflicts=conflicts,
        names_shape_errors=shape_errors,
        unregistered_svg_keys=unregistered,
        svg_shape_errors=svg_errors,
        set_shape_errors=set_errors,
        override_shape_errors=override_errors,
    )


def _view_or_build() -> _MergedView:
    global _view, _built_once
    if _view is None:
        _view = _build()
        _built_once = True
    return _view


def clear_cache() -> None:
    """Drop the merged view so the next read sees the current settings."""
    global _view
    _view = None


def register_names(app_label: str, names: dict[str, dict[str, str]]) -> None:
    """Register icon names for a reusable app, from its `AppConfig.ready()`.

    `names` maps each new name to `{set name: glyph}`. Either every name is registered
    or, on a conflict, none is. Registering the same names again is accepted, because
    the autoreloader can import a module twice.
    """
    global _view
    new = {
        name: dict(glyphs)
        for name, glyphs in names.items()
        if _app_log.get(name) != (app_label, glyphs)
    }
    if not new:
        return
    if _built_once and not _isolated:
        raise ImproperlyConfigured(
            f"register_names({app_label!r}, ...) ran after the icon registry was built. "
            "Call it from AppConfig.ready()."
        )
    for name in new:
        if name in SEMANTIC_ICON_NAMES:
            owner = "a built-in name"
        elif name in _app_log:
            owner = f"app {_app_log[name][0]!r}"
        else:
            continue
        raise ImproperlyConfigured(
            f"{name!r} is already {owner}; {app_label!r} cannot register it. "
            f"Prefix your names with the app label, e.g. '{app_label}_{name}'."
        )
    _app_log.update({name: (app_label, glyphs) for name, glyphs in new.items()})
    _view = None


@contextmanager
def isolated_registrations(
    registrations: dict[str, dict[str, dict[str, str]]] | None = None,
) -> Iterator[None]:
    """Swap the app registrations for `registrations` (keyed by app label) inside the block.

    Registrations made inside the block are allowed after the registry is built, and the
    earlier registrations come back on exit.
    """
    global _view, _isolated
    saved = dict(_app_log)
    was_isolated = _isolated
    _app_log.clear()
    for app_label, app_names in (registrations or {}).items():
        _app_log.update(
            {name: (app_label, dict(glyphs)) for name, glyphs in app_names.items()}
        )
    _isolated = True
    _view = None
    try:
        yield
    finally:
        _app_log.clear()
        _app_log.update(saved)
        _isolated = was_isolated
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


def own_svg_values() -> dict[str, str | Path]:
    """SEMANTIC_ICONS_SVG entries for registered names, as the host wrote them."""
    return dict(_view_or_build().own_svg)


def unregistered_svg_keys() -> list[str]:
    """SEMANTIC_ICONS_SVG keys that are not registered icon names."""
    return list(_view_or_build().unregistered_svg_keys)


def svg_shape_errors() -> list[str]:
    """What is malformed in SEMANTIC_ICONS_SVG, found while building the registry."""
    return list(_view_or_build().svg_shape_errors)


def set_shape_errors() -> list[str]:
    """What is malformed in SEMANTIC_ICONS_SETS, found while building the registry.

    A message for one entry starts with `SEMANTIC_ICONS_SETS[`; any other message is
    about the setting as a whole.
    """
    return list(_view_or_build().set_shape_errors)


def overrides() -> dict[str, str]:
    """The well-formed SEMANTIC_ICONS_OVERRIDES entries."""
    return dict(_view_or_build().overrides)


def override_shape_errors() -> list[str]:
    """What is malformed in SEMANTIC_ICONS_OVERRIDES, found while building the registry."""
    return list(_view_or_build().override_shape_errors)


def glyph_for(name: str, set_name: str) -> str | None:
    """The glyph `name` has in `set_name` before overrides, or None when it has none."""
    view = _view_or_build()
    entry = view.names.get(name)
    if entry is None or set_name not in view.sets:
        return None
    return _mapped_glyph(view, entry, set_name)


def _mapped_glyph(view: _MergedView, entry: NameEntry, set_name: str) -> str | None:
    return entry.glyphs.get(set_name) or view.sets[set_name].mapping.get(entry.name)


def missing_variant_forms(
    set_name: str, glyph: str, icons: Collection[str]
) -> list[tuple[str, str]]:
    """Each (variant, suffixed glyph) of `glyph` that `icons` lacks in `set_name`.

    A partial variant is left out: the set draws the outline glyph for it.
    """
    set_config = _view_or_build().sets[set_name]
    return [
        (variant, glyph + suffix)
        for variant, suffix in set_config.variants.items()
        if suffix is not None
        and variant not in set_config.partial_variants
        and glyph + suffix not in icons
    ]


def suggest(word: str, candidates: Iterable[str]) -> list[str]:
    """Up to three of `candidates` that are close to `word`, best match first."""
    return difflib.get_close_matches(word, list(candidates), n=3)


def resolve(name: str, set_name: str) -> Resolution:
    """What to draw for `name` in `set_name`: the host's own SVG, the active set's override, else the glyph."""
    from freedom_ls.icons.backend import UnknownIconError

    view = _view_or_build()
    entry = view.names.get(name)
    if entry is None:
        raise UnknownIconError.for_name(name, set_name, view.names)
    if name in view.own_svg:
        return OwnSvg(svg.load_own_svg(view.own_svg[name]))
    # Overrides name glyphs in the active set, so they apply to that set alone.
    if set_name == config.SEMANTIC_ICONS_SET and name in view.overrides:
        return Glyph(set_name, view.overrides[name])
    glyph = _mapped_glyph(view, entry, set_name)
    if glyph is None:
        raise KeyError(f"{name!r} ({entry.source}) has nothing to draw in {set_name!r}")
    return Glyph(set_name, glyph)

"""Django system checks for the icons app.

Check IDs follow Django's convention: ``app_label.severity + number``.
E = Error, W = Warning. Checks run automatically on runserver, migrate,
test, and ``manage.py check``.

E001 — Unknown icon set name: not shipped and not a SEMANTIC_ICONS_SETS key.
E002 — The active set's icons.json is missing: for a custom set, its data file; otherwise from the configured
       SEMANTIC_ICONS_ICONIFY_DIR when it is usable, otherwise from the bundled data.
E003 — Mapping value (base icon name) not found in Iconify JSON.
E004 — Variant-suffixed icon name not found in Iconify JSON, unless the set draws that
       variant for only some glyphs.
E005 — Override key is not a valid semantic icon name.
E006 — Override icon name, or one of its variant-suffixed forms, not found in Iconify JSON.
E007 — Mapping keys don't match SEMANTIC_ICON_NAMES.
E008 — SEMANTIC_ICONS_ICONIFY_DIR is not an absolute path to an existing directory.
E009 — A host or app name entry names an icon set that does not exist.
E010 — A host or app name has no glyph in the active set, no override and no own SVG.
E011 — A SEMANTIC_ICONS_SVG value is empty or names no file that can be found.
E012 — A SEMANTIC_ICONS_SVG file cannot be parsed or fails sanitising; the message gives
       the first reason.
E013 — A SEMANTIC_ICONS_SVG key is not a registered icon name.
E014 — A SEMANTIC_ICONS_NAMES key is already a built-in or app-registered name.
E015 — A SEMANTIC_ICONS_SETS entry is malformed: a bad or shipped name, no data or
       mapping, a data file that is missing (inactive sets only; E002 reports the
       active one) or is not Iconify JSON, no root width and height, or an icon the
       renderer cannot draw.
E016 — A custom set misses built-in names that have no own SVG.
E017 — SEMANTIC_ICONS_NAMES is not a dict of name -> {set: glyph},
       SEMANTIC_ICONS_SVG is not a dict of name -> file path,
       SEMANTIC_ICONS_SETS is not a dict of set name -> definition, or
       SEMANTIC_ICONS_OVERRIDES is not a dict of name -> glyph name.
W001 — Warn if commonly used variants (outline, solid) are unsupported.
W002 — FREEDOM_LS_ICON_SET is still set; use SEMANTIC_ICONS_SET.
W003 — FREEDOM_LS_ICON_OVERRIDES is still set; use SEMANTIC_ICONS_OVERRIDES.
W004 — FREEDOM_LS_ICON_BACKEND is still set; use SEMANTIC_ICONS_BACKEND.
"""

import json
from collections.abc import Iterable
from pathlib import Path

from django.core.checks import CheckMessage, Error, Warning, register

from freedom_ls.icons import registry
from freedom_ls.icons.app_settings import project_value
from freedom_ls.icons.config import DEPRECATED_SETTINGS, config
from freedom_ls.icons.loader import (
    BUNDLED_DATA_DIR,
    PACKAGE_MAP,
    HostFileError,
    find_host_file,
    load_iconify_data,
    set_file,
    usable_iconify_dir,
)
from freedom_ls.icons.mappings import ICON_SETS
from freedom_ls.icons.semantic_names import SEMANTIC_ICON_NAMES
from freedom_ls.icons.svg import OwnSvgError, load_own_svg


def _name_hint(name: str) -> str:
    matches = registry.suggest(name, registry.registered_names())
    return f"Did you mean: {', '.join(matches)}?" if matches else ""


def _glyph_suggestions(glyph: str, icons: Iterable[str]) -> str:
    matches = registry.suggest(glyph, icons)
    return f" Did you mean: {', '.join(matches)}?" if matches else ""


def _glyph_hint(glyph: str, icons: Iterable[str]) -> str | None:
    return _glyph_suggestions(glyph, icons).strip() or None


def _unknown_set_names() -> dict[str, list[str]]:
    """Host and app names mapped to the set names they give that do not exist."""
    sets = registry.icon_sets()
    return {
        name: bad
        for name, entry in registry.entries().items()
        if entry.source != "builtin"
        and (bad := [set_name for set_name in entry.glyphs if set_name not in sets])
    }


def _is_custom_set_key(set_name: str) -> bool:
    value = config.SEMANTIC_ICONS_SETS
    return isinstance(value, dict) and set_name in value


def _custom_set_file_errors(set_name: str, data: str | Path) -> list[CheckMessage]:
    """E002 for a custom set whose Iconify file the host's path does not reach."""
    try:
        find_host_file(data)
    except HostFileError as error:
        return [
            Error(
                f"Iconify JSON file not found for icon set {set_name!r}: {error}.",
                hint=(
                    "Give an absolute path to an existing file, or a path the "
                    "staticfiles finders can find."
                ),
                id="icons.E002",
            )
        ]
    return []


@register()
def check_iconify_dir(**kwargs: object) -> list[CheckMessage]:
    """E008: the configured directory is not an absolute path to an existing directory.

    Checked here rather than at render time: rendering falls back to bundled data, and
    `manage.py check --deploy` is where a deploy finds the mistake.
    """
    value = config.SEMANTIC_ICONS_ICONIFY_DIR
    if value is None or usable_iconify_dir() is not None:
        return []
    return [
        Error(
            f"SEMANTIC_ICONS_ICONIFY_DIR is {str(value)!r}, which is not an absolute "
            "path to an existing directory.",
            hint=(
                "Fix the path, or remove SEMANTIC_ICONS_ICONIFY_DIR to use the "
                "bundled icon data."
            ),
            id="icons.E008",
        )
    ]


@register()
def check_iconify_json_exists(**kwargs: object) -> list[CheckMessage]:
    """E001/E002: Check that the icon set is known and its JSON file exists."""
    icon_set_name: str = config.SEMANTIC_ICONS_SET
    custom = registry.icon_sets().get(icon_set_name)
    if custom is not None and custom.data is not None:
        return _custom_set_file_errors(icon_set_name, custom.data)
    pkg = PACKAGE_MAP.get(icon_set_name)
    if pkg is None:
        if _is_custom_set_key(icon_set_name):
            return []  # E015 reports the malformed definition
        return [
            Error(
                f"Unknown icon set: {icon_set_name!r}",
                hint=f"Available sets: {sorted(registry.icon_sets())}",
                id="icons.E001",
            )
        ]

    if config.SEMANTIC_ICONS_ICONIFY_DIR is None:
        json_path = set_file(BUNDLED_DATA_DIR, icon_set_name)
    else:
        directory = usable_iconify_dir()
        if directory is None:
            return []  # E008 reports the directory
        json_path = set_file(directory, icon_set_name)

    if json_path.exists():
        return []
    return [
        Error(
            f"Iconify JSON file not found for icon set {icon_set_name!r}: {json_path}",
            hint=(
                "Set SEMANTIC_ICONS_ICONIFY_DIR to a directory laid out like "
                f"node_modules/@iconify-json, holding {pkg}/icons.json."
            ),
            id="icons.E002",
        )
    ]


def _icons_of(data: object) -> dict[str, object] | None:
    """The `icons` object of loaded Iconify data, or None when the file is malformed."""
    icons = data.get("icons", {}) if isinstance(data, dict) else None
    return icons if isinstance(icons, dict) else None


def _custom_set_names() -> list[str]:
    return [
        set_name
        for set_name, set_config in registry.icon_sets().items()
        if set_config.data is not None
    ]


def _glyph_errors(icon_set_name: str) -> list[CheckMessage]:
    """E003/E004 for every mapped glyph of one set, skipping names with an own SVG."""
    try:
        data = load_iconify_data(icon_set_name)
    except (ValueError, OSError):
        return []  # E002 or E015 will catch this
    icons = _icons_of(data)
    if icons is None:
        return []  # E015 reports the file
    errors: list[CheckMessage] = []
    set_config = registry.icon_sets()[icon_set_name]
    own_svg = registry.own_svg_values()
    for semantic_name in registry.registered_names():
        if semantic_name in own_svg:
            continue  # drawn from the host's file, never from a glyph
        icon_name = registry.glyph_for(semantic_name, icon_set_name)
        if icon_name is None:
            continue  # E010 and E016 report a name with no glyph
        if icon_name not in icons:
            errors.append(
                Error(
                    f"Mapping {semantic_name!r} -> {icon_name!r} not found in "
                    f"{icon_set_name!r} Iconify JSON",
                    hint=_glyph_hint(icon_name, icons),
                    id="icons.E003",
                )
            )
            continue
        for variant_name, suffix in set_config.variants.items():
            if (
                suffix is not None
                and variant_name not in set_config.partial_variants
                and icon_name + suffix not in icons
            ):
                errors.append(
                    Error(
                        f"Variant {variant_name!r} of {semantic_name!r} -> "
                        f"{icon_name + suffix!r} not found in {icon_set_name!r} "
                        "Iconify JSON",
                        id="icons.E004",
                    )
                )
    return errors


@register()
def check_mapping_values_exist(**kwargs: object) -> list[CheckMessage]:
    """E003/E004: every mapped glyph and variant-suffixed name exists, in the active and every custom set."""
    active: str = config.SEMANTIC_ICONS_SET
    if active not in registry.icon_sets():
        return []  # E001 will catch this
    to_check = [active, *(name for name in _custom_set_names() if name != active)]
    return [error for set_name in to_check for error in _glyph_errors(set_name)]


@register()
def check_overrides_exist(**kwargs: object) -> list[CheckMessage]:
    """E005/E006/E017: the overrides setting is well formed and its glyphs exist in the active set."""
    errors: list[CheckMessage] = [
        Error(
            message,
            hint='Use the shape {"home": "house"}.',
            id="icons.E017",
        )
        for message in registry.override_shape_errors()
    ]
    overrides = registry.overrides()
    if not overrides:
        return errors

    icon_set_name: str = config.SEMANTIC_ICONS_SET
    try:
        data = load_iconify_data(icon_set_name)
    except (ValueError, OSError):
        return errors

    icons = _icons_of(data)
    if icons is None:
        return errors  # E015 reports the file
    set_config = registry.icon_sets()[icon_set_name]
    for semantic_name, icon_name in overrides.items():
        if not registry.is_registered(semantic_name):
            errors.append(
                Error(
                    f"Override key {semantic_name!r} is not a registered icon name",
                    hint=_name_hint(semantic_name),
                    id="icons.E005",
                )
            )
        if icon_name not in icons:
            errors.append(
                Error(
                    f"Override {semantic_name!r} -> {icon_name!r} not found in "
                    f"{icon_set_name!r} Iconify JSON",
                    hint=(
                        "Pick a glyph in the active set's bundled data, or point "
                        "SEMANTIC_ICONS_ICONIFY_DIR at full data that has it."
                        + _glyph_suggestions(icon_name, icons)
                    ),
                    id="icons.E006",
                )
            )
            continue
        for variant_name, suffix in set_config.variants.items():
            if (
                suffix is not None
                and variant_name not in set_config.partial_variants
                and icon_name + suffix not in icons
            ):
                errors.append(
                    Error(
                        f"Variant {variant_name!r} of override {semantic_name!r} -> "
                        f"{icon_name + suffix!r} not found in {icon_set_name!r} "
                        "Iconify JSON",
                        id="icons.E006",
                    )
                )
    return errors


@register()
def check_host_name_sets(**kwargs: object) -> list[CheckMessage]:
    """E009: a host or app name entry names an icon set that does not exist."""
    sets = registry.icon_sets()
    entries = registry.entries()
    found: list[CheckMessage] = []
    for name, bad_sets in _unknown_set_names().items():
        where = (
            f"SEMANTIC_ICONS_NAMES[{name!r}]"
            if entries[name].source == "host"
            else f"Icon name {name!r} ({entries[name].source})"
        )
        for set_name in bad_sets:
            matches = registry.suggest(set_name, sets)
            found.append(
                Error(
                    f"{where} names unknown icon set {set_name!r}.",
                    hint=(
                        f"Available sets: {sorted(sets)}."
                        + (f" Did you mean: {', '.join(matches)}?" if matches else "")
                    ),
                    id="icons.E009",
                )
            )
    return found


@register()
def check_names_have_glyphs(**kwargs: object) -> list[CheckMessage]:
    """E010: a host or app name has no glyph in the active set and no override.

    Built-in names are left out: E007 covers them for a shipped set and E016 for a custom set.
    """
    icon_set_name: str = config.SEMANTIC_ICONS_SET
    if icon_set_name not in registry.icon_sets():
        return []  # E001 reports it
    overrides = registry.overrides()
    reported_by_e009 = _unknown_set_names()
    own_svg = registry.own_svg_values()
    entries = registry.entries()
    found: list[CheckMessage] = []
    for name, entry in entries.items():
        if (
            entry.source == "builtin"
            or registry.glyph_for(name, icon_set_name) is not None
            or name in overrides
            or name in own_svg
            or name in reported_by_e009
        ):
            continue
        found.append(
            Error(
                f"Icon name {name!r} ({entry.source}) has no glyph in the active "
                f"icon set {icon_set_name!r}.",
                hint=(
                    f"Add a {icon_set_name!r} glyph to its "
                    + (
                        "SEMANTIC_ICONS_NAMES entry"
                        if entry.source == "host"
                        else f"register_names() entry in {entry.source.removeprefix('app:')!r}"
                    )
                    + f", or add {name!r} to SEMANTIC_ICONS_OVERRIDES or SEMANTIC_ICONS_SVG."
                ),
                id="icons.E010",
            )
        )
    return found


@register()
def check_host_name_conflicts(**kwargs: object) -> list[CheckMessage]:
    """E014: a SEMANTIC_ICONS_NAMES key is already registered by another owner."""
    return [
        Error(
            f"SEMANTIC_ICONS_NAMES key {name!r} is already a registered icon name "
            f"({registry.entries()[name].source}), so the entry is ignored.",
            hint=(
                "Restyle an existing name with SEMANTIC_ICONS_OVERRIDES (another glyph "
                "in the active set) or SEMANTIC_ICONS_SVG (your own SVG), or choose a "
                "different name."
            ),
            id="icons.E014",
        )
        for name in registry.host_name_conflicts()
    ]


@register()
def check_names_shape(**kwargs: object) -> list[CheckMessage]:
    """E017: SEMANTIC_ICONS_NAMES is not a dict of name -> {set: glyph}."""
    return [
        Error(
            message,
            hint='Use the shape {"my_name": {"heroicons": "trophy"}}.',
            id="icons.E017",
        )
        for message in registry.names_shape_errors()
    ]


@register()
def check_sets_shape(**kwargs: object) -> list[CheckMessage]:
    """E017: SEMANTIC_ICONS_SETS is not a dict of set name -> definition."""
    return [
        Error(
            message,
            hint='Use the shape {"acme": {"data": "acme/icons.json", "mapping": {...}}}.',
            id="icons.E017",
        )
        for message in registry.set_shape_errors()
        if not message.startswith("SEMANTIC_ICONS_SETS[")
    ]


def _positive_int_problem(node: dict[str, object], where: str) -> str | None:
    for key in ("width", "height"):
        if key not in node:
            continue
        value = node[key]
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            return f"{where} has {key} {value!r}, which is not a positive integer"
    return None


def _offset_problem(node: dict[str, object], where: str) -> str | None:
    for key in ("left", "top"):
        value = node.get(key, 0)
        if isinstance(value, bool) or not isinstance(value, int):
            return f"{where} has {key} {value!r}, which is not an integer"
    return None


def _iconify_problem(data: object) -> str | None:
    """The first reason `data` is not Iconify JSON this app can draw, or None."""
    if not isinstance(data, dict):
        return "the JSON is not an object"
    if not isinstance(data.get("prefix"), str):
        return "the JSON has no string 'prefix'"
    icons = data.get("icons")
    if not isinstance(icons, dict):
        return "the JSON has no 'icons' object"
    if problem := _positive_int_problem(data, "the file"):
        return problem
    if problem := _offset_problem(data, "the file"):
        return problem
    for glyph, entry in icons.items():
        where = f"icon {glyph!r}"
        if not isinstance(entry, dict) or not isinstance(entry.get("body"), str):
            return f"{where} has no string 'body'"
        if problem := _positive_int_problem(entry, where):
            return problem
        if problem := _offset_problem(entry, where):
            return problem
        for transform in ("rotate", "hFlip", "vFlip"):
            if transform in entry:
                return (
                    f"{where} uses {transform!r}, which is not supported; "
                    "bake the transform into the icon body"
                )
    for key in ("width", "height"):
        if key not in data:
            return f"the file has no root {key!r}"
    return None


def _custom_set_file_problem(set_name: str, data: str | Path) -> str | None:
    try:
        path = find_host_file(data)
    except HostFileError as error:
        if set_name == config.SEMANTIC_ICONS_SET:
            return None  # E002 reports the active set's file
        return f"data file not found: {error}"
    try:
        parsed = json.loads(path.read_text())
    except (OSError, UnicodeDecodeError) as error:
        return f"data file {str(path)!r} cannot be read: {error}"
    except json.JSONDecodeError as error:
        return f"data file {str(path)!r} is not valid JSON: {error}"
    return _iconify_problem(parsed)


@register()
def check_custom_sets(**kwargs: object) -> list[CheckMessage]:
    """E015: a SEMANTIC_ICONS_SETS entry is malformed or its data file is not usable Iconify JSON."""
    found: list[CheckMessage] = [
        Error(
            message,
            hint=(
                "Use a lowercase name that is not a shipped set, and a dict with "
                "'data' (an Iconify JSON file) and 'mapping' (icon name -> glyph name)."
            ),
            id="icons.E015",
        )
        for message in registry.set_shape_errors()
        if message.startswith("SEMANTIC_ICONS_SETS[")
    ]
    for set_name, set_config in registry.icon_sets().items():
        data = set_config.data
        if data is None:
            continue
        problem = _custom_set_file_problem(set_name, data)
        if problem is not None:
            found.append(
                Error(
                    f"SEMANTIC_ICONS_SETS[{set_name!r}]: {problem}.",
                    hint=(
                        "Point 'data' at an Iconify JSON file with a string 'prefix', "
                        "a root 'width' and 'height' and an 'icons' object. Each icon "
                        "needs a string 'body' and "
                        "no rotate, hFlip or vFlip; any width or height must be a "
                        "positive integer, and any left or top an integer."
                    ),
                    id="icons.E015",
                )
            )
    return found


MISSING_NAMES_SHOWN = 5


@register()
def check_set_coverage(**kwargs: object) -> list[CheckMessage]:
    """E016: a custom set misses built-in names that have no own SVG.

    A custom set can be made active at any time, so every set, active or not, must already
    hold a glyph for each built-in name. An override covers a built-in name only for the
    active set, because overrides apply to the active set alone. Host-added and
    app-registered names are not checked here: they matter only once their set is active,
    and E010 reports them then, so reporting them here would repeat E010.
    """
    own_svg = registry.own_svg_values()
    overrides = registry.overrides()
    active_set: str = config.SEMANTIC_ICONS_SET
    builtin_names = [
        name for name, entry in registry.entries().items() if entry.source == "builtin"
    ]
    found: list[CheckMessage] = []
    for set_name in _custom_set_names():
        is_active = set_name == active_set
        missing = [
            name
            for name in builtin_names
            if name not in own_svg
            and not (is_active and name in overrides)
            and registry.glyph_for(name, set_name) is None
        ]
        if not missing:
            continue
        shown = ", ".join(repr(name) for name in missing[:MISSING_NAMES_SHOWN])
        found.append(
            Error(
                f"Custom icon set {set_name!r} has no glyph for {len(missing)} "
                f"built-in icon names, starting with: {shown}.",
                hint=(
                    f"Add them to the 'mapping' of SEMANTIC_ICONS_SETS[{set_name!r}], "
                    "or give each an own SVG in SEMANTIC_ICONS_SVG."
                ),
                id="icons.E016",
            )
        )
    return found


@register()
def check_own_svgs(**kwargs: object) -> list[CheckMessage]:
    """E011/E012/E013/E017: every SEMANTIC_ICONS_SVG entry names a registered icon and a safe file."""
    found: list[CheckMessage] = []
    for message in registry.svg_shape_errors():
        found.append(
            Error(
                message,
                hint='Use the shape {"home": "acme/icons/home.svg"}.',
                id="icons.E017",
            )
        )
    for name in registry.unregistered_svg_keys():
        found.append(
            Error(
                f"SEMANTIC_ICONS_SVG key {name!r} is not a registered icon name, so "
                "the entry is ignored.",
                hint=(
                    _name_hint(name)
                    or "Register the name with SEMANTIC_ICONS_NAMES first."
                ),
                id="icons.E013",
            )
        )
    for name, value in registry.own_svg_values().items():
        try:
            find_host_file(value)
        except HostFileError as error:
            found.append(
                Error(
                    f"SEMANTIC_ICONS_SVG[{name!r}]: {error}.",
                    hint=(
                        "Give an absolute path to an existing file, or a path the "
                        "staticfiles finders can find, such as 'acme/icons/home.svg'."
                    ),
                    id="icons.E011",
                )
            )
            continue
        try:
            load_own_svg(value)
        except OwnSvgError as error:
            found.append(
                Error(
                    f"SEMANTIC_ICONS_SVG[{name!r}]: {error}.",
                    hint=(
                        "Use a plain SVG drawing: paths and basic shapes, with no "
                        "scripts, event handlers or references outside the file."
                    ),
                    id="icons.E012",
                )
            )
    return found


@register()
def check_mapping_keys(**kwargs: object) -> list[CheckMessage]:
    """E007: Check that every icon set mapping covers exactly SEMANTIC_ICON_NAMES."""
    errors: list[CheckMessage] = []
    for set_name, set_config in ICON_SETS.items():
        mapping_keys = set(set_config.mapping.keys())
        if mapping_keys != SEMANTIC_ICON_NAMES:
            missing = SEMANTIC_ICON_NAMES - mapping_keys
            extra = mapping_keys - SEMANTIC_ICON_NAMES
            errors.append(
                Error(
                    f"Icon set {set_name!r} mapping keys mismatch: "
                    f"missing={missing}, extra={extra}",
                    id="icons.E007",
                )
            )
    return errors


@register()
def check_variant_support(**kwargs: object) -> list[CheckMessage]:
    """W001: Warn if commonly used variants are not supported by the active icon set."""
    warnings: list[CheckMessage] = []
    icon_set_name: str = config.SEMANTIC_ICONS_SET
    set_config = registry.icon_sets().get(icon_set_name)
    if set_config is None:
        return warnings
    common_variants = {"outline", "solid"}
    for variant in common_variants:
        if variant not in set_config.variants:
            warnings.append(
                Warning(
                    f"Variant {variant!r} is not supported by icon set {icon_set_name!r}",
                    hint=f"Available variants: {sorted(set_config.variants)}",
                    id="icons.W001",
                )
            )
    return warnings


# One id per old name, so a host can silence each one separately.
DEPRECATION_CHECK_IDS: dict[str, str] = {
    "FREEDOM_LS_ICON_SET": "icons.W002",
    "FREEDOM_LS_ICON_OVERRIDES": "icons.W003",
    "FREEDOM_LS_ICON_BACKEND": "icons.W004",
}


@register()
def check_deprecated_settings(**kwargs: object) -> list[CheckMessage]:
    """W002-W004: an old setting name is still set."""
    found: list[CheckMessage] = []
    for new_name, old_name in DEPRECATED_SETTINGS.items():
        if project_value(old_name) is None:
            continue
        check_id = DEPRECATION_CHECK_IDS[old_name]
        message = f"{old_name} is deprecated; use {new_name}."
        if project_value(new_name) is not None:
            message += f" {old_name} is ignored because {new_name} is set."
        found.append(
            Warning(
                message,
                hint=(
                    f"Rename the setting: {new_name} = <your value>. {old_name} is "
                    f"removed in the next tag. To silence this warning, add "
                    f"'{check_id}' to SILENCED_SYSTEM_CHECKS."
                ),
                id=check_id,
            )
        )
    return found

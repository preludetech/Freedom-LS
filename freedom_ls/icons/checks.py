"""Django system checks for the icons app.

Check IDs follow Django's convention: ``app_label.severity + number``.
E = Error, W = Warning. Checks run automatically on runserver, migrate,
test, and ``manage.py check``.

E001 — Unknown icon set name: not shipped and not a SEMANTIC_ICONS_SETS key.
E002 — The active set's icons.json is missing: for a custom set, its data file; otherwise from the configured
       SEMANTIC_ICONS_ICONIFY_DIR when it is usable, otherwise from the bundled data.
E003 — Mapping value (base icon name) not found in Iconify JSON.
E004 — Variant-suffixed icon name not found in Iconify JSON.
E005 — Override key is not a valid semantic icon name.
E006 — Override icon name not found in Iconify JSON.
E007 — Mapping keys don't match SEMANTIC_ICON_NAMES.
E008 — SEMANTIC_ICONS_ICONIFY_DIR is not an absolute path to an existing directory.
E009 — A host or app name entry names an icon set that does not exist.
E010 — A registered name has no glyph in the active set and no override.
E011 — A SEMANTIC_ICONS_SVG value is empty or names a file that cannot be found.
E012 — A SEMANTIC_ICONS_SVG file cannot be parsed or fails sanitising; the message gives
       the first reason.
E013 — A SEMANTIC_ICONS_SVG key is not a registered icon name.
E014 — A SEMANTIC_ICONS_NAMES key is already a built-in or app-registered name.
E017 — SEMANTIC_ICONS_NAMES is not a dict of name -> {set: glyph}, or
       SEMANTIC_ICONS_SVG is not a dict of name -> file path.
W001 — Warn if commonly used variants (outline, solid) are unsupported.
W002 — FREEDOM_LS_ICON_SET is still set; use SEMANTIC_ICONS_SET.
W003 — FREEDOM_LS_ICON_OVERRIDES is still set; use SEMANTIC_ICONS_OVERRIDES.
W004 — FREEDOM_LS_ICON_BACKEND is still set; use SEMANTIC_ICONS_BACKEND.
"""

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


@register()
def check_mapping_values_exist(**kwargs: object) -> list[CheckMessage]:
    """E003/E004: Check that every mapping value and variant-suffixed name exists."""
    errors: list[CheckMessage] = []
    icon_set_name: str = config.SEMANTIC_ICONS_SET
    if icon_set_name not in registry.icon_sets():
        return errors  # E001 will catch this

    try:
        from freedom_ls.icons.loader import load_iconify_data

        data = load_iconify_data(icon_set_name)
    except (ValueError, FileNotFoundError):
        return errors  # E002 will catch this

    icons = data.get("icons", {})
    set_config = registry.icon_sets()[icon_set_name]
    own_svg = registry.own_svg_values()
    for semantic_name in registry.registered_names():
        if semantic_name in own_svg:
            continue  # drawn from the host's file, never from a glyph
        icon_name = registry.glyph_for(semantic_name, icon_set_name)
        if icon_name is None:
            continue  # E010 reports a name with no glyph
        if icon_name not in icons:
            errors.append(
                Error(
                    f"Mapping {semantic_name!r} -> {icon_name!r} not found in "
                    f"{icon_set_name!r} Iconify JSON",
                    hint=_glyph_hint(icon_name, icons),
                    id="icons.E003",
                )
            )
        else:
            for variant_name, suffix in set_config.variants.items():
                if suffix is not None:
                    lookup = icon_name + suffix
                    if lookup not in icons:
                        errors.append(
                            Error(
                                f"Variant {variant_name!r} of {semantic_name!r} -> "
                                f"{lookup!r} not found in {icon_set_name!r} Iconify JSON",
                                id="icons.E004",
                            )
                        )
    return errors


@register()
def check_overrides_exist(**kwargs: object) -> list[CheckMessage]:
    """E005/E006: Check that override icon names exist in the Iconify JSON data."""
    errors: list[CheckMessage] = []
    overrides: dict[str, str] = config.SEMANTIC_ICONS_OVERRIDES
    if not overrides:
        return errors

    icon_set_name: str = config.SEMANTIC_ICONS_SET
    try:
        from freedom_ls.icons.loader import load_iconify_data

        data = load_iconify_data(icon_set_name)
    except (ValueError, FileNotFoundError):
        return errors

    icons = data.get("icons", {})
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
    """E010: a registered name has no glyph in the active set and no override."""
    icon_set_name: str = config.SEMANTIC_ICONS_SET
    if icon_set_name not in registry.icon_sets():
        return []  # E001 reports it
    overrides: dict[str, str] = config.SEMANTIC_ICONS_OVERRIDES or {}
    reported_by_e009 = _unknown_set_names()
    own_svg = registry.own_svg_values()
    entries = registry.entries()
    found: list[CheckMessage] = []
    for name, entry in entries.items():
        if (
            registry.glyph_for(name, icon_set_name) is not None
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
                        else f"register_names() entry in {entry.source[4:]!r}"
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
    if icon_set_name not in ICON_SETS:
        return warnings

    set_config = ICON_SETS[icon_set_name]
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

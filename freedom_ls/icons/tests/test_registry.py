"""Tests for the icon name registry."""

from __future__ import annotations

from pathlib import Path

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.core.exceptions import ImproperlyConfigured

from freedom_ls.icons import registry
from freedom_ls.icons.backend import UnknownIconError
from freedom_ls.icons.mappings import ICON_SETS


def test_builtin_resolves_to_its_set_glyph() -> None:
    assert registry.resolve("home", "heroicons") == registry.Glyph(
        "heroicons", ICON_SETS["heroicons"].mapping["home"]
    )


def test_host_name_resolves_to_its_glyph(settings: SettingsWrapper) -> None:
    settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}

    assert registry.resolve("acme_badge", "heroicons") == registry.Glyph(
        "heroicons", "trophy"
    )


def test_override_beats_builtin_glyph(settings: SettingsWrapper) -> None:
    settings.SEMANTIC_ICONS_OVERRIDES = {"home": "star"}

    assert registry.resolve("home", "heroicons") == registry.Glyph("heroicons", "star")


def test_override_beats_host_glyph(settings: SettingsWrapper) -> None:
    settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}
    settings.SEMANTIC_ICONS_OVERRIDES = {"acme_badge": "star"}

    assert registry.resolve("acme_badge", "heroicons") == registry.Glyph(
        "heroicons", "star"
    )


def test_override_does_not_apply_to_another_set(settings: SettingsWrapper) -> None:
    settings.SEMANTIC_ICONS_OVERRIDES = {"home": "star"}

    assert registry.resolve("home", "lucide") == registry.Glyph(
        "lucide", ICON_SETS["lucide"].mapping["home"]
    )


def test_name_with_no_glyph_in_set_raises_key_error(settings: SettingsWrapper) -> None:
    settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}

    with pytest.raises(KeyError) as error:
        registry.resolve("acme_badge", "lucide")

    message = str(error.value)
    assert "acme_badge" in message
    assert "host" in message
    assert "lucide" in message


def test_entries_report_source_and_restyling(settings: SettingsWrapper) -> None:
    settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}
    settings.SEMANTIC_ICONS_OVERRIDES = {"acme_badge": "star"}

    entries = registry.entries()

    assert entries["home"].source == "builtin"
    assert entries["home"].restyled_by is None
    assert entries["acme_badge"].source == "host"
    assert entries["acme_badge"].restyled_by == "SEMANTIC_ICONS_OVERRIDES"


@pytest.mark.parametrize("malformed", [["acme_badge"], {"acme_badge": "trophy"}])
def test_malformed_names_setting_leaves_builtins_only(
    settings: SettingsWrapper, malformed: object
) -> None:
    settings.SEMANTIC_ICONS_NAMES = malformed

    assert not registry.is_registered("acme_badge")
    assert registry.is_registered("home")


def test_changing_a_setting_clears_the_merged_view(settings: SettingsWrapper) -> None:
    assert not registry.is_registered("acme_badge")

    settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}

    assert registry.is_registered("acme_badge")


def test_unknown_name_raises_unknown_icon_error_with_suggestion() -> None:
    with pytest.raises(UnknownIconError) as error:
        registry.resolve("cuorse", "heroicons")

    assert isinstance(error.value, LookupError)
    message = str(error.value)
    assert "'cuorse'" in message
    assert "course" in message
    assert "SEMANTIC_ICONS_NAMES" in message
    assert "register_names()" in message


def test_unknown_name_with_no_close_match_omits_suggestions() -> None:
    with pytest.raises(UnknownIconError) as error:
        registry.resolve("zzzzzzzzzz", "heroicons")

    assert "Did you mean" not in str(error.value)


def test_suggest_returns_at_most_three_matches() -> None:
    candidates = ["course1", "course2", "course3", "course4", "course5"]

    assert len(registry.suggest("course", candidates)) == 3


def _badge_glyphs() -> dict[str, str]:
    return {"heroicons": "trophy", "lucide": "trophy"}


def test_app_registered_name_resolves_to_its_glyph() -> None:
    with registry.isolated_registrations({"acme": {"acme_badge": _badge_glyphs()}}):
        assert registry.resolve("acme_badge", "heroicons") == registry.Glyph(
            "heroicons", "trophy"
        )


def test_app_registered_name_is_listed_with_its_app_as_source() -> None:
    with registry.isolated_registrations({"acme": {"acme_badge": _badge_glyphs()}}):
        assert registry.entries()["acme_badge"].source == "app:acme"


def test_register_names_registers_a_name_for_resolution() -> None:
    registry.register_names("acme", {"acme_badge": _badge_glyphs()})

    assert registry.is_registered("acme_badge")


def test_register_names_rejects_a_built_in_name() -> None:
    with pytest.raises(ImproperlyConfigured) as error:
        registry.register_names("acme", {"home": _badge_glyphs()})

    message = str(error.value)
    assert "'home'" in message
    assert "a built-in name" in message
    assert "acme_home" in message


def test_register_names_rejects_another_apps_name() -> None:
    registry.register_names("acme", {"acme_badge": _badge_glyphs()})

    with pytest.raises(ImproperlyConfigured) as error:
        registry.register_names("other", {"acme_badge": _badge_glyphs()})

    assert "app 'acme'" in str(error.value)


def test_register_names_rejects_the_same_app_with_different_glyphs() -> None:
    registry.register_names("acme", {"acme_badge": _badge_glyphs()})

    with pytest.raises(ImproperlyConfigured):
        registry.register_names("acme", {"acme_badge": {"heroicons": "star"}})


def test_register_names_accepts_an_identical_re_registration() -> None:
    registry.register_names("acme", {"acme_badge": _badge_glyphs()})

    registry.register_names("acme", {"acme_badge": _badge_glyphs()})

    assert registry.entries()["acme_badge"].source == "app:acme"


def test_a_failed_register_names_registers_none_of_its_names() -> None:
    with pytest.raises(ImproperlyConfigured):
        registry.register_names(
            "acme", {"acme_badge": _badge_glyphs(), "home": _badge_glyphs()}
        )

    assert not registry.is_registered("acme_badge")


def test_register_names_after_the_build_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry.is_registered("home")
    monkeypatch.setattr(registry, "_isolated", False)

    with pytest.raises(ImproperlyConfigured) as error:
        registry.register_names("acme", {"acme_badge": _badge_glyphs()})

    assert "ready()" in str(error.value)


def test_app_registrations_survive_a_setting_change(
    settings: SettingsWrapper,
) -> None:
    registry.register_names("acme", {"acme_badge": _badge_glyphs()})

    settings.SEMANTIC_ICONS_NAMES = {"host_badge": {"heroicons": "trophy"}}

    assert registry.is_registered("acme_badge")
    assert registry.is_registered("host_badge")


def test_a_host_name_that_matches_an_app_name_keeps_the_app_owner(
    settings: SettingsWrapper,
) -> None:
    registry.register_names("acme", {"acme_badge": _badge_glyphs()})

    settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "star"}}

    assert registry.entries()["acme_badge"].source == "app:acme"
    assert registry.host_name_conflicts() == ["acme_badge"]
    assert registry.resolve("acme_badge", "heroicons") == registry.Glyph(
        "heroicons", "trophy"
    )


def test_isolated_registrations_restores_the_earlier_registrations() -> None:
    registry.register_names("acme", {"acme_badge": _badge_glyphs()})

    with registry.isolated_registrations():
        assert not registry.is_registered("acme_badge")

    assert registry.is_registered("acme_badge")


def test_own_svg_beats_override_and_glyph(
    settings: SettingsWrapper, fixture_static: Path
) -> None:
    settings.SEMANTIC_ICONS_OVERRIDES = {"home": "star"}
    settings.SEMANTIC_ICONS_SVG = {"home": "icons/outline.svg"}

    resolution = registry.resolve("home", "heroicons")

    assert isinstance(resolution, registry.OwnSvg)
    assert resolution.entry["width"] == 16
    assert registry.entries()["home"].restyled_by == "SEMANTIC_ICONS_SVG"


def test_own_svg_applies_to_a_host_added_name(
    settings: SettingsWrapper, fixture_static: Path
) -> None:
    settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}
    settings.SEMANTIC_ICONS_SVG = {"acme_badge": "icons/outline.svg"}

    assert isinstance(registry.resolve("acme_badge", "heroicons"), registry.OwnSvg)


def test_an_unregistered_svg_key_is_reported_and_ignored(
    settings: SettingsWrapper,
) -> None:
    settings.SEMANTIC_ICONS_SVG = {"hom": "icons/outline.svg"}

    assert registry.unregistered_svg_keys() == ["hom"]
    assert not registry.is_registered("hom")


@pytest.mark.parametrize("value", ["not a dict", ["home"]])
def test_a_non_dict_svg_setting_leaves_the_build_working(
    settings: SettingsWrapper, value: object
) -> None:
    settings.SEMANTIC_ICONS_SVG = value

    assert registry.resolve("home", "heroicons") == registry.Glyph(
        "heroicons", ICON_SETS["heroicons"].mapping["home"]
    )
    assert len(registry.svg_shape_errors()) == 1


def test_a_malformed_svg_entry_is_reported_and_the_rest_still_apply(
    settings: SettingsWrapper, fixture_static: Path
) -> None:
    settings.SEMANTIC_ICONS_SVG = {"home": 3, "course": "icons/outline.svg"}

    assert isinstance(registry.resolve("course", "heroicons"), registry.OwnSvg)
    assert not isinstance(registry.resolve("home", "heroicons"), registry.OwnSvg)
    assert "'home'" in registry.svg_shape_errors()[0]


def test_a_well_formed_custom_set_joins_the_shipped_sets(
    settings: SettingsWrapper,
) -> None:
    settings.SEMANTIC_ICONS_SETS = {
        "acme": {
            "data": "acme.json",
            "mapping": {"home": "h"},
            "variants": {"outline": None, "solid": "-s"},
        }
    }

    acme = registry.icon_sets()["acme"]

    assert acme.mapping == {"home": "h"}
    assert acme.variants == {"outline": None, "solid": "-s"}
    assert acme.data == "acme.json"
    assert registry.resolve("home", "acme") == registry.Glyph("acme", "h")


def test_a_custom_set_without_variants_has_outline_only(
    settings: SettingsWrapper,
) -> None:
    settings.SEMANTIC_ICONS_SETS = {"acme": {"data": "a.json", "mapping": {}}}

    assert registry.icon_sets()["acme"].variants == {"outline": None}


@pytest.mark.parametrize(
    "value", ["not a dict", {"acme": {"data": "a.json"}}, {"acme": {"mapping": {}}}]
)
def test_a_malformed_custom_sets_setting_leaves_the_build_working(
    settings: SettingsWrapper, value: object
) -> None:
    settings.SEMANTIC_ICONS_SETS = value

    assert "acme" not in registry.icon_sets()
    assert registry.resolve("home", "heroicons") == registry.Glyph(
        "heroicons", ICON_SETS["heroicons"].mapping["home"]
    )

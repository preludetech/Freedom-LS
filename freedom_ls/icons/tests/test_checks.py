"""Tests for the icon system Django system checks."""

from pathlib import Path

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.core.checks import CheckMessage
from django.core.checks.registry import registry
from django.test import override_settings

from freedom_ls.icons import registry as icon_registry
from freedom_ls.icons.checks import (
    check_custom_sets,
    check_deprecated_settings,
    check_host_name_conflicts,
    check_host_name_sets,
    check_iconify_dir,
    check_iconify_json_exists,
    check_mapping_values_exist,
    check_names_have_glyphs,
    check_names_shape,
    check_overrides_exist,
    check_own_svgs,
    check_set_coverage,
    check_sets_shape,
    check_variant_support,
)
from freedom_ls.icons.config import DEPRECATED_SETTINGS

from .helpers import write_custom_set, write_icon_set, write_svg


def _ids(messages: list[CheckMessage]) -> list[str | None]:
    return [message.id for message in messages]


class TestCheckIconifyDir:
    @pytest.mark.parametrize("kind", ["relative", "missing", "file"])
    def test_an_unusable_directory_produces_e008_naming_the_value(
        self, settings: SettingsWrapper, tmp_path: Path, kind: str
    ) -> None:
        (tmp_path / "a-file").write_text("x")
        values = {
            "relative": "node_modules/@iconify-json",
            "missing": str(tmp_path / "does-not-exist"),
            "file": str(tmp_path / "a-file"),
        }
        settings.SEMANTIC_ICONS_ICONIFY_DIR = values[kind]

        errors = check_iconify_dir()

        assert _ids(errors) == ["icons.E008"]
        assert repr(values[kind]) in errors[0].msg

    def test_an_unset_directory_is_silent(self, bundled_data_only: None) -> None:
        assert check_iconify_dir() == []

    def test_a_valid_directory_is_silent(self, iconify_dir: Path) -> None:
        assert check_iconify_dir() == []


class TestCheckIconifyJsonExists:
    def test_a_custom_set_with_its_file_is_silent(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        path = write_custom_set(tmp_path / "acme.json", {"icons": {}})
        settings.SEMANTIC_ICONS_SETS = {"acme": {"data": path, "mapping": {}}}
        settings.SEMANTIC_ICONS_SET = "acme"

        assert check_iconify_json_exists() == []

    def test_a_custom_set_with_a_missing_file_produces_e002(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        missing = tmp_path / "missing.json"
        settings.SEMANTIC_ICONS_SETS = {"acme": {"data": missing, "mapping": {}}}
        settings.SEMANTIC_ICONS_SET = "acme"

        errors = check_iconify_json_exists()

        assert _ids(errors) == ["icons.E002"]
        assert str(missing) in errors[0].msg

    def test_an_active_name_that_is_a_malformed_custom_set_is_left_to_e015(
        self, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {"acme": {"data": "a.json"}}
        settings.SEMANTIC_ICONS_SET = "acme"

        assert check_iconify_json_exists() == []

    def test_valid_config_no_errors(self, bundled_data_only: None) -> None:
        errors = check_iconify_json_exists()
        assert errors == []

    @override_settings(SEMANTIC_ICONS_SET="nonexistent_set")
    def test_unknown_set_produces_e001(self) -> None:
        errors = check_iconify_json_exists()
        assert len(errors) == 1
        assert errors[0].id == "icons.E001"

    def test_a_usable_directory_without_the_active_sets_file_produces_e002(
        self, iconify_dir: Path, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_SET = "heroicons"

        errors = check_iconify_json_exists()

        assert _ids(errors) == ["icons.E002"]
        assert str(iconify_dir / "heroicons" / "icons.json") in errors[0].msg
        assert "SEMANTIC_ICONS_ICONIFY_DIR" in (errors[0].hint or "")

    def test_a_usable_directory_with_the_file_is_silent(
        self, iconify_dir: Path, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_SET = "heroicons"
        write_icon_set(iconify_dir, "heroicons", {"icons": {}})

        assert check_iconify_json_exists() == []

    def test_an_unusable_directory_gives_e008_and_no_e002(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_ICONIFY_DIR = tmp_path / "does-not-exist"

        found = check_iconify_dir() + check_iconify_json_exists()

        assert _ids(found) == ["icons.E008"]

    def test_unset_with_bundled_data_present_is_silent(
        self, bundled_data_only: None
    ) -> None:
        assert check_iconify_json_exists() == []

    def test_unset_with_bundled_data_missing_produces_e002(
        self,
        bundled_data_only: None,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr("freedom_ls.icons.checks.BUNDLED_DATA_DIR", tmp_path)

        errors = check_iconify_json_exists()

        assert _ids(errors) == ["icons.E002"]

    def test_no_e002_message_or_hint_mentions_npm_install(
        self,
        iconify_dir: Path,
        settings: SettingsWrapper,
    ) -> None:
        settings.SEMANTIC_ICONS_SET = "heroicons"

        errors = check_iconify_json_exists()

        assert "npm install" not in errors[0].msg
        assert "npm install" not in (errors[0].hint or "")


class TestCheckMappingValuesExist:
    def test_valid_config_no_errors(self, bundled_data_only: None) -> None:
        errors = check_mapping_values_exist()
        assert errors == []

    @override_settings(SEMANTIC_ICONS_SET="heroicons")
    def test_heroicons_mappings_valid(self, bundled_data_only: None) -> None:
        errors = check_mapping_values_exist()
        assert errors == []

    @override_settings(SEMANTIC_ICONS_SET="heroicons")
    def test_variant_suffixed_names_are_validated(
        self, bundled_data_only: None
    ) -> None:
        """Variant-suffixed names ("bell-solid") must resolve in the icon JSON too."""
        errors = check_mapping_values_exist()

        assert errors == []

    def test_the_tabler_set_passes_with_its_glyphs_that_have_no_filled_form(
        self, settings: SettingsWrapper, bundled_data_only: None
    ) -> None:
        settings.SEMANTIC_ICONS_SET = "tabler"

        assert check_mapping_values_exist() == []


class TestCheckOverridesExist:
    def test_no_overrides_no_errors(self) -> None:
        errors = check_overrides_exist()
        assert errors == []

    @override_settings(SEMANTIC_ICONS_OVERRIDES={"success": "star"})
    def test_valid_override_no_errors(self, bundled_data_only: None) -> None:
        errors = check_overrides_exist()
        assert errors == []

    @override_settings(SEMANTIC_ICONS_OVERRIDES={"success": "nonexistent-icon-xyz"})
    def test_bad_override_value_produces_e006(self, bundled_data_only: None) -> None:
        errors = check_overrides_exist()
        assert any(e.id == "icons.E006" for e in errors)

    @override_settings(SEMANTIC_ICONS_OVERRIDES={"success": "nonexistent-icon-xyz"})
    def test_e006_hint_names_the_iconify_dir_setting(
        self, bundled_data_only: None
    ) -> None:
        errors = check_overrides_exist()

        assert "SEMANTIC_ICONS_ICONIFY_DIR" in (errors[0].hint or "")

    def test_a_tabler_override_with_no_filled_form_is_accepted(
        self, settings: SettingsWrapper, bundled_data_only: None
    ) -> None:
        settings.SEMANTIC_ICONS_SET = "tabler"
        settings.SEMANTIC_ICONS_OVERRIDES = {"home": "arrow-left"}

        assert check_overrides_exist() == []

    @override_settings(SEMANTIC_ICONS_OVERRIDES={"not_a_semantic_name": "star"})
    def test_bad_override_key_produces_e005(self, bundled_data_only: None) -> None:
        errors = check_overrides_exist()
        assert any(e.id == "icons.E005" for e in errors)

    @pytest.mark.parametrize("value", [["home"], {"home": 3}])
    def test_a_malformed_overrides_setting_produces_e017(
        self, settings: SettingsWrapper, bundled_data_only: None, value: object
    ) -> None:
        settings.SEMANTIC_ICONS_OVERRIDES = value

        errors = check_overrides_exist()

        assert _ids(errors) == ["icons.E017"]
        assert "SEMANTIC_ICONS_OVERRIDES" in errors[0].msg


class TestHostAddedNames:
    def test_e003_catches_a_host_glyph_missing_from_the_set(
        self, settings: SettingsWrapper, bundled_data_only: None
    ) -> None:
        settings.SEMANTIC_ICONS_SET = "heroicons"
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "no-such-glyph"}}

        errors = check_mapping_values_exist()

        assert _ids(errors) == ["icons.E003"]
        assert "'acme_badge'" in errors[0].msg

    def test_e006_applies_to_an_override_of_a_host_name(
        self, settings: SettingsWrapper, bundled_data_only: None
    ) -> None:
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}
        settings.SEMANTIC_ICONS_OVERRIDES = {"acme_badge": "no-such-glyph"}

        assert _ids(check_overrides_exist()) == ["icons.E006"]

    def test_e005_accepts_a_host_name_and_rejects_an_unregistered_one(
        self, settings: SettingsWrapper, bundled_data_only: None
    ) -> None:
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}
        settings.SEMANTIC_ICONS_OVERRIDES = {"acme_badge": "star", "acme_badg": "star"}

        errors = check_overrides_exist()

        assert _ids(errors) == ["icons.E005"]
        assert "'acme_badg'" in errors[0].msg
        assert "acme_badge" in (errors[0].hint or "")

    def test_e009_names_the_setting_key_and_unknown_set(
        self, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicon": "trophy"}}

        errors = check_host_name_sets()

        assert _ids(errors) == ["icons.E009"]
        assert "'acme_badge'" in errors[0].msg
        assert "'heroicon'" in errors[0].msg
        assert "heroicons" in (errors[0].hint or "")

    def test_e010_names_the_source_of_a_name_with_no_glyph_for_the_active_set(
        self, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_SET = "heroicons"
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"lucide": "trophy"}}

        errors = check_names_have_glyphs()

        assert _ids(errors) == ["icons.E010"]
        assert "'acme_badge' (host)" in errors[0].msg

    def test_e010_is_satisfied_by_an_override_alone(
        self, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_SET = "heroicons"
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"lucide": "trophy"}}
        settings.SEMANTIC_ICONS_OVERRIDES = {"acme_badge": "trophy"}

        assert check_names_have_glyphs() == []

    def test_e010_says_nothing_for_a_name_e009_reports(
        self, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicon": "trophy"}}

        assert check_names_have_glyphs() == []

    def test_e014_names_the_key_and_points_to_overrides_and_svg(
        self, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_NAMES = {"success": {"heroicons": "trophy"}}

        errors = check_host_name_conflicts()

        assert _ids(errors) == ["icons.E014"]
        assert "'success'" in errors[0].msg
        assert "SEMANTIC_ICONS_OVERRIDES" in (errors[0].hint or "")
        assert "SEMANTIC_ICONS_SVG" in (errors[0].hint or "")

    def test_e009_reports_an_app_registered_name_with_an_unknown_set(self) -> None:
        with icon_registry.isolated_registrations(
            {"acme": {"acme_badge": {"heroicon": "trophy"}}}
        ):
            errors = check_host_name_sets()

        assert _ids(errors) == ["icons.E009"]
        assert "'acme_badge'" in errors[0].msg
        assert "'heroicon'" in errors[0].msg
        assert "app:acme" in errors[0].msg

    def test_e010_names_the_app_source_of_a_name_with_no_glyph_for_the_active_set(
        self, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_SET = "heroicons"

        with icon_registry.isolated_registrations(
            {"acme": {"acme_badge": {"lucide": "trophy"}}}
        ):
            errors = check_names_have_glyphs()

        assert _ids(errors) == ["icons.E010"]
        assert "'acme_badge' (app:acme)" in errors[0].msg

    def test_e014_names_the_app_that_owns_a_clashing_host_key(
        self, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "star"}}

        with icon_registry.isolated_registrations(
            {"acme": {"acme_badge": {"heroicons": "trophy"}}}
        ):
            errors = check_host_name_conflicts()

        assert _ids(errors) == ["icons.E014"]
        assert "(app:acme)" in errors[0].msg

    @pytest.mark.parametrize("value", [["acme_badge"], {"acme_badge": "trophy"}])
    def test_e017_reports_a_malformed_names_setting(
        self, settings: SettingsWrapper, value: object
    ) -> None:
        settings.SEMANTIC_ICONS_NAMES = value

        errors = check_names_shape()

        assert _ids(errors) == ["icons.E017"]
        assert "SEMANTIC_ICONS_NAMES" in errors[0].msg

    def test_a_well_formed_names_setting_gives_no_check_output(
        self, settings: SettingsWrapper, bundled_data_only: None
    ) -> None:
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}

        assert check_names_shape() == []
        assert check_host_name_sets() == []
        assert check_names_have_glyphs() == []
        assert check_host_name_conflicts() == []
        assert check_mapping_values_exist() == []


class TestCheckVariantSupport:
    @override_settings(SEMANTIC_ICONS_SET="heroicons")
    def test_heroicons_supports_common_variants(self) -> None:
        warnings = check_variant_support()
        assert warnings == []

    @override_settings(SEMANTIC_ICONS_SET="lucide")
    def test_lucide_warns_about_solid_variant(self) -> None:
        warnings = check_variant_support()
        assert any(w.id == "icons.W001" for w in warnings)
        assert any("solid" in w.msg for w in warnings)


DEPRECATED_NAMES = [
    ("FREEDOM_LS_ICON_SET", "SEMANTIC_ICONS_SET", "icons.W002"),
    ("FREEDOM_LS_ICON_OVERRIDES", "SEMANTIC_ICONS_OVERRIDES", "icons.W003"),
    ("FREEDOM_LS_ICON_BACKEND", "SEMANTIC_ICONS_BACKEND", "icons.W004"),
]


@pytest.mark.parametrize(("old_name", "new_name", "check_id"), DEPRECATED_NAMES)
def test_an_old_name_gives_one_warning_with_its_id(
    old_name: str, new_name: str, check_id: str
) -> None:
    with override_settings(**{new_name: None, old_name: "heroicons"}):
        found = check_deprecated_settings()

    assert [message.id for message in found] == [check_id]


@pytest.mark.parametrize(("old_name", "new_name", "check_id"), DEPRECATED_NAMES)
def test_the_warning_message_names_the_replacement(
    old_name: str, new_name: str, check_id: str
) -> None:
    with override_settings(**{new_name: None, old_name: "heroicons"}):
        found = check_deprecated_settings()

    assert found[0].msg == f"{old_name} is deprecated; use {new_name}."


@pytest.mark.parametrize(("old_name", "new_name", "check_id"), DEPRECATED_NAMES)
def test_the_message_says_the_old_name_is_ignored_when_both_are_set(
    old_name: str, new_name: str, check_id: str
) -> None:
    with override_settings(**{new_name: "heroicons", old_name: "heroicons"}):
        found = check_deprecated_settings()

    assert found[0].msg == (
        f"{old_name} is deprecated; use {new_name}. "
        f"{old_name} is ignored because {new_name} is set."
    )


@pytest.mark.parametrize(("old_name", "new_name", "check_id"), DEPRECATED_NAMES)
def test_the_hint_gives_the_rename_the_removal_and_the_id(
    old_name: str, new_name: str, check_id: str
) -> None:
    with override_settings(**{new_name: None, old_name: "heroicons"}):
        found = check_deprecated_settings()

    assert found[0].hint == (
        f"Rename the setting: {new_name} = <your value>. {old_name} is removed "
        f"in the next tag. To silence this warning, add '{check_id}' to "
        "SILENCED_SYSTEM_CHECKS."
    )


def test_default_settings_produce_no_icons_check_output(
    settings: SettingsWrapper,
) -> None:
    # Unset every icons setting, new and deprecated, so the checks see the app's declared
    # defaults whatever the host project configures.
    for new_name, old_name in DEPRECATED_SETTINGS.items():
        setattr(settings, new_name, None)
        setattr(settings, old_name, None)
    settings.SEMANTIC_ICONS_ICONIFY_DIR = None
    settings.SEMANTIC_ICONS_SVG = None
    # Only the icons app's own checks are run: Django's other checks need a database or
    # other installed apps, which a host with no database does not have.
    icons_checks = [
        check
        for check in registry.registered_checks
        if check.__module__ == "freedom_ls.icons.checks"
    ]

    found = [message for check in icons_checks for message in check(app_configs=None)]

    assert len(icons_checks) == 15
    assert found == []


class TestCheckOwnSvgs:
    def test_a_missing_file_produces_e011_naming_the_finders(
        self, settings: SettingsWrapper, fixture_static: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SVG = {"home": "icons/missing.svg"}

        errors = check_own_svgs()

        assert _ids(errors) == ["icons.E011"]
        assert "'home'" in errors[0].msg
        assert "staticfiles finders" in errors[0].msg

    def test_an_empty_value_produces_e011(self, settings: SettingsWrapper) -> None:
        settings.SEMANTIC_ICONS_SVG = {"home": ""}

        assert _ids(check_own_svgs()) == ["icons.E011"]

    def test_a_missing_absolute_file_produces_e011(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SVG = {"home": tmp_path / "missing.svg"}

        assert _ids(check_own_svgs()) == ["icons.E011"]

    def test_an_unregistered_key_produces_e013_with_a_suggestion(
        self, settings: SettingsWrapper, fixture_static: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SVG = {"hom": "icons/outline.svg"}

        errors = check_own_svgs()

        assert _ids(errors) == ["icons.E013"]
        assert "'hom'" in errors[0].msg
        assert "home" in (errors[0].hint or "")

    def test_a_non_dict_setting_produces_e017(self, settings: SettingsWrapper) -> None:
        settings.SEMANTIC_ICONS_SVG = ["home"]

        errors = check_own_svgs()

        assert _ids(errors) == ["icons.E017"]
        assert "SEMANTIC_ICONS_SVG" in errors[0].msg

    def test_an_unsafe_file_produces_e012_with_the_first_reason(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        path = write_svg(
            tmp_path / "bad.svg",
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8">'
            "<script>x</script></svg>",
        )
        settings.SEMANTIC_ICONS_SVG = {"home": path}

        errors = check_own_svgs()

        assert _ids(errors) == ["icons.E012"]
        assert "'home'" in errors[0].msg
        assert "script" in errors[0].msg

    def test_an_unparseable_file_produces_e012(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SVG = {"home": write_svg(tmp_path / "a.svg", "<svg")}

        assert _ids(check_own_svgs()) == ["icons.E012"]

    def test_a_valid_entry_produces_nothing(
        self, settings: SettingsWrapper, fixture_static: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SVG = {"home": "icons/outline.svg"}

        assert check_own_svgs() == []

    def test_e003_and_e004_skip_a_name_whose_glyph_is_missing_but_has_an_own_svg(
        self, settings: SettingsWrapper, fixture_static: Path
    ) -> None:
        settings.SEMANTIC_ICONS_OVERRIDES = {}
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "no-such-glyph"}}
        settings.SEMANTIC_ICONS_SVG = {"acme_badge": "icons/outline.svg"}

        assert check_mapping_values_exist() == []

    def test_e010_is_satisfied_by_an_own_svg_alone(
        self, settings: SettingsWrapper, fixture_static: Path
    ) -> None:
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"lucide": "trophy"}}
        assert _ids(check_names_have_glyphs()) == ["icons.E010"]
        settings.SEMANTIC_ICONS_SVG = {"acme_badge": "icons/outline.svg"}
        icon_registry.clear_cache()

        assert check_names_have_glyphs() == []

    def test_a_path_that_is_a_directory_produces_e011(
        self, settings: SettingsWrapper, fixture_static: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SVG = {"home": "icons"}

        errors = check_own_svgs()

        assert _ids(errors) == ["icons.E011"]
        assert "'icons'" in errors[0].msg

    def test_an_unreadable_file_produces_e012(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        path = write_svg(tmp_path / "a.svg", "<svg/>")
        path.chmod(0)
        settings.SEMANTIC_ICONS_SVG = {"home": path}

        errors = check_own_svgs()

        assert _ids(errors) == ["icons.E012"]
        assert "cannot be read" in errors[0].msg


def _custom_set(
    path: Path,
    icons: dict[str, object] | None = None,
    mapping: dict[str, str] | None = None,
    **extra: object,
) -> dict[str, object]:
    """A SEMANTIC_ICONS_SETS entry whose Iconify file holds `icons`."""
    write_custom_set(
        path,
        {"prefix": "acme", "width": 24, "height": 24, "icons": icons or {}, **extra},
    )
    return {"data": path, "mapping": mapping or {}}


class TestCustomSetsInMappingChecks:
    def test_e003_walks_an_inactive_custom_sets_mapping(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(
                tmp_path / "acme.json",
                {"house": {"body": "<path/>"}},
                {"home": "hose"},
            )
        }

        errors = [e for e in check_mapping_values_exist() if "'acme'" in e.msg]

        assert _ids(errors) == ["icons.E003"]
        assert "'hose'" in errors[0].msg
        assert "house" in (errors[0].hint or "")

    def test_e004_walks_a_custom_sets_variant_suffixes(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        definition = _custom_set(
            tmp_path / "acme.json",
            {"house": {"body": "<path/>"}},
            {"home": "house"},
        )
        definition["variants"] = {"outline": None, "solid": "-solid"}
        settings.SEMANTIC_ICONS_SETS = {"acme": definition}

        errors = [e for e in check_mapping_values_exist() if "'acme'" in e.msg]

        assert _ids(errors) == ["icons.E004"]
        assert "'house-solid'" in errors[0].msg

    def test_e003_skips_a_custom_set_name_with_an_own_svg(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(tmp_path / "acme.json", {}, {"home": "nothing"})
        }
        settings.SEMANTIC_ICONS_SVG = {
            "home": write_svg(
                tmp_path / "home.svg",
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><path d="M0 0"/></svg>',
            )
        }

        assert [e for e in check_mapping_values_exist() if "'acme'" in e.msg] == []

    def test_e003_covers_a_host_name_in_the_active_custom_set(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(tmp_path / "acme.json", {"star": {"body": "<path/>"}})
        }
        settings.SEMANTIC_ICONS_SET = "acme"
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"acme": "starr"}}

        errors = [e for e in check_mapping_values_exist() if "'acme_badge'" in e.msg]

        assert _ids(errors) == ["icons.E003"]

    def test_e006_checks_an_override_against_the_active_custom_set(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(tmp_path / "acme.json", {"star": {"body": "<path/>"}})
        }
        settings.SEMANTIC_ICONS_SET = "acme"
        settings.SEMANTIC_ICONS_OVERRIDES = {"home": "house", "check": "star"}

        errors = check_overrides_exist()

        assert _ids(errors) == ["icons.E006"]
        assert "'house'" in errors[0].msg
        assert "'acme'" in errors[0].msg

    def test_a_data_path_that_is_a_directory_is_left_to_the_file_checks(
        self, settings: SettingsWrapper, fixture_static: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {"acme": {"data": "icons", "mapping": {}}}
        settings.SEMANTIC_ICONS_SET = "acme"

        assert check_mapping_values_exist() == []
        assert _ids(check_iconify_json_exists()) == ["icons.E002"]

    def test_e006_reports_an_override_missing_a_variant_suffixed_form(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        entry = _custom_set(tmp_path / "acme.json", {"lonely": {"body": "<path/>"}})
        entry["variants"] = {"outline": None, "solid": "-solid"}
        settings.SEMANTIC_ICONS_SETS = {"acme": entry}
        settings.SEMANTIC_ICONS_SET = "acme"
        settings.SEMANTIC_ICONS_OVERRIDES = {"home": "lonely"}

        errors = check_overrides_exist()

        assert _ids(errors) == ["icons.E006"]
        assert "'lonely-solid'" in errors[0].msg
        assert "'solid'" in errors[0].msg


class TestCheckSetsShape:
    def test_a_non_dict_setting_produces_e017(self, settings: SettingsWrapper) -> None:
        settings.SEMANTIC_ICONS_SETS = ["acme"]

        errors = check_sets_shape()

        assert _ids(errors) == ["icons.E017"]
        assert "SEMANTIC_ICONS_SETS" in errors[0].msg

    def test_a_dict_with_a_malformed_entry_is_left_to_e015(
        self, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {"acme": "nope"}

        assert check_sets_shape() == []
        assert _ids(check_custom_sets()) == ["icons.E015"]


MALFORMED_SETS = {
    "uppercase name": ("Acme", {"data": "a.json", "mapping": {}}, "'Acme'"),
    "name with a space": ("my set", {"data": "a.json", "mapping": {}}, "'my set'"),
    "shipped name": ("lucide", {"data": "a.json", "mapping": {}}, "shipped"),
    "entry not a dict": ("acme", "a.json", "'acme'"),
    "missing data": ("acme", {"mapping": {}}, "data"),
    "missing mapping": ("acme", {"data": "a.json"}, "mapping"),
    "variants not a dict": (
        "acme",
        {"data": "a.json", "mapping": {}, "variants": ["solid"]},
        "variants",
    ),
}


class TestCheckCustomSets:
    @pytest.mark.parametrize(
        ("set_name", "definition", "expected"),
        list(MALFORMED_SETS.values()),
        ids=list(MALFORMED_SETS),
    )
    def test_a_malformed_definition_produces_e015_naming_the_set(
        self,
        settings: SettingsWrapper,
        set_name: str,
        definition: object,
        expected: str,
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {set_name: definition}

        errors = check_custom_sets()

        assert _ids(errors) == ["icons.E015"]
        assert expected in errors[0].msg
        assert set_name in errors[0].msg

    def test_a_missing_data_file_on_an_inactive_set_produces_e015(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        missing = tmp_path / "missing.json"
        settings.SEMANTIC_ICONS_SETS = {"acme": {"data": missing, "mapping": {}}}

        errors = check_custom_sets()

        assert _ids(errors) == ["icons.E015"]
        assert str(missing) in errors[0].msg

    def test_a_missing_data_file_on_the_active_set_is_left_to_e002(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {
            "acme": {"data": tmp_path / "missing.json", "mapping": {}}
        }
        settings.SEMANTIC_ICONS_SET = "acme"

        assert check_custom_sets() == []
        assert _ids(check_iconify_json_exists()) == ["icons.E002"]

    def test_data_that_is_not_json_produces_e015(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        path = write_svg(tmp_path / "acme.json", "{not json")
        settings.SEMANTIC_ICONS_SETS = {"acme": {"data": path, "mapping": {}}}

        errors = check_custom_sets()

        assert _ids(errors) == ["icons.E015"]
        assert "JSON" in errors[0].msg

    def test_json_that_is_not_an_object_produces_e015(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        path = write_svg(tmp_path / "acme.json", "[]")
        settings.SEMANTIC_ICONS_SETS = {"acme": {"data": path, "mapping": {}}}

        assert _ids(check_custom_sets()) == ["icons.E015"]

    @pytest.mark.parametrize(
        ("data", "expected"),
        [
            ({"icons": {}}, "prefix"),
            ({"prefix": 3, "icons": {}}, "prefix"),
            ({"prefix": "acme"}, "icons"),
            ({"prefix": "acme", "icons": []}, "icons"),
            ({"prefix": "acme", "icons": {"star": {}}}, "'star'"),
            ({"prefix": "acme", "icons": {"star": {"body": 1}}}, "body"),
            ({"prefix": "acme", "icons": {"star": "<path/>"}}, "'star'"),
            ({"prefix": "acme", "icons": {}, "width": 0}, "width"),
            ({"prefix": "acme", "icons": {}, "height": -4}, "height"),
            ({"prefix": "acme", "icons": {}, "width": 24.5}, "width"),
            ({"prefix": "acme", "icons": {}, "height": "24"}, "height"),
            ({"prefix": "acme", "icons": {}, "width": True}, "width"),
            (
                {"prefix": "acme", "icons": {"star": {"body": "x", "width": 0}}},
                "width",
            ),
            (
                {"prefix": "acme", "icons": {"star": {"body": "x", "height": 1.5}}},
                "height",
            ),
            ({"prefix": "acme", "icons": {}, "left": "4"}, "left"),
            (
                {"prefix": "acme", "icons": {"star": {"body": '<g onclick="x()"/>'}}},
                "'star'",
            ),
            ({"prefix": "acme", "icons": {}, "height": 24}, "no root 'width'"),
            ({"prefix": "acme", "icons": {}, "width": 24}, "no root 'height'"),
            (
                {"prefix": "acme", "icons": {"star": {"body": "x", "top": 1.5}}},
                "top",
            ),
            (
                {"prefix": "acme", "icons": {"star": {"body": "x", "rotate": 1}}},
                "rotate",
            ),
            (
                {"prefix": "acme", "icons": {"star": {"body": "x", "hFlip": True}}},
                "hFlip",
            ),
            (
                {"prefix": "acme", "icons": {"star": {"body": "x", "vFlip": True}}},
                "vFlip",
            ),
        ],
    )
    def test_malformed_json_content_produces_e015(
        self,
        settings: SettingsWrapper,
        tmp_path: Path,
        data: dict[str, object],
        expected: str,
    ) -> None:
        path = write_custom_set(tmp_path / "acme.json", data)
        settings.SEMANTIC_ICONS_SETS = {"acme": {"data": path, "mapping": {}}}

        errors = check_custom_sets()

        assert _ids(errors) == ["icons.E015"]
        assert "'acme'" in errors[0].msg
        assert expected in errors[0].msg

    def test_variants_without_outline_produce_e015(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        entry = _custom_set(tmp_path / "acme.json")
        entry["variants"] = {"solid": "-solid"}
        settings.SEMANTIC_ICONS_SETS = {"acme": entry}

        errors = check_custom_sets()

        assert _ids(errors) == ["icons.E015"]
        assert "'outline'" in errors[0].msg

    def test_a_well_formed_set_is_silent(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {
            "acme-set_2": _custom_set(
                tmp_path / "acme.json",
                {"star": {"body": "<path/>", "width": 16, "height": 16}},
                width=24,
                height=24,
            )
        }

        assert check_custom_sets() == []


class TestCheckSetCoverage:
    def test_a_short_mapping_produces_e016_listing_names_and_a_count(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(tmp_path / "acme.json", {}, {"home": "house"})
        }

        errors = check_set_coverage()

        assert _ids(errors) == ["icons.E016"]
        total = len(icon_registry.registered_names())
        assert f"{total - 1} " in errors[0].msg
        assert "'acme'" in errors[0].msg
        assert "'home'" not in errors[0].msg

    def test_the_message_lists_only_the_first_missing_names(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {"acme": _custom_set(tmp_path / "a.json")}

        errors = check_set_coverage()

        listed = errors[0].msg.count("'") // 2 - 1
        assert 0 < listed < len(icon_registry.registered_names())

    def test_gaps_that_are_own_svg_names_are_silent(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        names = icon_registry.registered_names()
        svg_path = write_svg(
            tmp_path / "x.svg",
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><path d="M0 0"/></svg>',
        )
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(
                tmp_path / "acme.json", {}, dict.fromkeys(names[1:], "g")
            )
        }
        settings.SEMANTIC_ICONS_SVG = {names[0]: svg_path}

        assert check_set_coverage() == []

    def test_an_inactive_set_missing_a_host_added_name_is_silent(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        names = list(icon_registry.registered_names())
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(tmp_path / "acme.json", {}, dict.fromkeys(names, "g"))
        }

        assert check_set_coverage() == []

    def test_an_active_set_missing_a_host_added_name_gets_e010_and_no_e016(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        names = list(icon_registry.registered_names())
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(tmp_path / "acme.json", {}, dict.fromkeys(names, "g"))
        }
        settings.SEMANTIC_ICONS_SET = "acme"

        assert check_set_coverage() == []
        errors = check_names_have_glyphs()
        assert _ids(errors) == ["icons.E010"]
        assert "'acme_badge'" in errors[0].msg

    def test_an_active_set_missing_a_built_in_with_an_override_is_silent(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        names = list(icon_registry.registered_names())
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(
                tmp_path / "acme.json", {}, dict.fromkeys(names[1:], "g")
            )
        }
        settings.SEMANTIC_ICONS_SET = "acme"
        settings.SEMANTIC_ICONS_OVERRIDES = {names[0]: "star"}

        assert check_set_coverage() == []

    def test_an_inactive_set_missing_a_built_in_with_an_override_still_gets_e016(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        names = list(icon_registry.registered_names())
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(
                tmp_path / "acme.json", {}, dict.fromkeys(names[1:], "g")
            )
        }
        settings.SEMANTIC_ICONS_OVERRIDES = {names[0]: "star"}

        errors = check_set_coverage()

        assert _ids(errors) == ["icons.E016"]
        assert repr(names[0]) in errors[0].msg

    def test_a_fully_covered_set_is_silent(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        mapping = dict.fromkeys(icon_registry.registered_names(), "g")
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(tmp_path / "acme.json", {}, mapping)
        }

        assert check_set_coverage() == []

    def test_an_active_set_missing_built_in_names_gets_e016_and_no_e010(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {
            "acme": _custom_set(tmp_path / "acme.json", {}, {"home": "g"})
        }
        settings.SEMANTIC_ICONS_SET = "acme"

        assert _ids(check_set_coverage()) == ["icons.E016"]
        assert check_names_have_glyphs() == []


class TestCustomSetVariantWarning:
    def test_an_active_custom_set_without_solid_produces_w001(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {"acme": _custom_set(tmp_path / "acme.json")}
        settings.SEMANTIC_ICONS_SET = "acme"

        warnings = check_variant_support()

        assert _ids(warnings) == ["icons.W001"]
        assert "'solid'" in warnings[0].msg
        assert "'acme'" in warnings[0].msg

    def test_an_inactive_custom_set_without_solid_is_silent(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SETS = {"acme": _custom_set(tmp_path / "acme.json")}

        assert check_variant_support() == []


def test_every_registry_check_id_is_listed_in_the_module_docstring() -> None:
    from freedom_ls.icons import checks

    listed = checks.__doc__ or ""

    for number in range(9, 18):
        assert f"E{number:03d} " in listed

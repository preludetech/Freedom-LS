"""Tests for the generic icon resolver (freedom_ls.icons.render)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.test import override_settings
from django.utils.safestring import SafeString

from freedom_ls.icons import registry
from freedom_ls.icons.backend import get_icon_backend
from freedom_ls.icons.loader import load_iconify_data
from freedom_ls.icons.render import IconResolutionError, render_icon

from .helpers import write_custom_set, write_icon_set, write_svg


@pytest.fixture(autouse=True)
def _clear_icon_backend_cache():
    """Reset the cached icon backend so override_settings is honoured."""
    get_icon_backend.cache_clear()
    yield
    get_icon_backend.cache_clear()


def _stub_iconify(monkeypatch: pytest.MonkeyPatch, datasets: dict[str, dict[str, Any]]):
    """Replace ``load_iconify_data`` with an in-memory map.

    ``datasets`` is keyed by set name; values look like an iconify JSON file
    (``{"icons": {...}, "width": 24, "height": 24}``).
    """

    def fake_loader(set_name: str):
        if set_name not in datasets:
            raise ValueError(f"unknown set {set_name!r}")
        return datasets[set_name]

    monkeypatch.setattr(
        "freedom_ls.icons.render.load_iconify_data",
        fake_loader,
    )
    monkeypatch.setattr(
        "freedom_ls.icons.backend.load_iconify_data",
        fake_loader,
    )


# ---- Step 1: empty icon -> default_semantic ----


@pytest.mark.parametrize("default_semantic", ["course", "info"])
def test_empty_icon_resolves_to_default_semantic(default_semantic: str) -> None:
    out = render_icon("", default_semantic=default_semantic)
    assert isinstance(out, SafeString)
    assert "<svg" in out
    assert f'aria-label="{default_semantic}"' in out


# ---- Step 2: semantic name ----


@pytest.mark.parametrize(
    ("semantic_name", "default_semantic"),
    [
        ("notes", "course"),
        ("info", "course"),
        ("success", "info"),
    ],
)
def test_semantic_name_resolves_correctly(
    semantic_name: str, default_semantic: str
) -> None:
    out = render_icon(semantic_name, default_semantic=default_semantic)
    assert isinstance(out, SafeString)
    assert "<svg" in out
    assert f'aria-label="{semantic_name}"' in out


# ---- Step 3: literal glyph in the active set ----


@override_settings(SEMANTIC_ICONS_SET="heroicons")
def test_literal_glyph_in_active_set_resolves(monkeypatch: pytest.MonkeyPatch) -> None:
    real_data = load_iconify_data("heroicons")
    fake_heroicons = {
        "icons": {
            **real_data["icons"],
            "widget": {"body": "<path d='M0 0'/>"},
            "widget-solid": {"body": "<path d='M0 0'/>"},
            "widget-20-solid": {"body": "<path d='M0 0'/>"},
            "widget-16-solid": {"body": "<path d='M0 0'/>"},
        },
        "width": 24,
        "height": 24,
    }
    _stub_iconify(monkeypatch, {"heroicons": fake_heroicons})

    out = render_icon("widget", default_semantic="course")
    assert isinstance(out, SafeString)
    assert "<svg" in out
    assert 'aria-label="widget"' in out


@override_settings(SEMANTIC_ICONS_SET="heroicons")
@pytest.mark.parametrize("default_semantic", ["course", "info"])
def test_literal_glyph_in_active_set_uses_parametrised_default_semantic(
    monkeypatch: pytest.MonkeyPatch,
    default_semantic: str,
) -> None:
    """Parametrised default_semantic doesn't affect literal glyph resolution."""
    real_data = load_iconify_data("heroicons")
    fake_heroicons = {
        "icons": {
            **real_data["icons"],
            "widget": {"body": "<path d='M0 0'/>"},
            "widget-solid": {"body": "<path d='M0 0'/>"},
            "widget-20-solid": {"body": "<path d='M0 0'/>"},
            "widget-16-solid": {"body": "<path d='M0 0'/>"},
        },
        "width": 24,
        "height": 24,
    }
    _stub_iconify(monkeypatch, {"heroicons": fake_heroicons})

    out = render_icon("widget", default_semantic=default_semantic)
    assert "<svg" in out
    assert 'aria-label="widget"' in out


# ---- Step 4: <iconset>:<glyph> fallback when literal is absent from active set ----


@override_settings(SEMANTIC_ICONS_SET="heroicons")
def test_iconset_colon_glyph_fallback_used_when_active_lacks_glyph(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_heroicons = load_iconify_data("heroicons")
    real_phosphor = load_iconify_data("phosphor")
    # Active set (heroicons) does NOT have 'drone'; phosphor does.
    fake_heroicons = {
        "icons": dict(real_heroicons["icons"]),
        "width": 24,
        "height": 24,
    }
    fake_phosphor = {
        "icons": {
            **real_phosphor["icons"],
            "drone": {"body": "<path d='M1 1'/>"},
            "drone-fill": {"body": "<path d='M1 1'/>"},
            "drone-bold": {"body": "<path d='M1 1'/>"},
            "drone-light": {"body": "<path d='M1 1'/>"},
            "drone-thin": {"body": "<path d='M1 1'/>"},
        },
        "width": 24,
        "height": 24,
    }
    _stub_iconify(
        monkeypatch,
        {"heroicons": fake_heroicons, "phosphor": fake_phosphor},
    )

    out = render_icon("drone", "phosphor:drone", default_semantic="course")
    assert isinstance(out, SafeString)
    assert "<svg" in out
    assert 'aria-label="drone"' in out


@override_settings(SEMANTIC_ICONS_SET="heroicons")
@pytest.mark.parametrize("default_semantic", ["course", "info"])
def test_iconset_glyph_fallback_uses_parametrised_default_semantic_not_glyph(
    monkeypatch: pytest.MonkeyPatch,
    default_semantic: str,
) -> None:
    """Fallback resolves the glyph, not the default_semantic."""
    real_heroicons = load_iconify_data("heroicons")
    real_phosphor = load_iconify_data("phosphor")
    fake_heroicons = {
        "icons": dict(real_heroicons["icons"]),
        "width": 24,
        "height": 24,
    }
    fake_phosphor = {
        "icons": {
            **real_phosphor["icons"],
            "drone": {"body": "<path d='M1 1'/>"},
            "drone-fill": {"body": "<path d='M1 1'/>"},
            "drone-bold": {"body": "<path d='M1 1'/>"},
            "drone-light": {"body": "<path d='M1 1'/>"},
            "drone-thin": {"body": "<path d='M1 1'/>"},
        },
        "width": 24,
        "height": 24,
    }
    _stub_iconify(
        monkeypatch,
        {"heroicons": fake_heroicons, "phosphor": fake_phosphor},
    )

    out = render_icon("drone", "phosphor:drone", default_semantic=default_semantic)
    assert "<svg" in out
    # The aria-label should be the glyph name, not the default_semantic
    assert 'aria-label="drone"' in out


# ---- Step 5: graceful fallback to default_semantic when nothing resolves ----


@pytest.mark.parametrize("default_semantic", ["course", "info"])
def test_unknown_icon_renders_default_semantic(default_semantic: str) -> None:
    out = render_icon("zzz_no_such_glyph", "", default_semantic=default_semantic)
    assert isinstance(out, SafeString)
    assert "<svg" in out
    assert f'aria-label="{default_semantic}"' in out


@pytest.mark.parametrize("default_semantic", ["course", "info"])
def test_malformed_fallback_renders_default_semantic(default_semantic: str) -> None:
    out = render_icon("zzz_no_such_glyph", "bogus:", default_semantic=default_semantic)
    assert isinstance(out, SafeString)
    assert "<svg" in out
    assert f'aria-label="{default_semantic}"' in out


@pytest.mark.parametrize("default_semantic", ["course", "info"])
def test_unknown_iconset_in_fallback_renders_default_semantic(
    default_semantic: str,
) -> None:
    out = render_icon(
        "zzz_no_such_glyph", "made_up_set:foo", default_semantic=default_semantic
    )
    assert isinstance(out, SafeString)
    assert "<svg" in out
    assert f'aria-label="{default_semantic}"' in out


def test_render_icon_never_raises_for_unknown_icon() -> None:
    """render_icon must not raise for any unrecognised icon string."""
    out = render_icon("definitely_not_real_xyz", default_semantic="course")
    assert "<svg" in out


# ---- Raise paths: half-shipped icon set and unsupported variant ----


@override_settings(SEMANTIC_ICONS_SET="heroicons")
def test_missing_suffixed_glyph_raises_icon_resolution_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """IconResolutionError is raised when the base glyph exists but the suffixed variant does not."""
    real = load_iconify_data("heroicons")
    fake = {
        "icons": {
            **real["icons"],
            "halfshipped": {"body": "<path d='M0 0'/>"},
            # Missing: halfshipped-solid, -20-solid, -16-solid
        },
        "width": 24,
        "height": 24,
    }
    _stub_iconify(monkeypatch, {"heroicons": fake})

    with pytest.raises(IconResolutionError):
        render_icon("halfshipped", default_semantic="course", variant="solid")


@override_settings(SEMANTIC_ICONS_SET="heroicons")
def test_unsupported_variant_raises_value_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ValueError is raised when an unrecognised variant is requested for the active set."""
    real = load_iconify_data("heroicons")
    fake_heroicons = {
        "icons": {
            **real["icons"],
            "widget": {"body": "<path d='M0 0'/>"},
        },
        "width": 24,
        "height": 24,
    }
    _stub_iconify(monkeypatch, {"heroicons": fake_heroicons})

    with pytest.raises(ValueError, match="completely_unknown_variant"):
        render_icon(
            "widget", default_semantic="course", variant="completely_unknown_variant"
        )


def _assert_full_attributes(out: str, name: str, label: str = "") -> None:
    assert 'class="inline size-5"' in out
    assert f'data-icon="{name}"' in out
    if label:
        assert f'role="img" aria-label="{label}"' in out
    else:
        assert 'aria-hidden="true"' in out


def test_host_added_name_renders_through_step_two(settings: SettingsWrapper) -> None:
    settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}

    out = render_icon("acme_badge", default_semantic="course")

    _assert_full_attributes(out, "acme_badge", "acme_badge")


def test_override_of_host_added_name_renders(settings: SettingsWrapper) -> None:
    settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}
    settings.SEMANTIC_ICONS_OVERRIDES = {"acme_badge": "star"}

    out = render_icon("acme_badge", default_semantic="course", aria_label="Badge")

    _assert_full_attributes(out, "acme_badge", "Badge")
    assert out != render_icon("star", default_semantic="course", aria_label="Badge")


def test_misspelt_name_falls_back_to_the_default_semantic() -> None:
    out = render_icon("cuorse", default_semantic="course")

    assert 'data-icon="course"' in out


def test_app_registered_name_renders_through_step_two() -> None:
    with registry.isolated_registrations(
        {"acme": {"acme_badge": {"heroicons": "trophy"}}}
    ):
        out = render_icon("acme_badge", default_semantic="course")

    _assert_full_attributes(out, "acme_badge", "acme_badge")


class TestOwnSvg:
    def test_an_own_svg_for_a_builtin_name_has_the_full_attribute_set(
        self, settings: SettingsWrapper, fixture_static: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SVG = {"home": "icons/outline.svg"}

        out = render_icon("home", default_semantic="info", css_class="size-6")

        assert out == (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" '
            'width="16" height="16" class="inline size-6" role="img" '
            'aria-label="home" data-icon="home">'
            '<g fill="none" stroke="currentColor"><path d="M2 8h12" />'
            '<circle cx="8" cy="8" r="3" /></g></svg>'
        )

    def test_an_own_svg_for_a_host_added_name_renders(
        self, settings: SettingsWrapper, fixture_static: Path
    ) -> None:
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}
        settings.SEMANTIC_ICONS_SVG = {"acme_badge": "icons/outline.svg"}

        out = render_icon("acme_badge", default_semantic="info")

        assert 'data-icon="acme_badge"' in out
        assert '<circle cx="8"' in out

    def test_every_variant_renders_the_same_markup(
        self, settings: SettingsWrapper, fixture_static: Path
    ) -> None:
        settings.SEMANTIC_ICONS_SVG = {"home": "icons/outline.svg"}

        outline = render_icon("home", default_semantic="info", variant="outline")
        solid = render_icon("home", default_semantic="info", variant="solid")

        assert outline == solid

    def test_a_non_zero_origin_is_written_into_the_view_box(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        path = write_svg(
            tmp_path / "a.svg",
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1 -2 10 12"><g/></svg>',
        )
        settings.SEMANTIC_ICONS_SVG = {"home": path}

        out = render_icon("home", default_semantic="info")

        assert 'viewBox="-1 -2 10 12" width="10" height="12"' in out


ACME_ICONS = {
    "width": 24,
    "height": 24,
    "icons": {
        "acme-home": {"body": '<path d="M1 1h4"/>'},
        "acme-home-solid": {"body": '<path d="M2 2h4"/>'},
        "acme-extra": {"body": '<path d="M3 3h4"/>'},
        "acme-extra-solid": {"body": '<path d="M3 3h6"/>'},
    },
}


@pytest.fixture
def acme_set(settings: SettingsWrapper, tmp_path: Path) -> None:
    path = write_custom_set(tmp_path / "acme.json", ACME_ICONS)
    settings.SEMANTIC_ICONS_SETS = {
        "acme": {
            "data": path,
            "mapping": dict.fromkeys(registry.registered_names(), "acme-home"),
            "variants": {"outline": None, "solid": "-solid"},
        }
    }
    settings.SEMANTIC_ICONS_SET = "acme"


@pytest.mark.usefixtures("acme_set")
class TestCustomSet:
    def test_a_name_renders_in_outline_from_the_hosts_file(self) -> None:
        out = render_icon("home", default_semantic="info")

        _assert_full_attributes(out, "home", "home")
        assert 'd="M1 1h4"' in out

    def test_a_name_renders_in_a_suffixed_variant(self) -> None:
        out = render_icon("home", default_semantic="info", variant="solid")

        assert 'd="M2 2h4"' in out

    def test_a_custom_glyph_renders_as_a_literal(self) -> None:
        out = render_icon("acme-extra", default_semantic="info")

        assert out == (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
            'width="24" height="24" class="inline size-5" role="img" '
            'aria-label="acme-extra"><path d="M3 3h4"/></svg>'
        )

    def test_a_custom_glyph_renders_through_the_set_prefixed_fallback(
        self, settings: SettingsWrapper
    ) -> None:
        settings.SEMANTIC_ICONS_SET = "heroicons"

        out = render_icon(
            "nope", "acme:acme-extra", default_semantic="info", variant="solid"
        )

        assert 'd="M3 3h6"' in out
        assert 'aria-label="acme-extra"' in out

    def test_the_iconify_dir_does_not_overlay_the_custom_set(
        self, settings: SettingsWrapper, tmp_path: Path
    ) -> None:
        overlay = tmp_path / "overlay"
        write_icon_set(overlay, "heroicons", {"icons": {"acme-home": {"body": "<g/>"}}})
        settings.SEMANTIC_ICONS_ICONIFY_DIR = overlay

        assert 'd="M1 1h4"' in render_icon("home", default_semantic="info")


@pytest.mark.parametrize(
    "value", ["not a dict", {"acme": {"data": "x.json"}}, {"acme": "x.json"}]
)
def test_a_malformed_custom_sets_setting_leaves_the_shipped_sets_working(
    settings: SettingsWrapper, value: object
) -> None:
    settings.SEMANTIC_ICONS_SETS = value

    out = render_icon("home", default_semantic="info")

    assert 'data-icon="home"' in out
    assert "acme" not in registry.icon_sets()

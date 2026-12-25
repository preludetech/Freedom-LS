import re
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest

from django.test import override_settings

from freedom_ls.icons.backend import (
    DefaultIconBackend,
    IconBackend,
    UnknownIconError,
    _validate_svg_body,
    build_svg,
    get_icon_backend,
    svg_markup,
)
from freedom_ls.icons.loader import DEFAULT_ICON_SIZE, IconEntry, load_iconify_data
from freedom_ls.icons.svg import OwnSvgError

from .helpers import write_icon_set


class MockBackend(IconBackend):
    def render(
        self,
        semantic_name: str,
        variant: str = "outline",
        css_class: str = "size-5",
        aria_label: str = "",
    ) -> str:
        return f"<mock>{semantic_name}|{variant}|{css_class}|{aria_label}</mock>"


@pytest.fixture(autouse=True)
def _clear_backend_cache() -> Iterator[None]:
    get_icon_backend.cache_clear()
    yield
    get_icon_backend.cache_clear()


class TestGetIconBackend:
    def test_returns_default_backend_when_not_configured(self) -> None:
        assert isinstance(get_icon_backend(), DefaultIconBackend)

    @override_settings(
        SEMANTIC_ICONS_BACKEND="freedom_ls.icons.tests.test_backend.MockBackend"
    )
    def test_returns_custom_backend_instance(self) -> None:
        backend = get_icon_backend()
        assert backend is not None
        assert isinstance(backend, IconBackend)
        assert type(backend).__name__ == "MockBackend"


class TestRenderIconHtml:
    def test_default_uses_builtin_renderer(self) -> None:
        result = get_icon_backend().render("success")
        assert "<svg" in result

    @override_settings(
        SEMANTIC_ICONS_BACKEND="freedom_ls.icons.tests.test_backend.MockBackend"
    )
    def test_custom_backend_output_is_used(self) -> None:
        result = get_icon_backend().render("success")
        assert "<mock>success|" in result

    @override_settings(
        SEMANTIC_ICONS_BACKEND="freedom_ls.icons.tests.test_backend.MockBackend"
    )
    def test_custom_backend_receives_all_params(self) -> None:
        result = get_icon_backend().render(
            "success", variant="solid", css_class="size-6", aria_label="Done"
        )
        assert result == "<mock>success|solid|size-6|Done</mock>"


_backend = DefaultIconBackend()


def render_icon(
    semantic_name: str,
    variant: str = "outline",
    css_class: str = "size-5",
    aria_label: str = "",
) -> str:
    return _backend.render(
        semantic_name, variant=variant, css_class=css_class, aria_label=aria_label
    )


class TestDefaultIconBackendRender:
    def test_returns_svg_with_viewbox(self) -> None:
        result = render_icon("success")
        assert "<svg" in result
        assert re.search(r'viewBox="0 0 \d+ \d+"', result)
        assert "</svg>" in result

    def test_svg_has_intrinsic_width_and_height(self) -> None:
        """Without a stylesheet, only the width/height attributes bound the icon."""
        result = render_icon("success")
        assert 'width="24"' in result
        assert 'height="24"' in result

    @override_settings(SEMANTIC_ICONS_SET="heroicons")
    def test_intrinsic_size_tracks_the_icon_sets_own_dimensions(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        real_data = load_iconify_data("heroicons")
        fake_heroicons = {**real_data, "width": 20, "height": 20}
        monkeypatch.setattr(
            "freedom_ls.icons.backend.load_iconify_data",
            lambda set_name: fake_heroicons if set_name == "heroicons" else real_data,
        )

        result = render_icon("success")

        assert 'width="20"' in result
        assert 'height="20"' in result
        assert 'width="24"' not in result

    @override_settings(SEMANTIC_ICONS_SET="heroicons")
    def test_returns_svg_with_non_24_viewbox_when_active_set_glyphs_differ(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A downstream set whose glyphs aren't 24x24 still gets a structural viewBox."""
        real_data = load_iconify_data("heroicons")
        fake_heroicons = {**real_data, "width": 20, "height": 20}
        monkeypatch.setattr(
            "freedom_ls.icons.backend.load_iconify_data",
            lambda set_name: fake_heroicons if set_name == "heroicons" else real_data,
        )

        result = render_icon("success")

        assert re.search(r'viewBox="0 0 \d+ \d+"', result)
        assert 'viewBox="0 0 20 20"' in result
        assert 'viewBox="0 0 24 24"' not in result

    def test_custom_class(self) -> None:
        result = render_icon("success", css_class="size-6 text-red-500")
        assert 'class="inline size-6 text-red-500"' in result

    def test_an_unlabelled_icon_is_hidden_from_assistive_tech(self) -> None:
        result = render_icon("success")
        assert 'aria-hidden="true"' in result
        assert "aria-label" not in result
        assert "role=" not in result

    def test_a_labelled_icon_is_an_image_with_that_name(self) -> None:
        result = render_icon("success", aria_label="Done")
        assert 'role="img"' in result
        assert 'aria-label="Done"' in result
        assert "aria-hidden" not in result

    def test_the_svg_carries_its_semantic_name_as_data(self) -> None:
        result = render_icon("success")
        assert 'data-icon="success"' in result

    def test_contains_svg_path_data(self) -> None:
        result = render_icon("success")
        assert "<path" in result

    def test_solid_variant_produces_different_output(self) -> None:
        outline = render_icon("success", variant="outline")
        solid = render_icon("success", variant="solid")
        assert outline != solid
        assert "<svg" in solid

    @override_settings(SEMANTIC_ICONS_SET="tabler")
    def test_a_tabler_glyph_with_no_filled_form_draws_its_outline_for_solid(
        self,
    ) -> None:
        outline = render_icon("previous")

        assert render_icon("previous", variant="solid") == outline

    @override_settings(SEMANTIC_ICONS_SET="tabler")
    def test_a_tabler_glyph_with_a_filled_form_draws_it_for_solid(self) -> None:
        outline = render_icon("success")

        assert render_icon("success", variant="solid") != outline

    def test_a_name_that_is_not_a_string_raises_unknown_icon_error(self) -> None:
        with pytest.raises(UnknownIconError):
            get_icon_backend().render(cast(str, None))

    def test_missing_semantic_name_raises_unknown_icon_error(self) -> None:
        with pytest.raises(UnknownIconError):
            render_icon("nonexistent_icon_xyz")

    @override_settings(SEMANTIC_ICONS_OVERRIDES={"success": "star"})
    def test_overrides_are_applied(self) -> None:
        result = render_icon("success")
        # "star" icon should be rendered instead of "check-circle"
        assert "<svg" in result
        # The body should be from the "star" icon, not "check-circle"
        normal = render_icon("next")  # unaffected
        assert result != normal

    @override_settings(SEMANTIC_ICONS_SET="lucide")
    def test_lucide_icon_set(self) -> None:
        result = render_icon("success")
        assert "<svg" in result
        assert 'viewBox="0 0 24 24"' in result

    @pytest.mark.parametrize("icon_set", ["tabler", "phosphor"])
    def test_other_bundled_icon_sets_render_svg(self, icon_set: str) -> None:
        with override_settings(SEMANTIC_ICONS_SET=icon_set):
            result = render_icon("success")
        assert "<svg" in result

    def test_aria_label_is_escaped(self) -> None:
        result = render_icon("success", aria_label='<script>alert("xss")</script>')
        assert "<script>" not in result
        assert "&lt;script&gt;" in result

    @override_settings(SEMANTIC_ICONS_SET="lucide")
    def test_a_variant_the_active_set_lacks_draws_the_outline_glyph(self) -> None:
        outline = render_icon("success")

        assert render_icon("success", variant="solid") == outline

    @override_settings(SEMANTIC_ICONS_SET="lucide")
    def test_a_variant_no_set_has_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="no_such_variant"):
            render_icon("success", variant="no_such_variant")


class TestBuildSvg:
    def test_an_entry_with_no_size_from_a_file_with_no_size_draws_at_the_default(
        self, iconify_dir: Path
    ) -> None:
        write_icon_set(
            iconify_dir, "phosphor", {"icons": {"sizeless": {"body": "<g/>"}}}
        )

        svg = build_svg("phosphor", "sizeless", "size-5", "")

        assert f'width="{DEFAULT_ICON_SIZE}" height="{DEFAULT_ICON_SIZE}"' in svg

    def test_an_entrys_left_and_top_offsets_reach_the_view_box(
        self, iconify_dir: Path
    ) -> None:
        entry = {"body": "<g/>", "left": -4, "top": -2, "width": 32, "height": 32}
        write_icon_set(iconify_dir, "phosphor", {"icons": {"shifted": entry}})

        svg = build_svg("phosphor", "shifted", "size-5", "")

        assert 'viewBox="-4 -2 32 32"' in svg


class TestSvgMarkup:
    def test_a_large_precise_view_box_is_written_in_full(self) -> None:
        entry: IconEntry = {
            "body": "<g/>",
            "left": 100000.5,
            "top": 0,
            "width": 1000,
            "height": 1234567.5,
        }

        markup = svg_markup(entry, "size-5", "")

        assert 'viewBox="100000.5 0 1000 1234567.5"' in markup


class TestValidateSvgBody:
    def test_clean_body_passes(self) -> None:
        body = '<path fill="none" stroke="currentColor" d="M9 12.75L11.25 15"/>'
        assert _validate_svg_body(body) == body

    def test_script_tag_rejected(self) -> None:
        with pytest.raises(OwnSvgError) as raised:
            _validate_svg_body('<script>alert("xss")</script>')

        assert raised.value.code == "unsafe_body"

    def test_foreign_object_rejected(self) -> None:
        with pytest.raises(OwnSvgError) as raised:
            _validate_svg_body("<foreignObject>content</foreignObject>")

        assert raised.value.code == "unsafe_body"

    def test_event_handler_rejected(self) -> None:
        with pytest.raises(OwnSvgError) as raised:
            _validate_svg_body('<path onload="alert(1)" d="M0 0"/>')

        assert raised.value.code == "unsafe_body"

    def test_event_handler_after_a_slash_rejected(self) -> None:
        with pytest.raises(OwnSvgError) as raised:
            _validate_svg_body('<path/onload="alert(1)" d="M0 0"/>')

        assert raised.value.code == "unsafe_body"

"""Tests for the <c-icon /> cotton component."""

import pytest
from django_cotton.compiler_regex import CottonCompiler
from pytest_django.fixtures import SettingsWrapper

from django.template import Context, Template

from freedom_ls.icons.backend import UnknownIconError

_cotton_compiler = CottonCompiler()


def _render(template_string: str) -> str:
    """Render a template string containing a cotton component.

    Uses the CottonCompiler to preprocess <c-icon /> tags into
    Django template tags before rendering.
    """
    processed = _cotton_compiler.process(template_string)
    return Template(processed).render(Context())


class TestIconCottonComponent:
    """Tests for the <c-icon /> cotton component."""

    def test_a_default_render_is_an_unescaped_decorative_svg(self) -> None:
        result = _render('<c-icon name="next" />')

        assert "<svg" in result
        assert "</svg>" in result
        assert "&lt;svg" not in result
        assert 'aria-hidden="true"' in result
        assert "role=" not in result
        assert "aria-label" not in result
        assert 'data-icon="next"' in result

    def test_custom_aria_label(self) -> None:
        result = _render('<c-icon name="success" aria_label="Done" />')
        assert 'aria-label="Done"' in result

    def test_solid_variant(self) -> None:
        outline_result = _render('<c-icon name="next" />')
        solid_result = _render('<c-icon name="next" variant="solid" />')
        assert "<svg" in solid_result
        assert outline_result != solid_result

    def test_custom_class(self) -> None:
        result = _render('<c-icon name="next" class="size-6 text-red-500" />')
        assert 'class="inline size-6 text-red-500"' in result

    def test_unknown_name_raises(self) -> None:
        with pytest.raises(UnknownIconError):
            _render('<c-icon name="nonexistent_xyz" />')

    def test_misspelt_name_suggests_the_close_match(self) -> None:
        with pytest.raises(UnknownIconError) as error:
            _render('<c-icon name="cuorse" />')

        assert isinstance(error.value, LookupError)
        assert "'cuorse'" in str(error.value)
        assert "course" in str(error.value)


class TestHostAddedName:
    """A name the host registers renders like a built-in."""

    @pytest.fixture(autouse=True)
    def _host_name(self, settings: SettingsWrapper) -> None:
        settings.SEMANTIC_ICONS_NAMES = {"acme_badge": {"heroicons": "trophy"}}

    def test_host_name_renders_labelled(self) -> None:
        result = _render('<c-icon name="acme_badge" aria_label="Badge" />')
        assert 'role="img" aria-label="Badge"' in result

    def test_a_host_name_renders_decorative_and_an_override_restyles_it(
        self, settings: SettingsWrapper
    ) -> None:
        plain = _render('<c-icon name="acme_badge" />')
        assert 'data-icon="acme_badge"' in plain
        assert 'aria-hidden="true"' in plain

        settings.SEMANTIC_ICONS_OVERRIDES = {"acme_badge": "star"}

        assert _render('<c-icon name="acme_badge" />') != plain

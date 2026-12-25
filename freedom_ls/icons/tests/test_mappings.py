import pytest

from freedom_ls.icons.loader import load_iconify_data
from freedom_ls.icons.mappings import ICON_SETS, IconSetConfig, required_glyphs
from freedom_ls.icons.semantic_names import SEMANTIC_ICON_NAMES


class TestShippedSets:
    def test_every_set_maps_exactly_the_semantic_names(self) -> None:
        mismatched = {
            set_name: set(set_config.mapping) ^ SEMANTIC_ICON_NAMES
            for set_name, set_config in ICON_SETS.items()
            if set(set_config.mapping) != SEMANTIC_ICON_NAMES
        }

        assert mismatched == {}

    def test_every_set_draws_outline_with_no_suffix(self) -> None:
        wrong = [
            set_name
            for set_name, set_config in ICON_SETS.items()
            if set_config.variants.get("outline", "undeclared") is not None
        ]

        assert wrong == []

    def test_every_mapped_glyph_exists_in_its_sets_iconify_json(self) -> None:
        missing = [
            (set_name, semantic, icon_name)
            for set_name, set_config in ICON_SETS.items()
            for semantic, icon_name in set_config.mapping.items()
            if icon_name not in load_iconify_data(set_name)["icons"]
        ]

        assert missing == []

    def test_names_that_must_look_different_have_different_glyphs(self) -> None:
        # quick_view previews a record in place and open_page leaves for its own page.
        # The password button swaps show_password for hide_password.
        pairs = [
            ("quick_view", "open_page"),
            ("show_password", "hide_password"),
            ("mark_details", "quick_view"),
        ]

        shared = [
            (set_name, first, second)
            for set_name, set_config in ICON_SETS.items()
            for first, second in pairs
            if set_config.mapping[first] == set_config.mapping[second]
        ]

        assert shared == []


class TestRequiredGlyphs:
    def test_set_without_suffixes_needs_only_the_mapped_glyphs(self) -> None:
        mapping_values = set(ICON_SETS["lucide"].mapping.values())

        result = required_glyphs("lucide")

        assert result == mapping_values

    def test_each_mapped_glyph_is_paired_with_every_variant_suffix(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        small_set = IconSetConfig(
            mapping={"home": "house", "close": "x"},
            variants={"outline": None, "solid": "-solid", "mini": "-mini"},
        )
        monkeypatch.setitem(ICON_SETS, "small", small_set)

        result = required_glyphs("small")

        assert result == {
            "house",
            "x",
            "house-solid",
            "x-solid",
            "house-mini",
            "x-mini",
        }

    def test_unknown_set_raises_key_error(self) -> None:
        with pytest.raises(KeyError):
            required_glyphs("no-such-set")

"""The bundled icon data under `freedom_ls/icons/data/` is complete, licensed and small.

It reads only `BUNDLED_DATA_DIR`, so it needs no `node_modules` and runs standalone.
"""

import json
from pathlib import Path
from typing import TypedDict

import pytest

from freedom_ls.icons.loader import BUNDLED_DATA_DIR, PACKAGE_MAP
from freedom_ls.icons.mappings import ICON_SETS, required_glyphs

MAX_FILE_BYTES = 1_000_000


class ManifestEntry(TypedDict):
    package: str
    version: str
    license: str
    license_url: str
    glyphs: list[str]
    missing_glyphs: list[str]


def manifest() -> dict[str, ManifestEntry]:
    data: dict[str, ManifestEntry] = json.loads(
        (BUNDLED_DATA_DIR / "manifest.json").read_text()
    )
    return data


def set_dir(set_name: str) -> Path:
    return BUNDLED_DATA_DIR / PACKAGE_MAP[set_name]


def test_manifest_lists_exactly_the_icon_sets() -> None:
    assert sorted(manifest()) == sorted(ICON_SETS)


@pytest.mark.parametrize("set_name", list(ICON_SETS))
class TestBundledSet:
    def test_the_manifest_accounts_for_the_icons_file(self, set_name: str) -> None:
        icons = json.loads((set_dir(set_name) / "icons.json").read_text())["icons"]
        entry = manifest()[set_name]
        missing = entry["missing_glyphs"]

        assert set(icons) | set(missing) == required_glyphs(set_name)
        assert set(icons) & set(missing) == set()
        assert entry["glyphs"] == sorted(icons)
        assert entry["version"]

    def test_licence_file_is_not_empty(self, set_name: str) -> None:
        licence = set_dir(set_name) / "LICENSE"

        assert licence.stat().st_size > 0

    def test_icons_file_is_under_one_megabyte(self, set_name: str) -> None:
        icons_file = set_dir(set_name) / "icons.json"

        assert icons_file.stat().st_size < MAX_FILE_BYTES


def test_manifest_is_under_one_megabyte() -> None:
    assert (BUNDLED_DATA_DIR / "manifest.json").stat().st_size < MAX_FILE_BYTES

"""Tests for loading a host's own SVG files."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.contrib.staticfiles import finders

from freedom_ls.icons import svg
from freedom_ls.icons.loader import HostFileError

from .helpers import FIXTURE_STATIC_DIR, write_svg

SVG_OPEN = '<svg xmlns="http://www.w3.org/2000/svg"'


def test_an_absolute_path_loads(tmp_path: Path) -> None:
    path = write_svg(tmp_path / "a.svg", f'{SVG_OPEN} viewBox="0 0 10 10"><g/></svg>')

    entry = svg.load_own_svg(path)

    assert entry["body"] == "<g />"
    assert (entry["width"], entry["height"]) == (10, 10)


def test_a_finders_path_loads(fixture_static: Path) -> None:
    entry = svg.load_own_svg("icons/outline.svg")

    assert '<circle cx="8" cy="8" r="3" />' in entry["body"]
    assert (entry["left"], entry["top"], entry["width"], entry["height"]) == (
        0,
        0,
        16,
        16,
    )


def test_a_non_zero_view_box_origin_is_kept(tmp_path: Path) -> None:
    path = write_svg(
        tmp_path / "a.svg",
        f'{SVG_OPEN} viewBox="-2 -3 20 30" width="99" height="99"><g/></svg>',
    )

    entry = svg.load_own_svg(path)

    assert (entry["left"], entry["top"], entry["width"], entry["height"]) == (
        -2,
        -3,
        20,
        30,
    )
    assert "99" not in entry["body"]


def test_without_a_view_box_the_numeric_size_gives_the_view_box(
    tmp_path: Path,
) -> None:
    path = write_svg(
        tmp_path / "a.svg", f'{SVG_OPEN} width="32" height="16"><g/></svg>'
    )

    entry = svg.load_own_svg(path)

    assert (entry["left"], entry["top"], entry["width"], entry["height"]) == (
        0,
        0,
        32,
        16,
    )


def test_the_output_has_no_namespace_prefix(tmp_path: Path) -> None:
    path = write_svg(
        tmp_path / "a.svg", f'{SVG_OPEN} viewBox="0 0 8 8"><path d="M0 0"/></svg>'
    )

    body = svg.load_own_svg(path)["body"]

    assert "ns0:" not in body
    assert "xmlns" not in body
    assert body.startswith("<path")


def test_a_file_with_no_size_fails(tmp_path: Path) -> None:
    path = write_svg(tmp_path / "a.svg", f"{SVG_OPEN}><g/></svg>")

    with pytest.raises(svg.OwnSvgError, match="size"):
        svg.load_own_svg(path)


def test_a_non_svg_root_fails(tmp_path: Path) -> None:
    path = write_svg(tmp_path / "a.svg", "<html><body/></html>")

    with pytest.raises(svg.OwnSvgError, match="not an svg element"):
        svg.load_own_svg(path)


def test_a_file_that_is_not_xml_fails(tmp_path: Path) -> None:
    path = write_svg(tmp_path / "a.svg", "<svg")

    with pytest.raises(svg.OwnSvgError):
        svg.load_own_svg(path)


@pytest.mark.parametrize("value", ["", "   "])
def test_an_empty_value_fails(value: str) -> None:
    with pytest.raises(HostFileError, match="empty"):
        svg.load_own_svg(value)


def test_a_parent_directory_path_fails(fixture_static: Path) -> None:
    with pytest.raises(HostFileError, match=r"\.\."):
        svg.load_own_svg("icons/../icons/outline.svg")


def test_a_missing_file_fails(fixture_static: Path) -> None:
    with pytest.raises(HostFileError, match="staticfiles finders"):
        svg.load_own_svg("icons/missing.svg")


def test_a_missing_absolute_file_fails(tmp_path: Path) -> None:
    with pytest.raises(HostFileError, match="does not exist"):
        svg.load_own_svg(tmp_path / "missing.svg")


def test_the_finders_and_the_file_are_read_once_across_many_renders(
    fixture_static: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []
    real_find = finders.find

    def counting_find(path: str) -> str | None:
        calls.append(path)
        return real_find(path)

    monkeypatch.setattr(finders, "find", counting_find)
    reads: list[Path] = []
    real_read_text = Path.read_text

    def counting_read_text(self: Path) -> str:
        reads.append(self)
        return real_read_text(self)

    monkeypatch.setattr(Path, "read_text", counting_read_text)

    for _ in range(5):
        svg.load_own_svg("icons/outline.svg")

    assert calls == ["icons/outline.svg"]
    assert reads == [FIXTURE_STATIC_DIR / "icons" / "outline.svg"]


def test_a_changed_file_is_read_again_when_debug_is_on(
    settings: SettingsWrapper, tmp_path: Path
) -> None:
    settings.DEBUG = True
    path = write_svg(tmp_path / "a.svg", f'{SVG_OPEN} viewBox="0 0 8 8"><g/></svg>')
    assert svg.load_own_svg(path)["body"] == "<g />"

    write_svg(path, f'{SVG_OPEN} viewBox="0 0 8 8"><circle r="1"/></svg>')
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))

    assert svg.load_own_svg(path)["body"] == '<circle r="1" />'


def test_a_changed_file_is_not_read_again_when_debug_is_off(
    settings: SettingsWrapper, tmp_path: Path
) -> None:
    settings.DEBUG = False
    path = write_svg(tmp_path / "a.svg", f'{SVG_OPEN} viewBox="0 0 8 8"><g/></svg>')
    svg.load_own_svg(path)

    write_svg(path, f'{SVG_OPEN} viewBox="0 0 8 8"><circle r="1"/></svg>')

    assert svg.load_own_svg(path)["body"] == "<g />"

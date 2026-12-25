"""Tests for loading a host's own SVG files."""

from __future__ import annotations

import os
import re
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

    with pytest.raises(svg.OwnSvgError) as raised:
        svg.load_own_svg(path)

    assert raised.value.code == "no_size"


@pytest.mark.parametrize("view_box", ["0 0 nan 8", "0 0 8 inf", "nan 0 8 8"])
def test_a_view_box_with_a_non_finite_number_fails(
    tmp_path: Path, view_box: str
) -> None:
    path = write_svg(tmp_path / "a.svg", f'{SVG_OPEN} viewBox="{view_box}"><g/></svg>')

    with pytest.raises(svg.OwnSvgError) as raised:
        svg.load_own_svg(path)

    assert raised.value.code == "view_box_not_finite"


def test_a_non_svg_root_fails(tmp_path: Path) -> None:
    path = write_svg(tmp_path / "a.svg", "<html><body/></html>")

    with pytest.raises(svg.OwnSvgError) as raised:
        svg.load_own_svg(path)

    assert raised.value.code == "not_svg_root"


def test_an_svg_root_without_the_namespace_fails_for_the_missing_namespace(
    tmp_path: Path,
) -> None:
    path = write_svg(tmp_path / "a.svg", '<svg viewBox="0 0 8 8"><g/></svg>')

    with pytest.raises(svg.OwnSvgError) as raised:
        svg.load_own_svg(path)

    assert raised.value.code == "missing_namespace"


def test_a_path_that_is_a_directory_fails(fixture_static: Path) -> None:
    with pytest.raises(HostFileError) as raised:
        svg.load_own_svg("icons")

    assert raised.value.code == "not_a_file"


def test_a_file_that_is_not_xml_fails(tmp_path: Path) -> None:
    path = write_svg(tmp_path / "a.svg", "<svg")

    with pytest.raises(svg.OwnSvgError):
        svg.load_own_svg(path)


@pytest.mark.parametrize("value", ["", "   "])
def test_an_empty_value_fails(value: str) -> None:
    with pytest.raises(HostFileError) as raised:
        svg.load_own_svg(value)

    assert raised.value.code == "empty_path"


def test_a_parent_directory_path_fails(fixture_static: Path) -> None:
    with pytest.raises(HostFileError) as raised:
        svg.load_own_svg("icons/../icons/outline.svg")

    assert raised.value.code == "parent_directory"


def test_a_missing_file_fails(fixture_static: Path) -> None:
    with pytest.raises(HostFileError) as raised:
        svg.load_own_svg("icons/missing.svg")

    assert raised.value.code == "not_in_finders"


def test_a_missing_absolute_file_fails(tmp_path: Path) -> None:
    with pytest.raises(HostFileError) as raised:
        svg.load_own_svg(tmp_path / "missing.svg")

    assert raised.value.code == "missing_file"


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


def _load(tmp_path: Path, inner: str, open_tag: str | None = None) -> str:
    opening = open_tag or f'{SVG_OPEN} viewBox="0 0 8 8"'
    path = write_svg(tmp_path / "a.svg", f"{opening}>{inner}</svg>")
    return svg.load_own_svg(path)["body"]


def _assert_rejected(tmp_path: Path, inner: str, open_tag: str | None = None) -> None:
    with pytest.raises(svg.OwnSvgError):
        _load(tmp_path, inner, open_tag)


def test_title_desc_and_metadata_are_dropped(tmp_path: Path) -> None:
    body = _load(
        tmp_path,
        "<title>Home</title><desc>d</desc><metadata/><path d='M0 0'/><!-- c -->",
    )

    assert "Home" not in body
    assert "<desc" not in body
    assert "<metadata" not in body
    assert "c -->" not in body
    assert "<path" in body


def test_root_presentation_attributes_move_to_a_wrapping_group(
    tmp_path: Path,
) -> None:
    body = _load(
        tmp_path,
        "<path d='M0 0'/>",
        f'{SVG_OPEN} viewBox="0 0 8 8" fill="none" stroke="currentColor"'
        ' stroke-width="2" class="big" id="x" style="color:red" role="img"'
        ' aria-label="x" version="1.1" x="0" y="0"',
    )

    assert body.startswith("<g")
    assert 'fill="none"' in body
    assert 'stroke="currentColor"' in body
    assert 'stroke-width="2"' in body
    for stripped in ("class", "style", "role", "aria-label", "version", 'id="x"'):
        assert stripped not in body


def test_ids_and_their_references_are_rewritten_consistently(
    tmp_path: Path,
) -> None:
    inner = (
        '<defs><linearGradient id="g"><stop offset="0"/></linearGradient>'
        '<clipPath id="c"><rect width="1" height="1"/></clipPath></defs>'
        '<path d="M0 0" fill="url(#g)" clip-path="url(#c)"/>'
        '<use href="#c"/><use xlink:href="#g"/>'
    )
    opening = f'{SVG_OPEN} xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 8 8"'

    body = _load(tmp_path, inner, opening)

    match = re.search(r'id="(si-[0-9a-f]{8}-)g"', body)
    assert match is not None
    prefix = match.group(1)
    assert f'id="{prefix}c"' in body
    assert f'fill="url(#{prefix}g)"' in body
    assert f'clip-path="url(#{prefix}c)"' in body
    assert f'href="#{prefix}c"' in body
    assert f'xlink:href="#{prefix}g"' in body
    assert "ns0:" not in body
    assert "xmlns" not in body


def test_the_same_file_gives_the_same_ids_twice(tmp_path: Path) -> None:
    text = f'{SVG_OPEN} viewBox="0 0 8 8"><g id="a"/></svg>'
    first = write_svg(tmp_path / "a.svg", text)
    second = write_svg(tmp_path / "b.svg", text)

    assert svg.load_own_svg(first)["body"] == svg.load_own_svg(second)["body"]


def test_different_files_give_different_ids(tmp_path: Path) -> None:
    first = write_svg(
        tmp_path / "a.svg", f'{SVG_OPEN} viewBox="0 0 8 8"><g id="a"/></svg>'
    )
    second = write_svg(
        tmp_path / "b.svg", f'{SVG_OPEN} viewBox="0 0 8 9"><g id="a"/></svg>'
    )

    assert svg.load_own_svg(first)["body"] != svg.load_own_svg(second)["body"]


def test_mask_content_units_passes(tmp_path: Path) -> None:
    body = _load(tmp_path, '<mask id="m" maskContentUnits="userSpaceOnUse"/>')

    assert "maskContentUnits" in body


def test_an_attribute_whose_name_ends_in_a_hyphen_and_on_word_passes(
    tmp_path: Path,
) -> None:
    body = _load(tmp_path, '<path data-only="1" d="M0 0"/>')

    assert 'data-only="1"' in body


def test_a_spaced_reference_to_an_id_in_the_file_is_rewritten(tmp_path: Path) -> None:
    body = _load(tmp_path, '<path d="M0 0" fill="url( #a )"/>')

    assert re.search(r'fill="url\(#si-[0-9a-f]{8}-a\)"', body)


def test_a_foreign_namespace_attribute_is_dropped(tmp_path: Path) -> None:
    body = _load(
        tmp_path,
        '<path d="M0 0" inkscape:label="x"/>',
        f'{SVG_OPEN} xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"'
        ' viewBox="0 0 8 8"',
    )

    assert "inkscape" not in body
    assert "label" not in body


@pytest.mark.parametrize(
    "inner",
    [
        "<script>alert(1)</script>",
        '<path d="M0 0" onclick="x()"/>',
        '<path d="M0 0" ONLOAD="x()"/>',
        '<use href="https://example.com/a.svg#x"/>',
        '<use xlink:href="http://example.com/a.svg#x"/>',
        '<use href="a.svg#x"/>',
        '<path d="M0 0" fill="javascript:alert(1)"/>',
        '<path d="M0 0" data-x="data:text/html,x"/>',
        '<path d="M0 0" fill="url(https://example.com/x)"/>',
        '<path d="M0 0" fill="url(x.svg#a)"/>',
        '<path d="M0 0" mask="url(http://example.com/x"/>',
        '<path d="M0 0" style="mask:u\\72l(http://example.com/x)"/>',
        """<path d="M0 0" style="mask-image:image-set('http://example.com/x' 1x)"/>""",
        "<foreignObject/>",
        "<text>hi</text>",
        "<style>path{}</style>",
        "<image href='#a'/>",
        '<p xmlns="http://www.w3.org/1999/xhtml">x</p>',
        '<path xmlns="http://example.com/other" d="M0 0"/>',
        '<g><g><path d="M0 0" onmouseover="x()"/></g></g>',
    ],
)
def test_unsafe_content_fails(tmp_path: Path, inner: str) -> None:
    opening = f'{SVG_OPEN} xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 8 8"'

    _assert_rejected(tmp_path, inner, opening)


@pytest.mark.parametrize(
    "prolog",
    [
        '<!DOCTYPE svg [<!ENTITY a "b">]>',
        "<!DOCTYPE svg>",
        '<!ENTITY a "b">',
    ],
)
def test_doctype_and_entity_declarations_fail_before_parsing(
    tmp_path: Path, prolog: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("the text was parsed")

    monkeypatch.setattr(svg.ET, "fromstring", refuse)
    path = write_svg(
        tmp_path / "a.svg", f'{prolog}{SVG_OPEN} viewBox="0 0 8 8"><g/></svg>'
    )

    with pytest.raises(svg.OwnSvgError) as raised:
        svg.load_own_svg(path)

    assert raised.value.code == "declaration"

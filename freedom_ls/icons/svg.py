"""A host's own SVG files, read into the same entry shape as an icon-set glyph."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET  # nosec B405  # the files are the host's own
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

from freedom_ls.icons.loader import IconEntry, find_host_file

SVG_NS = "http://www.w3.org/2000/svg"

_DANGEROUS_SVG_PATTERN = re.compile(r"<script|<foreignObject|on\w+\s*=", re.IGNORECASE)
_NUMBER = r"-?\d+(?:\.\d+)?"
_SIZE_PATTERN = re.compile(rf"^\s*({_NUMBER})(?:px)?\s*$")


class OwnSvgError(ValueError):
    """A host SVG file that cannot be turned into an icon."""


@dataclass(frozen=True)
class _Loaded:
    entry: IconEntry
    path: Path
    mtime_ns: int


# Keyed on the raw setting value, so the finders and the file are read once per value.
_cache: dict[str | Path, _Loaded] = {}


def clear_cache() -> None:
    _cache.clear()


def _validate_svg_body(body: str) -> str:
    """Reject SVG bodies that contain potentially dangerous content."""
    if _DANGEROUS_SVG_PATTERN.search(body):
        raise ValueError("SVG body contains potentially dangerous content")
    return body


def _parse(path: Path) -> ET.Element:
    try:
        # Comments and processing instructions are dropped by the parser.
        root = ET.fromstring(path.read_text())  # noqa: S314  # nosec B314  # the file is the host's own
    except ET.ParseError as error:
        raise OwnSvgError(str(error)) from error
    if root.tag != f"{{{SVG_NS}}}svg":
        raise OwnSvgError(f"the root element is {root.tag!r}, not an svg element")
    return root


def _number(text: str) -> float | None:
    match = _SIZE_PATTERN.match(text)
    return float(match.group(1)) if match else None


def _view_box(root: ET.Element) -> tuple[float, float, float, float]:
    """The root's viewBox, else its numeric width and height from the origin."""
    raw = root.get("viewBox")
    if raw is not None:
        parts = raw.replace(",", " ").split()
        try:
            left, top, width, height = (float(part) for part in parts)
        except ValueError:
            raise OwnSvgError(f"the viewBox {raw!r} is not four numbers") from None
        if width <= 0 or height <= 0:
            raise OwnSvgError(f"the viewBox {raw!r} has no area")
        return left, top, width, height
    own_width = _number(root.get("width", ""))
    own_height = _number(root.get("height", ""))
    if own_width is None or own_height is None or own_width <= 0 or own_height <= 0:
        raise OwnSvgError(
            "the file gives no size: add a viewBox, or a numeric width and height"
        )
    return 0.0, 0.0, own_width, own_height


def _serialise(child: ET.Element) -> str:
    """The element as markup with svg elements unprefixed and no xmlns declaration."""
    prefix = f"{{{SVG_NS}}}"
    for element in child.iter():
        if isinstance(element.tag, str) and element.tag.startswith(prefix):
            element.tag = element.tag[len(prefix) :]
    return ET.tostring(child, encoding="unicode")


def _read(path: Path) -> IconEntry:
    root = _parse(path)
    left, top, width, height = _view_box(root)
    body = "".join(_serialise(child) for child in root)
    return {
        "body": _validate_svg_body(body),
        "left": left,
        "top": top,
        "width": width,
        "height": height,
    }


def _is_stale(loaded: _Loaded) -> bool:
    try:
        return loaded.path.stat().st_mtime_ns != loaded.mtime_ns
    except OSError:
        return True


def load_own_svg(value: str | Path) -> IconEntry:
    """The icon entry for a host's SVG file, read once per value.

    With `settings.DEBUG` a file whose modification time has changed is read again.
    """
    cached = _cache.get(value)
    if cached is not None and not (settings.DEBUG and _is_stale(cached)):
        return cached.entry
    path = find_host_file(value)
    loaded = _Loaded(_read(path), path, path.stat().st_mtime_ns)
    _cache[value] = loaded
    return loaded.entry

"""A host's own SVG files, read into the same entry shape as an icon-set glyph."""

from __future__ import annotations

import hashlib
import math
import re
import xml.etree.ElementTree as ET  # nosec B405  # the files are the host's own
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

from freedom_ls.icons.loader import IconEntry, find_host_file

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"

_DANGEROUS_SVG_PATTERN = re.compile(
    r"<script|<foreignObject|(?<![\w-])on[a-z]+\s*=", re.IGNORECASE
)
_NUMBER = r"-?\d+(?:\.\d+)?"
_SIZE_PATTERN = re.compile(rf"^\s*({_NUMBER})(?:px)?\s*$")

# Serialises the xlink namespace as `xlink:` so `xlink:href` survives in inline markup.
ET.register_namespace("xlink", XLINK_NS)

_ALLOWED_ELEMENTS = frozenset(
    {
        "g",
        "path",
        "circle",
        "ellipse",
        "line",
        "polyline",
        "polygon",
        "rect",
        "defs",
        "linearGradient",
        "radialGradient",
        "stop",
        "clipPath",
        "mask",
        "use",
    }
)
_DROPPED_ELEMENTS = frozenset({"title", "desc", "metadata"})
_CARRIED_ROOT_ATTRIBUTES = frozenset(
    {"fill", "stroke", "fill-rule", "clip-rule", "opacity"}
)
_EVENT_HANDLER_PATTERN = re.compile(r"^on[a-z]+$", re.IGNORECASE)
_ID_REFERENCE_PATTERN = re.compile(
    r"""url\(\s*(['"]?)\s*#([^)'"\s]*)\s*\1\s*\)""", re.IGNORECASE
)
_XLINK_DECLARATION_PATTERN = re.compile(r' xmlns:xlink="[^"]*"')


class OwnSvgError(ValueError):
    """A host SVG file that cannot be turned into an icon.

    `code` names the fault where a caller needs to tell it from the others.
    """

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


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
        raise OwnSvgError(
            "SVG body contains potentially dangerous content", code="unsafe_body"
        )
    return body


def _parse(path: Path) -> tuple[str, ET.Element]:
    try:
        text = path.read_text()
    except UnicodeDecodeError as error:
        raise OwnSvgError(f"the file is not valid text: {error}") from error
    except OSError as error:
        raise OwnSvgError(f"the file cannot be read: {error}") from error
    # Declarations are refused before parsing so that no entity is ever expanded.
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise OwnSvgError(
            "DOCTYPE and ENTITY declarations are not allowed", code="declaration"
        )
    try:
        # Comments and processing instructions are dropped by the parser.
        root = ET.fromstring(text)  # noqa: S314  # nosec B314  # declarations were refused above
    except ET.ParseError as error:
        raise OwnSvgError(str(error)) from error
    if root.tag == "svg":
        raise OwnSvgError(
            f'the svg element has no xmlns="{SVG_NS}" attribute',
            code="missing_namespace",
        )
    if root.tag != f"{{{SVG_NS}}}svg":
        raise OwnSvgError(
            f"the root element is {root.tag!r}, not an svg element",
            code="not_svg_root",
        )
    return text, root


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
        if not all(math.isfinite(part) for part in (left, top, width, height)):
            raise OwnSvgError(
                f"the viewBox {raw!r} is not four finite numbers",
                code="view_box_not_finite",
            )
        if width <= 0 or height <= 0:
            raise OwnSvgError(f"the viewBox {raw!r} has no area")
        return left, top, width, height
    own_width = _number(root.get("width", ""))
    own_height = _number(root.get("height", ""))
    if own_width is None or own_height is None or own_width <= 0 or own_height <= 0:
        raise OwnSvgError(
            "the file gives no size: add a viewBox, or a numeric width and height",
            code="no_size",
        )
    return 0.0, 0.0, own_width, own_height


def _local_name(name: str) -> str:
    return name.rpartition("}")[2]


def _drop_unwanted(root: ET.Element) -> None:
    """Remove title, desc and metadata elements and attributes in other namespaces."""
    for parent in list(root.iter()):
        for child in list(parent):
            if child.tag in {f"{{{SVG_NS}}}{name}" for name in _DROPPED_ELEMENTS}:
                parent.remove(child)
    for element in root.iter():
        for key in list(element.attrib):
            if key.startswith("{") and key != f"{{{XLINK_NS}}}href":
                del element.attrib[key]


def _check_value(owner: str, key: str, value: str) -> None:
    lowered = value.lower()
    if "javascript:" in lowered or "data:" in lowered:
        raise OwnSvgError(f"the {key} attribute of {owner} holds a script or data URL")
    # A backslash can spell `url(` as a CSS escape, so no value may hold one.
    if (
        "\\" in value
        or "image-set(" in lowered
        or "url(" in _ID_REFERENCE_PATTERN.sub("", lowered)
    ):
        raise OwnSvgError(
            f"the {key} attribute of {owner} refers outside the file: {value!r}"
        )


def _check_attributes(element: ET.Element, owner: str) -> None:
    for key, value in element.attrib.items():
        local = _local_name(key)
        if _EVENT_HANDLER_PATTERN.match(local):
            raise OwnSvgError(f"the event handler {local!r} on {owner} is not allowed")
        if local == "href" and not value.startswith("#"):
            raise OwnSvgError(f"the href {value!r} on {owner} is not a #fragment")
        _check_value(owner, local, value)


def _check_tree(root: ET.Element) -> None:
    """Fail on any element outside the allow-list and any unsafe attribute."""
    for element in root.iter():
        if element is root:
            continue
        tag = element.tag
        if not (
            isinstance(tag, str)
            and tag.startswith(f"{{{SVG_NS}}}")
            and _local_name(tag) in _ALLOWED_ELEMENTS
        ):
            raise OwnSvgError(f"the element {_local_name(str(tag))!r} is not allowed")
        _check_attributes(element, f"<{_local_name(tag)}>")


def _wrap_children(root: ET.Element) -> ET.Element | None:
    """A group holding the root's children and its presentation attributes, if it has any."""
    carried = {
        key: value
        for key, value in root.attrib.items()
        if key in _CARRIED_ROOT_ATTRIBUTES or key.startswith("stroke-")
    }
    if not carried:
        return None
    group = ET.Element(f"{{{SVG_NS}}}g", carried)
    group.extend(list(root))
    _check_attributes(group, "the svg element")
    return group


def _prefix_references(value: str, prefix: str) -> str:
    return _ID_REFERENCE_PATTERN.sub(
        lambda match: f"url(#{prefix}{match.group(2)})", value
    )


def _rewrite_ids(container: ET.Element, prefix: str) -> None:
    """Prefix every id and each reference to one, so inlined icons never share an id."""
    for element in container.iter():
        for key, value in list(element.attrib.items()):
            if key == "id":
                element.set(key, f"{prefix}{value}")
            elif _local_name(key) == "href" and value.startswith("#"):
                element.set(key, f"#{prefix}{value[1:]}")
            else:
                element.set(key, _prefix_references(value, prefix))


def _serialise(child: ET.Element) -> str:
    """The element as markup with svg elements unprefixed and no namespace declarations."""
    prefix = f"{{{SVG_NS}}}"
    for element in child.iter():
        if isinstance(element.tag, str) and element.tag.startswith(prefix):
            element.tag = element.tag[len(prefix) :]
    markup = ET.tostring(child, encoding="unicode")
    return _XLINK_DECLARATION_PATTERN.sub("", markup)


def _read(path: Path) -> IconEntry:
    text, root = _parse(path)
    left, top, width, height = _view_box(root)
    _drop_unwanted(root)
    _check_tree(root)
    group = _wrap_children(root)
    container = group if group is not None else root
    digest = hashlib.sha256(text.encode()).hexdigest()[:8]
    _rewrite_ids(container, f"si-{digest}-")
    children = [group] if group is not None else list(root)
    body = "".join(_serialise(child) for child in children)
    body = _validate_svg_body(body)
    return {"body": body, "left": left, "top": top, "width": width, "height": height}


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

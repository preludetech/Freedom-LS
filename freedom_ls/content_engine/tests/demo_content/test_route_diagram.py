"""The quiz course's route diagram must show one chain through its stops."""

import base64
import html
import re
import urllib.parse
import xml.etree.ElementTree as ET
import zlib

import pytest

from config.settings_base import BASE_DIR

pytestmark = pytest.mark.fls_internal

ROUTE_DIAGRAM = (
    BASE_DIR
    / "demo_content"
    / "functionality_demo_end_with_quiz"
    / "images"
    / "graph1.drawio.svg"
)


def _model_root(svg_text: str) -> ET.Element:
    """The mxGraphModel embedded in the svg's `content` attribute."""
    svg = ET.fromstring(svg_text)  # noqa: S314 - repo-owned file
    content = svg.get("content")
    assert content, "the svg carries no embedded draw.io model"
    mxfile = ET.fromstring(html.unescape(content))  # noqa: S314 - repo-owned file
    diagram = mxfile.find("diagram")
    assert diagram is not None
    model = diagram.find("mxGraphModel")
    if model is not None:
        return model
    packed = base64.b64decode((diagram.text or "").strip())
    xml = urllib.parse.unquote(zlib.decompress(packed, -15).decode())
    return ET.fromstring(xml)  # noqa: S314 - repo-owned file


def _label(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(value))).strip()


def test_route_diagram_edges_form_one_chain_from_depot_through_three_stops() -> None:
    """The diagram used to leave Stop 1 a dead end instead of a single route."""
    model = _model_root(ROUTE_DIAGRAM.read_text())
    cells = model.findall("./root/mxCell")
    labels = {
        c.get("id"): _label(c.get("value", "")) for c in cells if c.get("vertex") == "1"
    }
    edges = [c for c in cells if c.get("edge") == "1"]

    legs = [(labels[e.get("source")], labels[e.get("target")]) for e in edges]

    assert legs == [("Depot", "Stop 1"), ("Stop 1", "Stop 2"), ("Stop 2", "Stop 3")]
    assert all(_label(e.get("value", "")).endswith("min") for e in edges)

#!/usr/bin/env python3
"""Drawing primitives for low-fidelity page mockups, written as an uncompressed draw.io file.

A build script imports this module by path, draws one mockup with a `Mockup`, saves it as
`<name>.drawio`, and exports it with the drawio CLI (see `skills/mockups/SKILL.md`):

    import sys; sys.path.insert(0, "<sdd plugin>/scripts")
    from drawio_mockup import Mockup

    m = Mockup("Educator attempt review")
    m.rect(0, 0, 1280, 64, fill="#2B6CB0", stroke=None)
    m.text(24, 0, 300, 64, "Site title", size=20, bold=True, color="#FFFFFF")
    m.highlight(40, 200, 120, 32, 1)          # orange outline and marker 1 on a new element
    m.note(1340, 200, 320, 1, "Award mark", "Shown on a question marked incorrect.")
    m.save("/abs/path/.sdd-work/mockups/mockup_1.drawio")

Coordinates are absolute pixels, origin top left. Every method returns the cell id it drew (or
the bottom edge, where it says so). The module knows nothing about any project's look: colours
for the page come from the build script, which takes them from the project's shell file. Only the
mockup furniture (markers, notes, frames, the title block) has fixed colours, so every mockup
reads the same way.

Stdlib only.
"""

from __future__ import annotations

import html
import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

NEW = "#F59E0B"  # orange: new or changed by the spec
NEW_TINT = "#FFF7E6"
MISMATCH = "#D23319"  # red: the spec assumes something the code does not have
MISMATCH_TINT = "#FFF1EE"
FURNITURE_TEXT = "#1A2332"
FURNITURE_MUTED = "#4A5568"
FRAME_STROKE = "#9CA3AF"
FONT = "Helvetica"


def text_width(label: str, size: float, bold: bool = False) -> float:
    """Approximate rendered width of one line of text, for sizing badges and buttons."""
    factor = 0.55 if bold else 0.5
    return len(label) * size * factor


@dataclass
class _Cell:
    """One mxCell: its attributes, plus the geometry of a vertex or the end points of an edge."""

    attrs: dict[str, str]
    geometry: dict[str, str] = field(default_factory=dict)
    points: list[dict[str, str]] = field(default_factory=list)


class Mockup:
    def __init__(self, name: str) -> None:
        self.name = name
        self._cells: list[_Cell] = []
        self._next = 2

    # ------------------------------------------------------------------ core

    def _id(self) -> str:
        self._next += 1
        return f"m{self._next}"

    def _vertex(
        self, x: float, y: float, w: float, h: float, style: str, value: str = ""
    ) -> str:
        cid = self._id()
        self._cells.append(
            _Cell(
                attrs={"id": cid, "value": value, "style": style, "vertex": "1"},
                geometry={
                    "x": f"{x:g}",
                    "y": f"{y:g}",
                    "width": f"{w:g}",
                    "height": f"{h:g}",
                },
            )
        )
        return cid

    @staticmethod
    def _label(text: str, bold: bool = False, italic: bool = False) -> str:
        body = html.escape(text).replace("\n", "<br>")
        if bold:
            body = f"<b>{body}</b>"
        if italic:
            body = f"<i>{body}</i>"
        return body

    # ------------------------------------------------------------ primitives

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill: str | None = "#FFFFFF",
        stroke: str | None = "#D1D5DB",
        radius: int = 0,
        stroke_width: float = 1,
        dashed: bool = False,
        opacity: int | None = None,
    ) -> str:
        """A box. `radius` is in pixels; `opacity` is 0-100 for the fill and stroke."""
        style = [
            f"rounded={1 if radius else 0}",
            "absoluteArcSize=1",
            f"arcSize={radius * 2}",
            f"fillColor={fill or 'none'}",
            f"strokeColor={stroke or 'none'}",
            f"strokeWidth={stroke_width}",
            "html=1",
        ]
        if dashed:
            style.append("dashed=1")
        if opacity is not None:
            style.append(f"opacity={opacity}")
        return self._vertex(x, y, w, h, ";".join(style) + ";")

    def text(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        label: str,
        size: float = 14,
        color: str = "#1A2332",
        bold: bool = False,
        italic: bool = False,
        align: str = "left",
        valign: str = "middle",
        mono: bool = False,
        fill: str | None = None,
    ) -> str:
        """Text in a box that wraps at width `w`. Newlines in `label` break lines."""
        style = (
            f"text;html=1;whiteSpace=wrap;overflow=hidden;fontFamily={'Courier New' if mono else FONT};"
            f"fontSize={size:g};fontColor={color};align={align};verticalAlign={valign};"
            f"spacing=0;fillColor={fill or 'none'};strokeColor=none;"
        )
        return self._vertex(x, y, w, h, style, self._label(label, bold, italic))

    def text_bars(
        self,
        x: float,
        y: float,
        w: float,
        lines: int = 3,
        height: float = 8,
        gap: float = 8,
        color: str = "#E5E7EB",
    ) -> float:
        """Grey bars that stand for body text the mockup does not need to spell out.

        Returns the bottom edge.
        """
        for i in range(lines):
            line_w = w if i < lines - 1 else w * 0.6
            self.rect(
                x,
                y + i * (height + gap),
                line_w,
                height,
                fill=color,
                stroke=None,
                radius=4,
            )
        return y + lines * (height + gap) - gap

    def button(
        self,
        x: float,
        y: float,
        label: str,
        fill: str = "#FFFFFF",
        color: str = "#1A2332",
        stroke: str | None = "#D1D5DB",
        size: float = 13,
        height: float = 32,
        width: float | None = None,
        radius: int = 6,
    ) -> float:
        """A button sized to its label. Returns its width."""
        w = width or text_width(label, size, bold=True) + 28
        self.rect(x, y, w, height, fill=fill, stroke=stroke, radius=radius)
        self.text(
            x, y, w, height, label, size=size, color=color, bold=True, align="center"
        )
        return w

    def badge(
        self,
        x: float,
        y: float,
        label: str,
        fill: str,
        color: str,
        size: float = 11,
        height: float = 20,
    ) -> float:
        """A pill-shaped status badge. Returns its width."""
        w = text_width(label, size, bold=True) + 16
        self.rect(x, y, w, height, fill=fill, stroke=None, radius=8)
        self.text(
            x, y, w, height, label, size=size, color=color, bold=True, align="center"
        )
        return w

    def field(
        self,
        x: float,
        y: float,
        w: float,
        h: float = 36,
        value: str = "",
        placeholder: str = "",
        stroke: str = "#6B7280",
    ) -> str:
        """A text input showing a typed `value`, or a muted `placeholder`."""
        cid = self.rect(x, y, w, h, fill="#FFFFFF", stroke=stroke, radius=6)
        if value:
            self.text(x + 10, y, w - 20, h, value, size=13)
        elif placeholder:
            self.text(x + 10, y, w - 20, h, placeholder, size=13, color="#9CA3AF")
        return cid

    def circle(
        self,
        x: float,
        y: float,
        d: float,
        fill: str,
        stroke: str | None = None,
        label: str = "",
        color: str = "#FFFFFF",
        size: float = 11,
    ) -> str:
        """A circle with an optional centred glyph: an icon, an avatar, a radio button."""
        style = (
            f"ellipse;html=1;fillColor={fill};strokeColor={stroke or 'none'};fontColor={color};"
            f"fontSize={size:g};fontStyle=1;fontFamily={FONT};align=center;verticalAlign=middle;"
        )
        return self._vertex(x, y, d, d, style, self._label(label))

    def table(
        self,
        x: float,
        y: float,
        widths: list[float],
        header: list[str],
        rows: list[list[str]],
        row_h: float = 40,
        header_fill: str = "#F3F4F6",
        border: str = "#D1D5DB",
        size: float = 13,
    ) -> float:
        """A ruled data table. A cell starting with "~" is drawn muted. Returns the bottom edge.

        Draw a badge or button inside a cell afterwards, at
        `x + sum(widths[:col]) + 12, y + row_h * (row + 1) + ...`.
        """
        total = sum(widths)
        self.rect(x, y, total, row_h, fill=header_fill, stroke=None)
        cx = x
        for w, label in zip(widths, header, strict=True):
            self.text(
                cx + 12,
                y,
                w - 24,
                row_h,
                label,
                size=size - 1,
                color="#4A5568",
                bold=True,
            )
            cx += w
        for r, row in enumerate(rows):
            ry = y + row_h * (r + 1)
            self.rect(x, ry, total, 1, fill=border, stroke=None)
            cx = x
            for w, cell in zip(widths, row, strict=True):
                muted = cell.startswith("~")
                self.text(
                    cx + 12,
                    ry,
                    w - 24,
                    row_h,
                    cell.lstrip("~"),
                    size=size,
                    color="#4A5568" if muted else "#1A2332",
                )
                cx += w
        bottom = y + row_h * (len(rows) + 1)
        self.rect(x, y, total, bottom - y, fill=None, stroke=border, radius=6)
        return bottom

    def arrow(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: str = NEW,
        dashed: bool = True,
        width: float = 2,
    ) -> str:
        """A straight connector from (x1, y1) to (x2, y2) with an arrowhead at the end."""
        cid = self._id()
        style = (
            f"endArrow=block;endFill=1;html=1;strokeColor={color};strokeWidth={width};"
            f"dashed={1 if dashed else 0};rounded=0;"
        )
        self._cells.append(
            _Cell(
                attrs={"id": cid, "value": "", "style": style, "edge": "1"},
                points=[
                    {"x": f"{x1:g}", "y": f"{y1:g}", "as": "sourcePoint"},
                    {"x": f"{x2:g}", "y": f"{y2:g}", "as": "targetPoint"},
                ],
            )
        )
        return cid

    # ------------------------------------------------------ mockup furniture

    def marker(self, n: int | str, x: float, y: float, kind: str = "new") -> str:
        """A numbered circle (24px) tying an element to its note. `kind` is new or mismatch."""
        fill = NEW if kind == "new" else MISMATCH
        return self.circle(x, y, 24, fill=fill, stroke="#FFFFFF", label=str(n), size=12)

    def highlight(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        n: int | str | None = None,
        kind: str = "new",
        pad: float = 4,
    ) -> str:
        """Outline an element as new (orange) or a spec mismatch (red), marker at its top right."""
        color = NEW if kind == "new" else MISMATCH
        cid = self.rect(
            x - pad,
            y - pad,
            w + 2 * pad,
            h + 2 * pad,
            fill=None,
            stroke=color,
            radius=6,
            stroke_width=2,
        )
        if n is not None:
            self.marker(n, x + w + pad - 12, y - pad - 12, kind)
        return cid

    def note(
        self,
        x: float,
        y: float,
        w: float,
        n: int | str | None,
        title: str,
        body: str,
        kind: str = "new",
    ) -> float:
        """A note in the notes column: marker, bold title, body. Returns the bottom edge.

        Write `body` for a person reading the mockup: what it is, when it shows, its exact
        wording. Leave template names, classes and flags out.
        """
        color, tint = (NEW, NEW_TINT) if kind == "new" else (MISMATCH, MISMATCH_TINT)
        chars_per_line = max(1, int((w - 56) / (13 * 0.47)))
        body_lines = sum(
            math.ceil(max(1, len(p)) / chars_per_line) for p in body.split("\n")
        )
        title_lines = math.ceil(
            max(1, len(title)) / max(1, int((w - 56) / (14 * 0.52)))
        )
        h = 24 + title_lines * 20 + body_lines * 18 + 6
        self.rect(x, y, w, h, fill=tint, stroke=color, radius=8)
        if n is not None:
            self.marker(n, x + 12, y + 12, kind)
        self.text(
            x + 44,
            y + 12,
            w - 56,
            title_lines * 20,
            title,
            size=14,
            bold=True,
            color=FURNITURE_TEXT,
            valign="top",
        )
        self.text(
            x + 44,
            y + 14 + title_lines * 20,
            w - 56,
            body_lines * 18 + 4,
            body,
            size=13,
            color=FURNITURE_TEXT,
            valign="top",
        )
        return y + h

    def frame(self, x: float, y: float, w: float, h: float, label: str) -> str:
        """A labelled dashed frame around one state when a mockup shows several side by side."""
        self.text(x, y - 30, w, 24, label, size=16, bold=True, color=FURNITURE_TEXT)
        return self.rect(
            x, y, w, h, fill=None, stroke=FRAME_STROKE, dashed=True, radius=4
        )

    def scrim(self, x: float, y: float, w: float, h: float, opacity: int = 45) -> str:
        """Darken the page behind a dialog or a sheet."""
        return self.rect(x, y, w, h, fill="#111827", stroke=None, opacity=opacity)

    def title_block(
        self,
        x: float,
        y: float,
        w: float,
        title: str,
        rows: list[tuple[str, str]],
        set_label: str,
    ) -> float:
        """The block that opens every mockup: what it is, who sees it, how to reach it.

        `rows` are (label, text) pairs, such as ("Who sees it", "A mark moderator").
        Draws the legend beneath. Returns the bottom edge.
        """
        self.text(x, y, w, 20, set_label, size=13, color=FURNITURE_MUTED, bold=True)
        self.text(x, y + 22, w, 36, title, size=26, bold=True, color=FURNITURE_TEXT)
        cy = y + 68
        for label, value in rows:
            lines = math.ceil(max(1, len(value)) / max(1, int((w - 180) / (14 * 0.5))))
            self.text(
                x,
                cy,
                170,
                20,
                label,
                size=14,
                bold=True,
                color=FURNITURE_MUTED,
                valign="top",
            )
            self.text(
                x + 180,
                cy,
                w - 180,
                lines * 20,
                value,
                size=14,
                color=FURNITURE_TEXT,
                valign="top",
            )
            cy += lines * 20 + 6
        return self.legend(x, cy + 8)

    def legend(self, x: float, y: float) -> float:
        """Grey = exists today, orange = new or changed, red = spec mismatch. Returns the bottom."""
        items = [
            ("#E5E7EB", "#9CA3AF", "Grey and plain: the page as it is today"),
            (NEW_TINT, NEW, "Orange outline and number: new or changed by this spec"),
            (
                MISMATCH_TINT,
                MISMATCH,
                "Red: the spec assumes something the page does not have",
            ),
        ]
        cx = x
        for fill, stroke, label in items:
            self.rect(
                cx, y + 2, 18, 18, fill=fill, stroke=stroke, radius=4, stroke_width=2
            )
            lw = text_width(label, 13) + 8
            self.text(cx + 26, y, lw, 22, label, size=13, color=FURNITURE_TEXT)
            cx += 26 + lw + 24
        return y + 22

    # ------------------------------------------------------------------ save

    def save(self, path: str | Path) -> Path:
        """Write the uncompressed `.drawio` file and return its path."""
        mxfile = ET.Element("mxfile", host="drawio_mockup.py")
        diagram = ET.SubElement(mxfile, "diagram", name=self.name, id="mockup")
        model = ET.SubElement(
            diagram,
            "mxGraphModel",
            grid="0",
            page="0",
            gridSize="10",
            guides="1",
            tooltips="1",
            connect="0",
            arrows="0",
            fold="1",
            pageScale="1",
            math="0",
            shadow="0",
        )
        root = ET.SubElement(model, "root")
        ET.SubElement(root, "mxCell", id="0")
        ET.SubElement(root, "mxCell", id="1", parent="0")
        for cell in self._cells:
            node = ET.SubElement(root, "mxCell", {**cell.attrs, "parent": "1"})
            if cell.geometry:
                ET.SubElement(node, "mxGeometry", {**cell.geometry, "as": "geometry"})
            else:
                geo = ET.SubElement(
                    node, "mxGeometry", {"relative": "1", "as": "geometry"}
                )
                for point in cell.points:
                    ET.SubElement(geo, "mxPoint", point)
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        ET.ElementTree(mxfile).write(out, encoding="utf-8", xml_declaration=False)
        return out

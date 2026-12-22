"""Every date-time on an educator page reads in the viewer's own time zone."""

from __future__ import annotations

import re
from pathlib import Path

import freedom_ls.educator_interface

APP = Path(freedom_ls.educator_interface.__file__).parent
FIXED_ZONE_TEMPLATE = re.compile(r"\|\s*display_(date)?time\b")
FIXED_ZONE_PYTHON = re.compile(r"\bdisplay_(date)?time\b|\bH:i\b")


def test_no_template_or_panel_writes_a_date_time_the_browser_cannot_rewrite() -> None:
    """Text formatted on the server stays in the server's zone, beside times the
    browser rewrote into the viewer's. <c-datetime> and {% local_time %} are rewritten."""
    offenders = [
        str(path.relative_to(APP))
        for pattern, glob in (
            (FIXED_ZONE_TEMPLATE, "templates/**/*.html"),
            (FIXED_ZONE_PYTHON, "**/*.py"),
        )
        for path in APP.glob(glob)
        if "tests" not in path.relative_to(APP).parts
        and pattern.search(path.read_text())
    ]

    assert offenders == []

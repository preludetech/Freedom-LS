"""The compiled stylesheet carries the responsive classes educator dialogs lay out with.

A class missing from `static/vendor/tailwind.output.css` silently does nothing,
so markup that starts `hidden` and relies on it to appear stays hidden at every
width.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from freedom_ls.base.theming import FREEDOM_LS_PACKAGE_DIR

pytestmark = pytest.mark.fls_internal

COMPILED_CSS: Path = FREEDOM_LS_PACKAGE_DIR.parent / "static/vendor/tailwind.output.css"


def test_the_compiled_stylesheet_shows_the_edit_deadlines_column_header_from_md_up() -> (
    None
):
    """The Edit deadlines dialog's Item / Inherited value / Current setting header
    is `hidden md:grid`. It stayed hidden at every width while the stylesheet had
    no `md:grid` rule."""
    assert COMPILED_CSS.is_file(), (
        f"{COMPILED_CSS} is missing: run `npm run tailwind_build` first."
    )

    css = COMPILED_CSS.read_text()

    assert ".md\\:grid {" in css

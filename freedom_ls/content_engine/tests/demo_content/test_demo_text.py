"""The demo courses read as real courses: no placeholder text and no tester titles.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from config.settings_base import BASE_DIR

pytestmark = pytest.mark.fls_internal

DEMO_DIR = BASE_DIR / "demo_content"

COURSE_FILES = sorted(DEMO_DIR.glob("*/course.md"))
TEXT_FILES = sorted(
    path
    for path in DEMO_DIR.rglob("*")
    if path.is_file() and path.suffix in {".md", ".yaml", ".yml", ".svg"}
)
FORM_PAGE_FILES = sorted(DEMO_DIR.glob("**/*.yaml"))

_OPTION_TEXT_RE = re.compile(r"^\s*-?\s*text:\s*['\"]?CORRECT['\"]?\s*$", re.MULTILINE)


def _relative(path: Path) -> str:
    return str(path.relative_to(DEMO_DIR))


@pytest.mark.parametrize("path", COURSE_FILES, ids=_relative)
def test_course_title_is_not_a_functionality_demo_title(path: Path) -> None:
    assert "Functionality Demo" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("path", TEXT_FILES, ids=_relative)
def test_file_has_no_placeholder_text(path: Path) -> None:
    text = path.read_text(encoding="utf-8").lower()

    assert "blah" not in text
    assert "content title" not in text


@pytest.mark.parametrize("path", FORM_PAGE_FILES, ids=_relative)
def test_form_page_has_no_option_with_the_text_correct(path: Path) -> None:
    assert _OPTION_TEXT_RE.search(path.read_text(encoding="utf-8")) is None

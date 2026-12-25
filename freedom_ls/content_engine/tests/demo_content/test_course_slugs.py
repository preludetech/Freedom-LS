"""Every shipped demo course names its slug in its front matter.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from pathlib import Path

import frontmatter
import pytest

pytestmark = pytest.mark.fls_internal

COURSE_FILES = sorted((Path(__file__).parents[4] / "demo_content").glob("*/course.md"))


def test_every_demo_course_writes_its_slug_in_front_matter() -> None:
    without_slug = [
        course_file.parent.name
        for course_file in COURSE_FILES
        if not frontmatter.load(course_file).metadata.get("slug")
    ]

    assert COURSE_FILES
    assert without_slug == []

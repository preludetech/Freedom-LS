"""Every shipped demo course names its slug in its front matter.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from pathlib import Path

import frontmatter
import pytest

pytestmark = pytest.mark.fls_internal

COURSE_FILES = sorted((Path(__file__).parents[4] / "demo_content").glob("*/course.md"))


@pytest.mark.parametrize("course_file", COURSE_FILES, ids=lambda p: p.parent.name)
def test_a_demo_course_writes_its_slug_in_front_matter(course_file: Path) -> None:
    assert frontmatter.load(course_file).metadata.get("slug")


def test_the_demo_courses_are_found() -> None:
    assert COURSE_FILES

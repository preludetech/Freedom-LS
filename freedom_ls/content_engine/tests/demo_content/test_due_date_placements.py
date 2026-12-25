"""The shipped per-placement demo course sets due dates for a shared part's children.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from __future__ import annotations

from datetime import time
from pathlib import Path

import pytest

from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    CoursePartChildDueDate,
    Topic,
)
from freedom_ls.content_engine.validate import (
    get_all_files,
    parse_single_file,
    validate_due_date_placements,
)
from freedom_ls.form_engine.models import Form

pytestmark = pytest.mark.fls_internal

PLACEMENT_COURSE_TITLE = "Shift Supervisor Essentials"
PLACEMENT_COURSE_DIR = Path("demo_content/functionality_demo_course_parts_placement")


def test_the_placement_course_directory_passes_the_placement_check_on_its_own():
    """The part it places lives in a sibling directory; the nested list is checked against
    that part all the same, and passes."""
    parsed = [
        item
        for file_path in get_all_files(PLACEMENT_COURSE_DIR)
        for item in parse_single_file(file_path)
    ]

    assert validate_due_date_placements(parsed) == []


@pytest.mark.django_db
def test_the_placement_overrides_key_ideas_and_removes_the_knowledge_check_deadline(
    site, loaded_demo_content, mock_site_context
):
    course = Course.objects.get(title=PLACEMENT_COURSE_TITLE)
    part_placement = course.items.get()
    key_ideas = Topic.objects.get(title="Key Ideas")
    knowledge_check = Form.objects.get(title="Knowledge Check")

    rows = CoursePartChildDueDate.objects.filter(part_collection_item=part_placement)

    assert rows.count() == 2
    assert {
        row.collection_item.child_id: (row.due_days_after_registration, row.no_due_date)
        for row in rows.select_related("collection_item")
    } == {key_ideas.pk: (3, False), knowledge_check.pk: (None, True)}


@pytest.mark.django_db
def test_core_concepts_part_keeps_the_dates_from_its_files(
    site, loaded_demo_content, mock_site_context
):
    part = CoursePart.objects.get(title="Core Concepts")

    key_ideas_row = part.items.get(child_id=Topic.objects.get(title="Key Ideas").pk)
    check_row = part.items.get(child_id=Form.objects.get(title="Knowledge Check").pk)

    assert (key_ideas_row.due_days_after_registration, key_ideas_row.due_time) == (
        14,
        time(17, 0),
    )
    assert check_row.due_days_after_registration == 21


@pytest.mark.django_db
def test_welcome_is_due_a_few_days_after_registration_and_has_no_fixed_date(
    site, loaded_demo_content, mock_site_context
):
    welcome = Topic.objects.get(
        title="Welcome", file_path__contains="functionality_demo_course_parts/"
    )

    placement = ContentCollectionItem.objects.get(child_id=welcome.pk)

    assert placement.due_days_after_registration == 3
    assert placement.due_date is None

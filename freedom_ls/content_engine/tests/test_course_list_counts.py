from __future__ import annotations

import pytest

from django.contrib.sites.models import Site

from freedom_ls.content_engine.course_list_counts import (
    CourseListCount,
    annotate_course_list_counts,
    course_list_counts,
    register_course_list_count,
    use_course_list_counts,
)
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CourseReferencePartFactory,
)
from freedom_ls.content_engine.models import Course

_REFERENCE_PARTS = CourseListCount(
    "Reference parts", "reference_parts", "freedom_ls.content_engine"
)


def test_a_count_whose_app_is_not_installed_is_left_out() -> None:
    absent = CourseListCount("Stub", "stubs", "not_installed.app")

    with use_course_list_counts((absent, _REFERENCE_PARTS)):
        assert course_list_counts() == [_REFERENCE_PARTS]


def test_a_relation_registered_twice_leaves_one_entry() -> None:
    with use_course_list_counts(()):
        register_course_list_count(
            "Old header", "reference_parts", app="freedom_ls.content_engine"
        )
        register_course_list_count(
            "Reference parts", "reference_parts", app="freedom_ls.content_engine"
        )

        assert course_list_counts() == [_REFERENCE_PARTS]


@pytest.mark.django_db
def test_each_course_is_annotated_with_the_count_of_its_own_rows(
    mock_site_context: Site,
) -> None:
    two, one, none = CourseFactory(), CourseFactory(), CourseFactory()
    CourseReferencePartFactory(course=two, order=0)
    CourseReferencePartFactory(course=two, order=1)
    CourseReferencePartFactory(course=one, order=0)

    with use_course_list_counts((_REFERENCE_PARTS,)):
        rows = annotate_course_list_counts(Course.objects.all())
        counts = {row.pk: getattr(row, _REFERENCE_PARTS.attr) for row in rows}

    assert counts == {two.pk: 2, one.pk: 1, none.pk: 0}


def test_leaving_the_swap_restores_the_registered_counts_after_an_error() -> None:
    before = course_list_counts()

    with pytest.raises(RuntimeError), use_course_list_counts((_REFERENCE_PARTS,)):
        raise RuntimeError

    assert course_list_counts() == before

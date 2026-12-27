"""The interest count course_interest registers for the course list."""

from __future__ import annotations

import pytest

from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.course_list_counts import annotate_course_list_counts
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course, CourseVisibility
from freedom_ls.course_interest.factories import CourseInterestFactory
from freedom_ls.tests.factories import SiteFactory


@pytest.mark.django_db
def test_course_table_interest_count_matches_interest_rows(
    mock_site_context: Site,
) -> None:
    """The annotated interest count equals the number of CourseInterest rows."""
    course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
    CourseInterestFactory(course=course, user=UserFactory())
    CourseInterestFactory(course=course, user=UserFactory())

    other_course = CourseFactory()
    CourseInterestFactory(course=other_course, user=UserFactory())

    rows = annotate_course_list_counts(Course.objects.all())

    assert {row.pk: row.interests_count for row in rows} == {
        course.pk: 2,
        other_course.pk: 1,
    }


@pytest.mark.django_db
def test_course_table_interest_count_is_site_scoped(
    mock_site_context: Site,
) -> None:
    """Interest on a course belonging to another site never leaks into the list."""
    course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
    CourseInterestFactory(course=course, user=UserFactory())

    other_site = SiteFactory(name="OtherSite")
    other_course = CourseFactory(site=other_site)
    CourseInterestFactory(
        course=other_course,
        user=UserFactory(site=other_site),
        site=other_site,
    )

    rows = annotate_course_list_counts(Course.objects.all())

    assert {row.pk: row.interests_count for row in rows} == {course.pk: 1}

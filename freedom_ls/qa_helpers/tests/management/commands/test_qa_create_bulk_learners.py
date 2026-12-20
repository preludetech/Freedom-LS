"""qa_create_bulk_learners puts its learners in an optional cohort registered on courses."""

from __future__ import annotations

import djclick as click
import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
)
from freedom_ls.organisations.utils import get_default_organisation

pytestmark = [pytest.mark.dev_tooling, pytest.mark.django_db]

COHORT_NAME = "Bulk Cohort"


@pytest.fixture
def qa_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


def _run(*args: str) -> None:
    call_command("qa_create_bulk_learners", "--site-name", "DemoDev", *args)


def test_cohort_holds_every_learner_and_is_registered_on_the_course(
    qa_site: Site,
) -> None:
    course = CourseFactory(slug="c1")

    _run("--count", "3", "--cohort-name", COHORT_NAME, "--course-slug", "c1")

    org = get_default_organisation(qa_site)
    cohort = Cohort.objects.get(name=COHORT_NAME, organisation=org)
    assert CohortMembership.objects.filter(cohort=cohort).count() == 3
    assert (
        Learner.objects.filter(cohortmembership__cohort=cohort).distinct().count() == 3
    )
    assert CohortCourseRegistration.objects.filter(
        cohort=cohort, course=course
    ).exists()


def test_second_run_adds_nobody_twice(qa_site: Site) -> None:
    CourseFactory(slug="c1")
    args = ("--count", "3", "--cohort-name", COHORT_NAME, "--course-slug", "c1")

    _run(*args)
    _run(*args)

    cohort = Cohort.objects.get(name=COHORT_NAME)
    assert Cohort.objects.filter(name=COHORT_NAME).count() == 1
    assert CohortMembership.objects.filter(cohort=cohort).count() == 3
    assert CohortCourseRegistration.objects.filter(cohort=cohort).count() == 1


def test_count_zero_only_makes_and_registers_the_cohort(qa_site: Site) -> None:
    course = CourseFactory(slug="c1")

    _run("--count", "0", "--cohort-name", COHORT_NAME, "--course-slug", "c1")

    cohort = Cohort.objects.get(name=COHORT_NAME)
    assert not CohortMembership.objects.filter(cohort=cohort).exists()
    assert CohortCourseRegistration.objects.filter(
        cohort=cohort, course=course
    ).exists()


def test_num_learners_is_an_alias_of_count(qa_site: Site) -> None:
    _run("--num-learners", "2", "--cohort-name", COHORT_NAME)

    assert CohortMembership.objects.filter(cohort__name=COHORT_NAME).count() == 2


def test_without_cohort_name_learners_have_no_cohort(qa_site: Site) -> None:
    _run("--count", "2")

    assert Learner.objects.count() == 2
    assert not CohortMembership.objects.exists()
    assert not Cohort.objects.exists()


def test_course_slug_without_cohort_name_is_an_error(qa_site: Site) -> None:
    CourseFactory(slug="c1")

    with pytest.raises(click.ClickException):
        _run("--count", "2", "--course-slug", "c1")

    assert not Learner.objects.exists()

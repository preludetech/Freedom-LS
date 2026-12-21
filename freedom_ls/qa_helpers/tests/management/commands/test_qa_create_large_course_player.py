"""The large-course player seed: its two courses, its learner and its re-run."""

from __future__ import annotations

import pytest

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.learner_management.models import Learner, LearnerCourseRegistration
from freedom_ls.qa_helpers.tests.seed_identity import identities_that_read_as_test_data

pytestmark = [pytest.mark.fls_internal, pytest.mark.dev_tooling]

LARGE_SLUG = "warehouse-operations-programme"
SMALL_SLUG = "forklift-safety-basics"


@pytest.fixture
def seed_site(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


@pytest.mark.django_db
def test_the_large_course_holds_the_requested_parts_of_topics(seed_site: Site) -> None:
    call_command("qa_create_large_course_player", "--parts", "3", "--topics", "4")

    course = Course.objects.get(slug=LARGE_SLUG)

    assert (
        len(course.viewable_items()),
        len([c for c in course.children() if isinstance(c, CoursePart)]),
    ) == (12, 3)


@pytest.mark.django_db
def test_the_comparison_course_holds_one_part_of_five_topics(seed_site: Site) -> None:
    call_command("qa_create_large_course_player", "--parts", "3", "--topics", "4")

    course = Course.objects.get(slug=SMALL_SLUG)

    assert (
        len(course.viewable_items()),
        len([c for c in course.children() if isinstance(c, CoursePart)]),
    ) == (5, 1)


@pytest.mark.django_db
def test_the_learner_is_registered_on_both_courses_and_can_sign_in(
    seed_site: Site,
) -> None:
    call_command("qa_create_large_course_player", "--parts", "2", "--topics", "2")

    learner = User.objects.get(email="nomvula.khumalo@yourbrand.test")

    assert learner.check_password("nomvula.khumalo@yourbrand.test")
    assert set(
        LearnerCourseRegistration.objects.filter(learner__user=learner).values_list(
            "course__slug", flat=True
        )
    ) == {LARGE_SLUG, SMALL_SLUG}


@pytest.mark.django_db
def test_a_rerun_adds_no_users_learners_courses_topics_or_placements(
    seed_site: Site,
) -> None:
    call_command("qa_create_large_course_player", "--parts", "2", "--topics", "3")
    counts = (
        User.objects.count(),
        Learner.objects.count(),
        LearnerCourseRegistration.objects.count(),
        Course.objects.count(),
        CoursePart.objects.count(),
        Topic.objects.count(),
        ContentCollectionItem.objects.count(),
    )

    call_command("qa_create_large_course_player", "--parts", "2", "--topics", "3")

    assert counts == (
        User.objects.count(),
        Learner.objects.count(),
        LearnerCourseRegistration.objects.count(),
        Course.objects.count(),
        CoursePart.objects.count(),
        Topic.objects.count(),
        ContentCollectionItem.objects.count(),
    )


@pytest.mark.django_db
def test_nothing_the_seed_built_reads_as_test_data(seed_site: Site) -> None:
    call_command("qa_create_large_course_player", "--parts", "2", "--topics", "2")

    assert (
        identities_that_read_as_test_data(
            User.objects.all(),
            courses=Course.objects.all(),
            topics=Topic.objects.all(),
        )
        == []
    )

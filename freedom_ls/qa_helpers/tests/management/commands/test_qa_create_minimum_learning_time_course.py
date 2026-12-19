"""The minimum learning time QA course builds every minimum the feature reads."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.models import Course, CoursePart, Topic
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_management.models import LearnerCourseRegistration
from freedom_ls.learner_progress.learning_time import (
    part_minimum_seconds,
    quiz_minimum_seconds,
    topic_minimum_seconds,
)
from freedom_ls.learner_progress.models import CourseFormAttempt, TopicProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.qa_helpers import seeded_courses as seeded
from freedom_ls.qa_helpers.management.commands import (
    qa_create_minimum_learning_time_course as seeder,
)

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def qa_site(mock_site_context) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    OrganisationFactory(slug="demodev")
    UserFactory(email=seeder.LEARNER_EMAIL)
    return site


def test_seeds_every_minimum_learning_time_case_and_reruns_cleanly(qa_site):
    call_command("qa_create_minimum_learning_time_course")
    call_command("qa_create_minimum_learning_time_course")

    course = Course.objects.get(slug=seeded.SAFE_LIFTING_SLUG)
    read = Topic.objects.get(slug=seeded.SAFE_LIFTING_READ_SLUG)
    estimated = Topic.objects.get(slug=seeded.SAFE_LIFTING_ESTIMATED_SLUG)
    total_part = CoursePart.objects.get(slug=seeded.SAFE_LIFTING_TOTAL_PART_SLUG)
    quiz_part = CoursePart.objects.get(slug=seeded.SAFE_LIFTING_QUIZ_PART_SLUG)

    assert (
        topic_minimum_seconds(Topic.objects.get(slug=seeded.SAFE_LIFTING_EXPLICIT_SLUG))
        == 60
    )
    assert topic_minimum_seconds(estimated) == estimated.estimated_learning_seconds > 60
    assert topic_minimum_seconds(read) is None
    assert part_minimum_seconds(course, total_part) == 120
    assert (
        part_minimum_seconds(course, quiz_part) == read.estimated_learning_seconds > 0
    )
    assert (
        quiz_minimum_seconds(Form.objects.get(slug=seeded.SAFE_LIFTING_QUIZ_SLUG))
        == 240
    )
    assert [type(item).__name__ for item in course.viewable_items()] == [
        "Topic",
        "Topic",
        "Topic",
        "Topic",
        "Topic",
        "Form",
    ]
    assert (
        LearnerCourseRegistration.objects.filter(
            course=course, learner__user__email=seeder.LEARNER_EMAIL
        ).count()
        == 1
    )


def test_record_learning_time_sets_each_topic_without_completing_it(
    qa_site, django_capture_on_commit_callbacks
):
    # Registering mints the learner's record on commit.
    with django_capture_on_commit_callbacks(execute=True):
        call_command("qa_create_minimum_learning_time_course")
    call_command("qa_create_minimum_learning_time_course", "--record-learning-time")
    call_command("qa_create_minimum_learning_time_course", "--record-learning-time")

    rows = TopicProgress.objects.filter(
        course_progress__course__slug=seeded.SAFE_LIFTING_SLUG
    )
    assert {row.topic.slug: row.learning_seconds for row in rows} == (
        seeder.LEARNING_SECONDS
    )
    assert not rows.filter(complete_time__isnull=False).exists()
    assert not CourseFormAttempt.objects.filter(
        course_progress__course__slug=seeded.SAFE_LIFTING_SLUG
    ).exists()

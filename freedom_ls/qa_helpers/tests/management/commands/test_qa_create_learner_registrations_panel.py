"""The Courses-tab seed gives one learner a row of each kind that carries registration actions."""

from __future__ import annotations

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command
from django.test import override_settings

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.deadlines.models import CoursePause
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands.qa_create_learner_registrations_panel import (
    ACTIVE_COURSE_SLUG,
    COHORT_COURSE_SLUG,
    DEFAULT_EMAIL,
    INACTIVE_COURSE_SLUG,
    NO_RECORD_COURSE_SLUG,
    PAUSED_COURSE_SLUG,
)

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]

SLUGS = (
    ACTIVE_COURSE_SLUG,
    INACTIVE_COURSE_SLUG,
    COHORT_COURSE_SLUG,
    PAUSED_COURSE_SLUG,
    NO_RECORD_COURSE_SLUG,
)


def _seed(site: Site) -> None:
    for slug in SLUGS:
        CourseFactory(slug=slug, site=site)
    with override_settings(FORCE_SITE_NAME=site.name):
        call_command("qa_create_learner_registrations_panel")


def _individual(slug: str) -> LearnerCourseRegistration:
    return LearnerCourseRegistration._base_manager.get(
        learner__user__email=DEFAULT_EMAIL, course__slug=slug
    )


def test_the_learner_has_an_active_and_an_inactive_individual_registration_with_records(
    mock_site_context: Site,
) -> None:
    _seed(mock_site_context)

    active = _individual(ACTIVE_COURSE_SLUG)
    inactive = _individual(INACTIVE_COURSE_SLUG)

    assert (active.is_active, inactive.is_active) == (True, False)
    assert CourseProgress._base_manager.filter(learner_registration=active).exists()
    assert CourseProgress._base_manager.filter(learner_registration=inactive).exists()


def test_an_inactive_registration_has_no_record_and_a_paused_run_has_an_open_pause(
    mock_site_context: Site,
) -> None:
    _seed(mock_site_context)

    no_record = _individual(NO_RECORD_COURSE_SLUG)
    paused = _individual(PAUSED_COURSE_SLUG)

    assert no_record.is_active is False
    assert not CourseProgress._base_manager.filter(
        learner_registration=no_record
    ).exists()
    assert CoursePause._base_manager.filter(
        course_progress__learner_registration=paused, ended_at__isnull=True
    ).exists()


def test_the_learner_reaches_a_course_through_a_cohort(
    mock_site_context: Site,
) -> None:
    _seed(mock_site_context)

    registration = CohortCourseRegistration._base_manager.get(
        course__slug=COHORT_COURSE_SLUG
    )

    assert registration.cohort.cohortmembership_set.filter(
        learner__user__email=DEFAULT_EMAIL
    ).exists()


def test_running_the_seed_twice_keeps_one_open_pause_and_one_registration_per_course(
    mock_site_context: Site,
) -> None:
    _seed(mock_site_context)
    with override_settings(FORCE_SITE_NAME=mock_site_context.name):
        call_command("qa_create_learner_registrations_panel")

    assert (
        CoursePause._base_manager.filter(
            course_progress__learner_registration__learner__user__email=DEFAULT_EMAIL
        ).count()
        == 1
    )
    assert (
        LearnerCourseRegistration._base_manager.filter(
            learner__user__email=DEFAULT_EMAIL
        ).count()
        == 4
    )


def test_every_registration_belongs_to_one_learner_in_the_default_organisation(
    mock_site_context: Site,
) -> None:
    """The individual registrations used to go to a second learner of the same user in another organisation."""
    _seed(mock_site_context)
    with override_settings(FORCE_SITE_NAME=mock_site_context.name):
        call_command("qa_create_learner_registrations_panel")

    learners = Learner._base_manager.filter(user__email=DEFAULT_EMAIL)

    assert [learner.organisation for learner in learners] == [
        get_default_organisation(mock_site_context)
    ]
    assert (
        LearnerCourseRegistration._base_manager.filter(
            learner__user__email=DEFAULT_EMAIL, learner=learners.get()
        ).count()
        == 4
    )

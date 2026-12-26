"""The manual deadline seed builds its course, cohort and learners with realistic names, and a
re-run returns them to the same state."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.factories import (
    CohortDeadlineOverrideFactory,
    CoursePauseFactory,
    DeadlineExtensionFactory,
)
from freedom_ls.deadlines.models import (
    CohortDeadlineOverride,
    CoursePause,
    DeadlineExtension,
    LearnerDeadlineOverride,
)
from freedom_ls.learner_management.models import Cohort, CohortCourseRegistration
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.qa_helpers.management.commands.qa_create_manual_deadline_changes import (
    COHORT_NAME,
    DANIEL,
    ITEM_DUE_DAYS,
    LEARNERS,
    LINDIWE,
    MARCO,
    NAOMI,
    TIME_LIMIT_DAYS,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)

pytestmark = pytest.mark.dev_tooling

COMMAND = "qa_create_manual_deadline_changes"


@pytest.fixture
def qa_site(mock_site_context, settings) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    settings.SITE_ID = site.pk
    return site


def _record(email: str) -> CourseProgress:
    return CourseProgress._base_manager.get(learner__user__email=email)


@pytest.mark.django_db
def test_seed_builds_course_deadlines_and_learners(qa_site):
    call_command(COMMAND)

    course = Course._base_manager.get(slug="route-driver-certificate")
    items = course.viewable_collection_items()
    assert course.time_limit_days == TIME_LIMIT_DAYS
    assert tuple(i.due_days_after_registration for i in items) == ITEM_DUE_DAYS
    assert CourseProgress._base_manager.filter(course=course).count() == len(LEARNERS)
    assert (
        TopicProgress._base_manager.filter(
            course_progress=_record(DANIEL.email), complete_time__isnull=False
        ).count()
        == 2
    )
    assert _record(NAOMI.email).completed_time is not None
    registration = CohortCourseRegistration._base_manager.get(cohort__name=COHORT_NAME)
    assert registration.registered_at == _record(LINDIWE.email).created_at
    assert LearnerDeadlineOverride._base_manager.get().course_progress == _record(
        MARCO.email
    )
    users = User._base_manager.filter(email__endswith="@yourbrand.test")
    assert identities_that_read_as_test_data(users, Cohort._base_manager.all()) == []


@pytest.mark.django_db
def test_rerun_clears_what_a_manual_run_changed(qa_site):
    call_command(COMMAND)
    record = _record(DANIEL.email)
    DeadlineExtensionFactory(course_progress=record)
    CoursePauseFactory(course_progress=record)
    CohortDeadlineOverrideFactory(
        cohort_registration=CohortCourseRegistration._base_manager.get(
            cohort__name=COHORT_NAME
        )
    )

    call_command(COMMAND)

    assert not DeadlineExtension._base_manager.exists()
    assert not CoursePause._base_manager.exists()
    assert not CohortDeadlineOverride._base_manager.exists()
    assert CourseProgress._base_manager.count() == len(LEARNERS)
    assert Course._base_manager.count() == 1

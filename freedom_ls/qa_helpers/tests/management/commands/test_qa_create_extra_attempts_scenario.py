"""The extra attempts scenario command rebuilds its course, cohort and learners
on every run and leaves each learner at the standing its table names."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.utils import timezone

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.panels.common.registration_actions import (
    CHANGE_LEARNER_REGISTRATION,
)
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_management.capabilities import can
from freedom_ls.learner_management.models import (
    Learner,
    LearnerCourseRegistration,
    RunStartReason,
)
from freedom_ls.learner_management.queries import VIEW_LEARNER
from freedom_ls.learner_progress.attempts import AttemptDecision, attempt_standing
from freedom_ls.learner_progress.models import ExtraAttemptEntry
from freedom_ls.learner_progress.queries import course_progress_for
from freedom_ls.organisations.utils import get_default_organisation

pytestmark = pytest.mark.dev_tooling

COMMAND = "qa_create_extra_attempts_scenario"
EMAILS = (
    "extra-spent@example.com",
    "extra-waiting@example.com",
    "extra-passed@example.com",
    "extra-given@example.com",
    "extra-restarted@example.com",
    "extra-staff@example.com",
    "extra-viewer@example.com",
)


@pytest.fixture
def qa_site(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(email="demodev@email.com", superuser=True)
    return site


def _standings(email: str) -> dict[str, AttemptDecision]:
    course = Course.objects.get(title="Extra attempts QA course")
    record = course_progress_for(User.objects.get(email=email), course)
    assert record is not None
    now = timezone.now()
    standings = {}
    for item in course.viewable_collection_items():
        assert isinstance(item.child, Form)
        standings[item.child.title] = attempt_standing(record, item, now).decision
    return standings


@pytest.mark.django_db
def test_the_course_holds_four_quizzes_with_an_80_percent_pass_mark(
    qa_site: Site,
) -> None:
    call_command(COMMAND)

    course = Course.objects.get(title="Extra attempts QA course")
    quizzes = {
        item.child.title: (
            item.child.max_attempts,
            item.child.retry_wait_minutes,
            item.child.quiz_pass_percentage,
        )
        for item in course.viewable_collection_items()
        if isinstance(item.child, Form)
    }
    assert quizzes == {
        "Capped quiz": (2, [], 80),
        "Capped quiz with wait": (3, [60], 80),
        "Wait-only quiz": (0, [60], 80),
        "Second capped quiz": (2, [], 80),
    }


@pytest.mark.django_db
def test_a_rerun_leaves_one_of_each_user_and_course(qa_site: Site) -> None:
    call_command(COMMAND)
    call_command(COMMAND)

    assert User.objects.filter(email__in=EMAILS).count() == len(EMAILS)
    assert Course.objects.filter(title="Extra attempts QA course").count() == 1


@pytest.mark.django_db
def test_the_learners_hold_the_standings_the_scenario_names(qa_site: Site) -> None:
    call_command(COMMAND)

    spent = _standings("extra-spent@example.com")["Capped quiz"]
    assert (spent.used, spent.max_attempts) == (2, 2)
    waiting = _standings("extra-waiting@example.com")
    assert waiting["Capped quiz with wait"].used == 1
    assert waiting["Wait-only quiz"].used == 1
    passed = _standings("extra-passed@example.com")["Capped quiz"]
    assert passed.used == 1
    given = _standings("extra-given@example.com")
    assert given["Capped quiz"].used == 3
    assert given["Capped quiz"].max_attempts == 5
    assert given["Second capped quiz"].used == 1
    staff = _standings("extra-staff@example.com")["Capped quiz"]
    assert (staff.used, staff.max_attempts) == (2, 2)


@pytest.mark.django_db
def test_the_restarted_learner_holds_a_new_run_with_no_attempts_used(
    qa_site: Site,
) -> None:
    call_command(COMMAND)

    restarted = User.objects.get(email="extra-restarted@example.com")
    course = Course.objects.get(title="Extra attempts QA course")
    assert LearnerCourseRegistration.objects.filter(
        learner__user=restarted,
        course=course,
        start_reason=RunStartReason.RESTARTED,
    ).exists()
    assert _standings(restarted.email)["Capped quiz"].used == 0
    assert ExtraAttemptEntry.objects.filter(
        course_progress__learner__user=restarted
    ).exists()


@pytest.mark.django_db
def test_the_staff_learner_may_change_registrations(qa_site: Site) -> None:
    call_command(COMMAND)

    organisation = get_default_organisation(qa_site)
    staff = User.objects.get(email="extra-staff@example.com")
    assert can(staff, CHANGE_LEARNER_REGISTRATION, organisation)


@pytest.mark.django_db
def test_the_viewer_may_not_change_registrations(qa_site: Site) -> None:
    call_command(COMMAND)

    organisation = get_default_organisation(qa_site)
    viewer = User.objects.get(email="extra-viewer@example.com")
    assert not can(viewer, CHANGE_LEARNER_REGISTRATION, organisation)


@pytest.mark.django_db
def test_the_viewer_may_view_a_cohort_learner(qa_site: Site) -> None:
    """The viewer's role used to grant no learner view, so a learner's course
    page was a 404 for them."""
    call_command(COMMAND)

    viewer = User.objects.get(email="extra-viewer@example.com")
    learner = Learner.objects.get(user__email="extra-spent@example.com")
    assert can(viewer, VIEW_LEARNER, learner)

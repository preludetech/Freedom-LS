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
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.panels.common.registration_actions import (
    CHANGE_LEARNER_REGISTRATION,
)
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_management.capabilities import can
from freedom_ls.learner_management.models import (
    Cohort,
    Learner,
    LearnerCourseRegistration,
    RunStartReason,
)
from freedom_ls.learner_management.queries import VIEW_LEARNER
from freedom_ls.learner_progress.attempts import AttemptDecision, attempt_standing
from freedom_ls.learner_progress.models import ExtraAttemptEntry
from freedom_ls.learner_progress.queries import course_progress_for
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

pytestmark = pytest.mark.dev_tooling

COMMAND = "qa_create_extra_attempts_scenario"
COURSE_SLUG = "ground-school-refresher"
COHORT_NAME = "Ground school refresher cohort"
EMAILS = (
    "sam.dlamini@yourbrand.test",
    "wren.fraser@yourbrand.test",
    "pat.nkosi@yourbrand.test",
    "gail.peters@yourbrand.test",
    "rae.jacobs@yourbrand.test",
    "stan.naidoo@yourbrand.test",
    "vic.moyo@yourbrand.test",
)


@pytest.fixture
def qa_site(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(email="demodev@email.com", superuser=True)
    return site


def _standings(email: str) -> dict[str, AttemptDecision]:
    course = Course.objects.get(slug=COURSE_SLUG)
    record = course_progress_for(User.objects.get(email=email), course)
    assert record is not None
    now = timezone.now()
    standings = {}
    for item in course.viewable_collection_items():
        assert isinstance(item.child, Form)
        standings[item.child.title] = attempt_standing(record, item, now).decision
    return standings


def _assert_the_course_holds_four_quizzes(course: Course) -> None:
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
        "Navigation assessment": (2, [], 80),
        "Meteorology assessment": (3, [60], 80),
        "Air law assessment": (0, [60], 80),
        "Human performance assessment": (2, [], 80),
    }


def _assert_the_learners_hold_their_standings() -> None:
    spent = _standings("sam.dlamini@yourbrand.test")["Navigation assessment"]
    assert (spent.used, spent.max_attempts) == (2, 2)
    waiting = _standings("wren.fraser@yourbrand.test")
    assert waiting["Meteorology assessment"].used == 1
    assert waiting["Air law assessment"].used == 1
    passed = _standings("pat.nkosi@yourbrand.test")["Navigation assessment"]
    assert passed.used == 1
    given = _standings("gail.peters@yourbrand.test")
    assert given["Navigation assessment"].used == 3
    assert given["Navigation assessment"].max_attempts == 5
    assert given["Human performance assessment"].used == 1
    staff = _standings("stan.naidoo@yourbrand.test")["Navigation assessment"]
    assert (staff.used, staff.max_attempts) == (2, 2)


def _assert_the_restarted_learner_holds_a_new_run(course: Course) -> None:
    restarted = User.objects.get(email="rae.jacobs@yourbrand.test")
    assert LearnerCourseRegistration.objects.filter(
        learner__user=restarted,
        course=course,
        start_reason=RunStartReason.RESTARTED,
    ).exists()
    assert _standings(restarted.email)["Navigation assessment"].used == 0
    assert ExtraAttemptEntry.objects.filter(
        course_progress__learner__user=restarted
    ).exists()


def _assert_staff_capabilities_and_learner_organisation(site: Site) -> None:
    organisation = ensure_your_brand_organisation(site)
    staff = User.objects.get(email="stan.naidoo@yourbrand.test")
    assert can(staff, CHANGE_LEARNER_REGISTRATION, organisation)
    viewer = User.objects.get(email="vic.moyo@yourbrand.test")
    assert not can(viewer, CHANGE_LEARNER_REGISTRATION, organisation)
    # Without a learner view, a learner's course page is a 404 for the viewer.
    learner = Learner.objects.get(user__email="sam.dlamini@yourbrand.test")
    assert can(viewer, VIEW_LEARNER, learner)
    assert learner.organisation == organisation


@pytest.mark.django_db
def test_the_seed_builds_the_standings_it_names_and_a_rerun_adds_nothing(
    qa_site: Site,
) -> None:
    call_command(COMMAND)

    course = Course.objects.get(slug=COURSE_SLUG)
    _assert_the_course_holds_four_quizzes(course)
    _assert_the_learners_hold_their_standings()
    _assert_the_restarted_learner_holds_a_new_run(course)
    _assert_staff_capabilities_and_learner_organisation(qa_site)
    assert (
        identities_that_read_as_test_data(
            User.objects.filter(email__in=EMAILS),
            Cohort.objects.filter(name=COHORT_NAME),
            courses=[course],
            forms=Form.objects.filter(
                pk__in=[item.child.pk for item in course.viewable_collection_items()]
            ),
        )
        == []
    )
    counts = (Course.objects.count(), Form.objects.count(), Cohort.objects.count())
    entries = AuditLogEntry._base_manager.count()

    call_command(COMMAND)

    assert (
        Course.objects.count(),
        Form.objects.count(),
        Cohort.objects.count(),
    ) == counts
    assert AuditLogEntry._base_manager.count() == entries
    assert User.objects.filter(email__in=EMAILS).count() == len(EMAILS)
    assert Course.objects.filter(slug=COURSE_SLUG).count() == 1
    organisation = ensure_your_brand_organisation(qa_site)
    cohorts = Cohort.objects.filter(name=COHORT_NAME)
    assert [cohort.organisation for cohort in cohorts] == [organisation]

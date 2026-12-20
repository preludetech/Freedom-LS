"""The educator deadlines scenario builds its cohorts and people, strips the deadline residue a
previous QA pass left on them, and leaves other learners' rows alone."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.models import User
from freedom_ls.deadlines.factories import (
    CohortDeadlineOverrideFactory,
    CoursePauseFactory,
    DeadlineExtensionFactory,
)
from freedom_ls.deadlines.loader import get_deadline_policy
from freedom_ls.deadlines.models import (
    CohortDeadlineOverride,
    CoursePause,
    DeadlineExtension,
)
from freedom_ls.learner_management.factories import (
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
)
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.qa_helpers.management.commands.qa_create_educator_deadlines_scenario import (
    COHORT_A,
    COHORT_B,
    COHORT_C,
    L1,
    L4,
    L5,
    L7,
    LEARNERS,
    NO_DEADLINE_STAFF,
    SELF_PAUSER,
    STAFF_GRANTS,
    STAFF_LEARNER,
)
from freedom_ls.qa_helpers.seeded_courses import ensure_warehouse_induction_course
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment

pytestmark = pytest.mark.dev_tooling


@pytest.fixture
def qa_site(mock_site_context, settings) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    settings.SITE_ID = site.pk
    return site


def _record(email: str) -> CourseProgress:
    return CourseProgress._base_manager.get(learner__user__email=email)


def _members(name: str) -> set[str]:
    return set(
        CohortMembership._base_manager.filter(cohort__name=name).values_list(
            "learner__user__email", flat=True
        )
    )


@pytest.mark.django_db
def test_scenario_builds_cohorts_people_and_roles(qa_site):
    ensure_warehouse_induction_course(qa_site)

    call_command("qa_create_educator_deadlines_scenario")

    assert _members(COHORT_A) == {
        "sipho.ndlovu@yourbrand.test",
        "ayanda.khumalo@yourbrand.test",
        "precious.mokoena@yourbrand.test",
        "thabo.nkosi@yourbrand.test",
        "naledi.mahlangu@yourbrand.test",
        STAFF_LEARNER.email,
    }
    assert _members(COHORT_B) == {"bongani.mthembu@yourbrand.test"}
    assert _members(COHORT_C) == set()
    assert CohortCourseRegistration._base_manager.filter(is_active=True).count() == 3
    assert not CourseProgress._base_manager.filter(
        learner__user__email=L7.email
    ).exists()
    assert (
        TopicProgress._base_manager.filter(
            course_progress=_record(L4.email), complete_time__isnull=False
        ).count()
        == 1
    )
    assert _record(L5.email).completed_time is not None
    policy = get_deadline_policy().resolve(_record(SELF_PAUSER.email))
    assert policy.learners_may_pause is True
    assert policy.max_pauses == 2

    for person, role in STAFF_GRANTS:
        assert ObjectRoleAssignment._base_manager.filter(
            user__email=person.email, role=role, is_active=True
        ).exists()
    assert ObjectRoleAssignment._base_manager.filter(
        user__email=NO_DEADLINE_STAFF.email, role="mark_moderator", is_active=True
    ).exists()
    users = User._base_manager.filter(email__endswith="@yourbrand.test")
    assert users.count() == len(LEARNERS) + 3
    assert identities_that_read_as_test_data(users, Cohort._base_manager.all()) == []


@pytest.mark.django_db
def test_rerun_strips_residue_and_spares_other_learners(qa_site):
    parts = ensure_warehouse_induction_course(qa_site)
    call_command("qa_create_educator_deadlines_scenario")

    l1_record = _record(L1.email)
    DeadlineExtensionFactory(course_progress=l1_record)
    CoursePauseFactory(course_progress=l1_record)
    cohort_a = Cohort._base_manager.get(name=COHORT_A)
    CohortDeadlineOverrideFactory(
        cohort_registration=CohortCourseRegistration._base_manager.get(cohort=cohort_a)
    )
    stray = LearnerFactory(organisation=cohort_a.organisation)
    CohortMembershipFactory(learner=stray, cohort=cohort_a)
    bystander = CourseProgressFactory(course=parts)
    bystander_extension = DeadlineExtensionFactory(course_progress=bystander)

    call_command("qa_create_educator_deadlines_scenario")

    l1_record = _record(L1.email)
    assert not DeadlineExtension._base_manager.filter(
        course_progress=l1_record
    ).exists()
    assert not CoursePause._base_manager.filter(course_progress=l1_record).exists()
    assert not CohortDeadlineOverride._base_manager.exists()
    assert stray.user.email not in _members(COHORT_A)
    assert len(_members(COHORT_A)) == 6
    assert DeadlineExtension._base_manager.filter(pk=bystander_extension.pk).exists()

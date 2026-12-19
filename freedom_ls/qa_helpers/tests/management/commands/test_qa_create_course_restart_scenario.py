"""The restart seed builds its two courses from the seeded courses and finds their items by title."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.test import override_settings

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.form_engine.models import Form, FormQuestion
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import (
    Cohort,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.qa_helpers.management.commands.qa_create_course_restart_scenario import (
    EDUCATOR_EMAIL,
    K1_NAME,
    K2_NAME,
    LEARNER_EMAILS,
    REASON,
    WEBHOOK_DESCRIPTION,
    WEBHOOK_URL,
)
from freedom_ls.qa_helpers.seeded_courses import (
    DELIVERY_SCHEDULES_SLUG,
    WAREHOUSE_INDUCTION_SLUG,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    TEST_DATA_PATTERN,
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

pytestmark = pytest.mark.dev_tooling


@pytest.fixture
def qa_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


SEED_EMAILS = [*LEARNER_EMAILS, EDUCATOR_EMAIL]


def _build_course_content() -> None:
    UserFactory(email="demodev@email.com", superuser=True)


@pytest.fixture
def seeded_site(qa_site: Site) -> Site:
    _build_course_content()
    call_command("qa_create_course_restart_scenario", "--site-name", "DemoDev")
    call_command("qa_create_course_restart_scenario", "--site-name", "DemoDev")
    return qa_site


# transaction=True so commit hooks run inside the command, as they do on a real database.
@pytest.mark.django_db(transaction=True)
def test_seed_builds_both_courses_and_times_the_final_quiz(seeded_site: Site) -> None:
    assert Form.objects.get(title="Final Assessment").time_limit_minutes == 5
    assert LearnerCourseRegistration._base_manager.filter(
        learner__user__email="ada.nwosu@yourbrand.test"
    ).exists()


@pytest.mark.django_db(transaction=True)
def test_claire_and_isaac_are_created_under_the_persona_map_identities(
    seeded_site: Site,
) -> None:
    names = {
        user.email: f"{user.first_name} {user.last_name}"
        for user in User.objects.filter(
            email__in=["claire.dubois@yourbrand.test", "isaac.cohen@yourbrand.test"]
        )
    }

    assert names == {
        "claire.dubois@yourbrand.test": "Claire Dubois",
        "isaac.cohen@yourbrand.test": "Isaac Cohen",
    }


@pytest.mark.django_db(transaction=True)
def test_a_second_run_makes_one_row_per_person_and_cohort(seeded_site: Site) -> None:
    assert User.objects.filter(email__in=SEED_EMAILS).count() == len(SEED_EMAILS)
    assert Learner.objects.filter(user__email__in=LEARNER_EMAILS).count() == len(
        LEARNER_EMAILS
    )
    assert Cohort.objects.filter(name__in=[K1_NAME, K2_NAME]).count() == 2
    assert CohortMembership.objects.filter(cohort__name=K1_NAME).count() == 3


@pytest.mark.django_db(transaction=True)
def test_the_data_is_in_your_brand(seeded_site: Site) -> None:
    cohorts = Cohort.objects.filter(name__in=[K1_NAME, K2_NAME])
    learners = Learner.objects.filter(user__email__in=LEARNER_EMAILS)

    assert {cohort.organisation.slug for cohort in cohorts} == {YOUR_BRAND_SLUG}
    assert {learner.organisation.slug for learner in learners} == {YOUR_BRAND_SLUG}


@pytest.mark.django_db(transaction=True)
def test_no_name_or_email_reads_as_test_data(seeded_site: Site) -> None:
    users = User.objects.filter(email__in=SEED_EMAILS)
    cohorts = Cohort.objects.filter(name__in=[K1_NAME, K2_NAME])

    assert identities_that_read_as_test_data(users, cohorts) == []


@pytest.mark.django_db(transaction=True)
def test_other_your_brand_seeds_leave_its_cohorts_alone(seeded_site: Site) -> None:
    with override_settings(FORCE_SITE_NAME=None):
        call_command("qa_create_learner_administration_scenario")
        call_command("qa_create_direct_messaging_scenario")

    k1 = Cohort.objects.get(name=K1_NAME)
    assert k1.is_active
    assert CohortMembership.objects.filter(cohort=k1).count() == 3
    assert not CohortMembership.objects.filter(cohort__name=K2_NAME).exists()


@pytest.mark.django_db(transaction=True)
def test_reason_and_webhook_read_as_a_real_organisations(seeded_site: Site) -> None:
    texts = [REASON, WEBHOOK_DESCRIPTION, WEBHOOK_URL]

    assert [text for text in texts if TEST_DATA_PATTERN.search(text)] == []
    assert WEBHOOK_URL.split("/")[2].endswith(".invalid")


def _registrations(email: str) -> list[LearnerCourseRegistration]:
    return list(
        LearnerCourseRegistration._base_manager.filter(
            learner__user__email=email
        ).order_by("registered_at", "pk")
    )


def _restart(email: str) -> None:
    learner = Learner._base_manager.get(user__email=email, site__name="DemoDev")
    restart_course(
        learner,
        Course._base_manager.get(slug=DELIVERY_SCHEDULES_SLUG),
        actor=User._base_manager.get(email="demodev@email.com"),
        reason="Returning after a break",
    )


@pytest.mark.django_db(transaction=True)
def test_a_rerun_leaves_claire_restartable_and_other_restarts_alone(
    seeded_site: Site,
) -> None:
    claire = "claire.dubois@yourbrand.test"
    ada = "ada.nwosu@yourbrand.test"
    _restart(claire)
    _restart(ada)
    ada_before = [(r.pk, r.superseded_at) for r in _registrations(ada)]
    ada_records = CourseProgress._base_manager.filter(learner__user__email=ada).count()

    call_command("qa_create_course_restart_scenario", "--site-name", "DemoDev")

    [original] = _registrations(claire)
    assert original.superseded_at is None
    assert CourseProgress._base_manager.filter(learner__user__email=claire).count() == 1
    assert [(r.pk, r.superseded_at) for r in _registrations(ada)] == ada_before
    assert (
        CourseProgress._base_manager.filter(learner__user__email=ada).count()
        == ada_records
    )
    _restart(claire)
    assert len(_registrations(claire)) == 2


@pytest.mark.django_db(transaction=True)
def test_a_second_run_adds_no_courses_or_items(seeded_site: Site) -> None:
    slugs = [DELIVERY_SCHEDULES_SLUG, WAREHOUSE_INDUCTION_SLUG]
    courses_before = Course.objects.count()
    items_before = ContentCollectionItem.objects.count()

    call_command("qa_create_course_restart_scenario", "--site-name", "DemoDev")

    assert Course.objects.count() == courses_before == 2
    assert ContentCollectionItem.objects.count() == items_before
    assert sorted(Course.objects.values_list("slug", flat=True)) == sorted(slugs)


@pytest.mark.django_db(transaction=True)
def test_the_courses_the_seed_built_read_as_real(seeded_site: Site) -> None:
    courses = Course.objects.all()

    assert (
        identities_that_read_as_test_data(
            [],
            courses=courses,
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )

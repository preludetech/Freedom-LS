"""The restart seed finds its demo items by content uuid, not by title."""

from __future__ import annotations

from typing import cast
from uuid import UUID

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.test import override_settings

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import Form, FormStrategy
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import (
    Cohort,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.qa_helpers.management.commands.qa_create_course_restart_scenario import (
    C1_SLUG,
    C2_SLUG,
    EDUCATOR_EMAIL,
    K1_NAME,
    K2_NAME,
    LEARNER_EMAILS,
    REASON,
    WEBHOOK_DESCRIPTION,
    WEBHOOK_URL,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    TEST_DATA_PATTERN,
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

pytestmark = pytest.mark.dev_tooling

TOPIC_1 = UUID("4d833e14-c954-4879-80c3-d841528fa2da")
MID_QUIZ = UUID("9d27cbca-7111-4571-8389-3399645f73d5")
TOPIC_2 = UUID("af88edc9-edd6-4f81-b0d5-7ea452f3fcd2")
END_QUIZ = UUID("14d26cf3-4f47-4814-8eeb-eacfa1ef09d0")
WELCOME = UUID("0eb87da8-da75-48ee-9477-25a497526ca2")
WHAT_TO_EXPECT = UUID("bf056825-d56f-4407-a6a2-4442ef4f2938")


@pytest.fixture
def qa_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


def _quiz(form_id: UUID, title: str) -> Form:
    form = cast(
        Form,
        FormFactory(
            id=form_id,
            title=title,
            strategy=FormStrategy.QUIZ,
            quiz_pass_percentage=50,
        ),
    )
    page = FormPageFactory(form=form)
    question = FormQuestionFactory(form_page=page)
    QuestionOptionFactory(question=question, correct=True, value="right")
    QuestionOptionFactory(question=question, correct=False, value="wrong")
    return form


def _course(slug: str, children: list) -> Course:
    course = cast(Course, CourseFactory(slug=slug))
    for child in children:
        ContentCollectionItemFactory(collection_object=course, child_object=child)
    return course


SEED_EMAILS = [*LEARNER_EMAILS, EDUCATOR_EMAIL]


def _build_course_content() -> None:
    UserFactory(email="demodev@email.com", superuser=True)
    _course(
        C1_SLUG,
        [
            TopicFactory(id=TOPIC_1, title="Renamed opener"),
            _quiz(MID_QUIZ, "Renamed middle check"),
            TopicFactory(id=TOPIC_2, title="Renamed follow-up"),
            _quiz(END_QUIZ, "Renamed final check"),
        ],
    )
    _course(
        C2_SLUG,
        [
            TopicFactory(id=WELCOME, title="Renamed greeting"),
            TopicFactory(id=WHAT_TO_EXPECT, title="Renamed outlook"),
        ],
    )


@pytest.fixture
def seeded_site(qa_site: Site) -> Site:
    _build_course_content()
    call_command("qa_create_course_restart_scenario", "--site-name", "DemoDev")
    call_command("qa_create_course_restart_scenario", "--site-name", "DemoDev")
    return qa_site


# transaction=True so commit hooks run inside the command, as they do on a real database.
@pytest.mark.django_db(transaction=True)
def test_seed_finds_items_by_uuid_whatever_their_titles(seeded_site: Site) -> None:
    assert Form.objects.get(pk=END_QUIZ).time_limit_minutes == 5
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
        Course._base_manager.get(slug=C1_SLUG),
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

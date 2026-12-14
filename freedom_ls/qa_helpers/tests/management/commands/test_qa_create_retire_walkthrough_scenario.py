"""The retire walkthrough seed builds in Your Brand with named people and finds its demo
content by uuid, whatever the titles say."""

from __future__ import annotations

from typing import cast
from uuid import UUID

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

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
from freedom_ls.form_engine.models import Form, FormProgress, FormStrategy
from freedom_ls.learner_management.models import (
    Cohort,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.qa_helpers.management.commands.qa_create_retire_walkthrough_scenario import (
    COHORT_LEARNERS,
    COHORT_NAME,
    FRESH_LEARNERS,
    GOING_DEEPER_ID,
    KEY_IDEAS_ID,
    MOON_QUESTION_ID,
    QUIZ_FIRST_TOPIC_ID,
    QUIZ_ID,
    SKY_QUESTION_ID,
    SUMMARY_ID,
    WELCOME_ID,
    WHAT_TO_EXPECT_ID,
)
from freedom_ls.qa_helpers.management.commands.qa_create_retired_content_scenario import (
    PARTS_COURSE_SLUG,
    QUIZ_COURSE_SLUG,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

pytestmark = pytest.mark.dev_tooling

SEED_EMAILS = [
    *(email for email, _first, _last in FRESH_LEARNERS),
    *(spec.email for spec in COHORT_LEARNERS),
]


@pytest.fixture
def qa_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


def _question(
    page: object, question_id: UUID, text: str, right: str, wrong: str
) -> None:
    question = FormQuestionFactory(form_page=page, id=question_id, question=text)
    QuestionOptionFactory(question=question, text=right, value="right", correct=True)
    QuestionOptionFactory(question=question, text=wrong, value="wrong", correct=False)


def _place(course: Course, child: object) -> None:
    ContentCollectionItemFactory(collection_object=course, child_object=child)


def _build_course_content() -> None:
    UserFactory(email="demodev@email.com", superuser=True)
    quiz_course = cast(Course, CourseFactory(slug=QUIZ_COURSE_SLUG))
    _place(quiz_course, TopicFactory(id=QUIZ_FIRST_TOPIC_ID, title="Renamed opener"))
    quiz = cast(
        Form,
        FormFactory(
            id=QUIZ_ID,
            title="Renamed quiz",
            strategy=FormStrategy.QUIZ,
            quiz_pass_percentage=50,
        ),
    )
    page = FormPageFactory(form=quiz)
    _question(page, MOON_QUESTION_ID, "Renamed moon question", "Earth", "The Sun")
    _question(page, SKY_QUESTION_ID, "Renamed sky question", "Blue", "Green")
    _place(quiz_course, quiz)

    parts_course = cast(Course, CourseFactory(slug=PARTS_COURSE_SLUG))
    for topic_id in (
        WELCOME_ID,
        WHAT_TO_EXPECT_ID,
        KEY_IDEAS_ID,
        GOING_DEEPER_ID,
        SUMMARY_ID,
    ):
        _place(parts_course, TopicFactory(id=topic_id, title=f"Renamed {topic_id}"))


@pytest.fixture
def seeded_site(qa_site: Site) -> Site:
    _build_course_content()
    call_command("qa_create_retire_walkthrough_scenario", "--site-name", "DemoDev")
    call_command("qa_create_retire_walkthrough_scenario", "--site-name", "DemoDev")
    return qa_site


# transaction=True so commit hooks run inside the command, as they do on a real database.
@pytest.mark.django_db(transaction=True)
def test_seed_finds_items_by_uuid_whatever_their_titles(seeded_site: Site) -> None:
    sittings = FormProgress.objects.filter(
        user__email__in=[spec.email for spec in COHORT_LEARNERS],
        completed_time__isnull=False,
    )

    assert sittings.count() == len(COHORT_LEARNERS)


@pytest.mark.django_db(transaction=True)
def test_a_second_run_makes_one_row_per_person_cohort_and_sitting(
    seeded_site: Site,
) -> None:
    assert User.objects.filter(email__in=SEED_EMAILS).count() == len(SEED_EMAILS)
    assert Learner.objects.filter(user__email__in=SEED_EMAILS).count() == len(
        SEED_EMAILS
    )
    assert Cohort.objects.filter(name=COHORT_NAME).count() == 1
    assert CohortMembership.objects.filter(cohort__name=COHORT_NAME).count() == len(
        COHORT_LEARNERS
    )
    assert FormProgress.objects.filter(
        user__email__in=SEED_EMAILS, form_id=QUIZ_ID
    ).count() == len(COHORT_LEARNERS)


@pytest.mark.django_db(transaction=True)
def test_the_data_is_in_your_brand(seeded_site: Site) -> None:
    cohort = Cohort.objects.get(name=COHORT_NAME)
    learners = Learner.objects.filter(user__email__in=SEED_EMAILS)

    assert cohort.organisation.slug == YOUR_BRAND_SLUG
    assert {learner.organisation.slug for learner in learners} == {YOUR_BRAND_SLUG}
    assert LearnerCourseRegistration.objects.filter(
        learner__user__email__in=[email for email, _first, _last in FRESH_LEARNERS]
    ).count() == len(FRESH_LEARNERS)


@pytest.mark.django_db(transaction=True)
def test_no_name_or_email_reads_as_test_data(seeded_site: Site) -> None:
    users = User.objects.filter(email__in=SEED_EMAILS)
    cohorts = Cohort.objects.filter(name=COHORT_NAME)

    assert identities_that_read_as_test_data(users, cohorts) == []

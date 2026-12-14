"""The disturbance quizzes seed builds in Your Brand and versions every question."""

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import FormQuestionFactory
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormQuestion,
    FormQuestionVersion,
)
from freedom_ls.learner_management.models import Cohort, LearnerCourseRegistration
from freedom_ls.qa_helpers.management.commands import (
    qa_create_disturbance_quizzes as seed,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]

COHORT_NAME = "Timed Quiz Practice Cohort"
COHORT_COURSE_SLUG = "disturbance-cohort-course"


def _run(site: Site) -> None:
    call_command(
        "qa_create_disturbance_quizzes",
        site_name=site.name,
        cohort_name=COHORT_NAME,
        cohort_course_slug=COHORT_COURSE_SLUG,
    )


def _seeded_questions() -> list[FormQuestion]:
    return list(
        FormQuestion.objects.filter(
            form_page__form__slug__in=[spec.slug for spec in seed.QUIZZES]
        )
    )


@pytest.fixture
def seeded_site(mock_site_context: Site) -> Site:
    from freedom_ls.content_engine.factories import CourseFactory

    site: Site = mock_site_context
    UserFactory(email="demodev@email.com", superuser=True)
    CourseFactory(slug=COHORT_COURSE_SLUG, site=site)
    _run(site)
    _run(site)
    return site


def test_the_course_has_a_believable_title_and_one_row(seeded_site: Site) -> None:
    courses = Course.objects.filter(slug=seed.COURSE_SLUG)

    assert [course.title for course in courses] == ["Timed Quiz Practice"]


def test_a_second_run_makes_one_quiz_and_cohort_each(seeded_site: Site) -> None:
    assert Form.objects.filter(slug__in=[s.slug for s in seed.QUIZZES]).count() == len(
        seed.QUIZZES
    )
    assert Cohort.objects.filter(name=COHORT_NAME).count() == 1


def test_the_data_is_in_your_brand(seeded_site: Site) -> None:
    cohort = Cohort.objects.get(name=COHORT_NAME)
    registration = LearnerCourseRegistration.objects.get(course__slug=seed.COURSE_SLUG)

    assert cohort.organisation.slug == YOUR_BRAND_SLUG
    assert registration.learner.organisation.slug == YOUR_BRAND_SLUG


def test_every_seeded_question_has_a_version(seeded_site: Site) -> None:
    questions = _seeded_questions()
    versioned = FormQuestionVersion.unfiltered.filter(
        question__in=questions
    ).values_list("question_id", flat=True)

    assert len(questions) == len(seed.QUIZZES) * len(seed.PAGES)
    assert set(versioned) == {question.pk for question in questions}


def test_a_question_left_without_a_version_gains_one_on_the_next_run(
    seeded_site: Site,
) -> None:
    page = FormPage.objects.filter(form__slug=seed.QUIZZES[0].slug).first()
    question = FormQuestionFactory(form_page=page, site=seeded_site, order=5)
    assert not FormQuestionVersion.unfiltered.filter(question=question).exists()

    _run(seeded_site)

    assert FormQuestionVersion.unfiltered.filter(question=question).count() == 1


def test_nothing_the_seed_created_reads_as_test_data(seeded_site: Site) -> None:
    cohorts = Cohort.objects.filter(name=COHORT_NAME)

    assert identities_that_read_as_test_data([], cohorts) == []

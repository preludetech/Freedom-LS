"""The disturbance quizzes seed builds in Your Brand and versions every question."""

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course, CoursePart
from freedom_ls.form_engine.factories import FormQuestionFactory
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormQuestion,
    FormQuestionVersion,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    LearnerCourseRegistration,
)
from freedom_ls.qa_helpers.management.commands import (
    qa_create_disturbance_quizzes as seed,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]

COHORT_NAME = "Timed Quiz Practice Cohort"
LEARNER_EMAIL = "david.botha@yourbrand.test"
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


def _assert_one_course_quiz_and_cohort_in_your_brand() -> None:
    courses = Course.objects.filter(slug=seed.COURSE_SLUG)

    assert [course.title for course in courses] == ["Timed Quiz Practice"]

    assert Form.objects.filter(slug__in=[s.slug for s in seed.QUIZZES]).count() == len(
        seed.QUIZZES
    )
    assert Cohort.objects.filter(name=COHORT_NAME).count() == 1

    cohort = Cohort.objects.get(name=COHORT_NAME)
    registration = LearnerCourseRegistration.objects.get(course__slug=seed.COURSE_SLUG)

    assert cohort.organisation.slug == YOUR_BRAND_SLUG
    assert registration.learner.organisation.slug == YOUR_BRAND_SLUG


def _assert_every_question_has_a_version_and_the_persona_is_registered() -> None:
    questions = _seeded_questions()
    versioned = FormQuestionVersion.unfiltered.filter(
        question__in=questions
    ).values_list("question_id", flat=True)

    assert len(questions) == len(seed.QUIZZES) * len(seed.PAGES)
    assert set(versioned) == {question.pk for question in questions}

    registrations = LearnerCourseRegistration.objects.filter(
        course__slug=seed.COURSE_SLUG
    )

    assert [r.learner.user.email for r in registrations] == [LEARNER_EMAIL]
    assert not LearnerCourseRegistration.objects.filter(
        learner__user__email="demodev@email.com"
    ).exists()
    assert not CohortMembership.objects.filter(
        learner__user__email="demodev@email.com"
    ).exists()
    assert CohortMembership.objects.filter(
        learner__user__email=LEARNER_EMAIL, cohort__name=COHORT_NAME
    ).exists()


def _assert_the_seeded_names_read_as_real() -> None:
    cohorts = Cohort.objects.filter(name=COHORT_NAME)
    users = User.objects.filter(email=LEARNER_EMAIL)
    courses = Course.objects.filter(slug=seed.COURSE_SLUG)
    forms = Form.objects.filter(slug__in=[spec.slug for spec in seed.QUIZZES])
    questions = FormQuestion.objects.filter(form_page__form__in=forms)
    pages = FormPage.objects.filter(form__in=forms)
    parts = CoursePart.objects.filter(slug=seed.PART_SLUG)

    assert (
        identities_that_read_as_test_data(
            users,
            cohorts,
            courses=[*courses, *parts],
            forms=forms,
            form_questions=questions,
        )
        == []
    )
    assert [p.title for p in pages if "QA" in p.title or "qa-" in p.slug] == []


def test_two_runs_build_one_real_looking_course_for_the_flow_persona(
    seeded_site: Site,
) -> None:
    _assert_one_course_quiz_and_cohort_in_your_brand()
    _assert_every_question_has_a_version_and_the_persona_is_registered()
    _assert_the_seeded_names_read_as_real()


def test_a_question_left_without_a_version_gains_one_on_the_next_run(
    seeded_site: Site,
) -> None:
    page = FormPage.objects.filter(form__slug=seed.QUIZZES[0].slug).first()
    question = FormQuestionFactory(form_page=page, site=seeded_site, order=5)
    assert not FormQuestionVersion.unfiltered.filter(question=question).exists()

    _run(seeded_site)

    assert FormQuestionVersion.unfiltered.filter(question=question).count() == 1


def test_the_defaults_build_the_loading_dock_course_on_an_empty_database(
    mock_site_context: Site,
) -> None:
    UserFactory(email="demodev@email.com", superuser=True)

    call_command(
        "qa_create_disturbance_quizzes",
        site_name=mock_site_context.name,
        cohort_name=COHORT_NAME,
    )

    assert Course.objects.filter(slug="loading-dock-safety").count() == 1
    assert CohortCourseRegistration.objects.filter(
        cohort__name=COHORT_NAME, course__slug="loading-dock-safety"
    ).exists()

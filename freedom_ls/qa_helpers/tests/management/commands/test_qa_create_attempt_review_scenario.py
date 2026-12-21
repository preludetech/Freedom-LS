"""The attempt review seed builds in Your Brand and Northwind Logistics, versions every
question before its first sitting and makes nothing twice on a re-run."""

from __future__ import annotations

import re

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.models import (
    Form,
    FormProgress,
    FormQuestion,
    FormQuestionVersion,
    QuestionAnswer,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_attempt_review_scenario import (
    C1_LEARNER,
    C1_NAME,
    C2_NAME,
    COURSE_SLUG,
    EDUCATOR,
    L1,
    L2,
    L3,
    SOURCE_COMMIT,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

# The command reads records that on-commit receivers create mid-run, so the
# test database must really commit.
pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.dev_tooling]

NORTHWIND_LOGISTICS_SLUG = "northwind-logistics"
SCENARIO_WORDS = re.compile(r"legacy|revised|removed|\\bquiz [a-d]\\b", re.IGNORECASE)
COMMAND = "qa_create_attempt_review_scenario"
EMAILS = [person.email for person in (L1, L2, L3, C1_LEARNER, EDUCATOR)]


@pytest.fixture
def seeded(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(email="demodev@email.com", is_superuser=True)
    call_command(COMMAND)
    return site


def _seeded_questions() -> list[FormQuestion]:
    course = Course.objects.get(slug=COURSE_SLUG)
    return list(
        FormQuestion._base_manager.filter(
            form_page__form__in=[
                item.child for item in course.viewable_collection_items()
            ]
        )
    )


def test_a_rerun_makes_no_second_row(seeded: Site) -> None:
    def counts() -> tuple[int, ...]:
        return (
            User.objects.filter(email__in=EMAILS).count(),
            Cohort.objects.filter(name__in=[C1_NAME, C2_NAME]).count(),
            CohortMembership.objects.count(),
            Course.objects.count(),
            Form.objects.count(),
            FormQuestion._base_manager.count(),
            FormProgress.objects.count(),
            FormQuestionVersion.unfiltered.count(),
        )

    before = counts()

    call_command(COMMAND)

    assert counts() == before


def test_the_learners_sit_in_your_brand_and_northwind_logistics(seeded: Site) -> None:
    your_brand = ensure_your_brand_organisation(seeded)
    northwind = Organisation.objects.get(slug=NORTHWIND_LOGISTICS_SLUG)

    homes = {
        learner.user.email: learner.organisation
        for learner in Learner.objects.filter(user__email__in=EMAILS).select_related(
            "user", "organisation"
        )
    }

    assert homes[L1.email] == your_brand
    assert homes[L2.email] == northwind


def test_both_cohorts_are_in_your_brand(seeded: Site) -> None:
    organisations = {
        cohort.organisation
        for cohort in Cohort.objects.filter(name__in=[C1_NAME, C2_NAME])
    }

    assert organisations == {ensure_your_brand_organisation(seeded)}


def test_every_seeded_question_has_a_version(seeded: Site) -> None:
    unversioned = [
        question.question
        for question in _seeded_questions()
        if not FormQuestionVersion.unfiltered.filter(question=question).exists()
    ]

    assert unversioned == []


def test_every_seeded_answer_is_bound_to_a_version(seeded: Site) -> None:
    unbound = QuestionAnswer.objects.filter(
        form_progress__course_attempt__course_progress__course__slug=COURSE_SLUG,
        question_version__isnull=True,
    )

    assert QuestionAnswer.objects.exists()
    assert unbound.count() == 0


def test_no_person_cohort_or_content_reads_as_test_data(seeded: Site) -> None:
    course = Course.objects.get(slug=COURSE_SLUG)
    forms = [item.child for item in course.viewable_collection_items()]

    assert (
        identities_that_read_as_test_data(
            User.objects.filter(email__in=EMAILS),
            Cohort.objects.filter(name__in=[C1_NAME, C2_NAME]),
            courses=[course],
            forms=forms,
            form_questions=_seeded_questions(),
        )
        == []
    )


def test_no_title_describes_the_scenario(seeded: Site) -> None:
    course = Course.objects.get(slug=COURSE_SLUG)
    titles = [course.title, course.description] + [
        item.child.title for item in course.viewable_collection_items()
    ]

    assert [t for t in titles if SCENARIO_WORDS.search(t)] == []


def test_the_first_learner_is_in_a_cohort_registered_for_the_course(
    seeded: Site,
) -> None:
    course = Course.objects.get(slug=COURSE_SLUG)
    cohorts = CohortMembership.objects.filter(learner__user__email=L1.email).values(
        "cohort"
    )

    assert CohortCourseRegistration.objects.filter(
        course=course, cohort__in=cohorts
    ).exists()


def test_the_first_learner_holds_the_course_through_the_cohort_only(
    seeded: Site,
) -> None:
    """A second, individual registration would list the course twice on the learner's
    Courses tab, one of the two never started."""
    assert not LearnerCourseRegistration.objects.filter(
        learner__user__email=L1.email, course__slug=COURSE_SLUG
    ).exists()


def test_every_seeded_version_records_a_commit(seeded: Site) -> None:
    versions = FormQuestionVersion.unfiltered.filter(question__in=_seeded_questions())

    assert versions.exists()
    assert {version.source_commit for version in versions} == {SOURCE_COMMIT}
    assert re.fullmatch(r"[0-9a-f]{40}", SOURCE_COMMIT)


def test_every_question_version_predates_the_attempts_that_answered_it(
    seeded: Site,
) -> None:
    """Each version used to be saved at seed time, so the Paper read "Saved" after
    the backdated attempt it was answered in."""
    answers = QuestionAnswer.objects.filter(
        question_version__isnull=False
    ).select_related("question_version", "form_progress")

    assert answers.exists()
    assert all(
        answer.question_version.saved_at < answer.form_progress.start_time
        for answer in answers
    )

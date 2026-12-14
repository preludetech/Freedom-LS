"""The attempt review seed builds in Your Brand and Northwind Logistics, versions every
question before its first sitting and makes nothing twice on a re-run."""

from __future__ import annotations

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
    FormProgress,
    FormQuestion,
    FormQuestionVersion,
    QuestionAnswer,
)
from freedom_ls.learner_management.models import Cohort, Learner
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
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

# The command reads records that on-commit receivers create mid-run, so the
# test database must really commit.
pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.dev_tooling]

NORTHWIND_LOGISTICS_SLUG = "northwind-logistics"
COMMAND = "qa_create_attempt_review_scenario"
EMAILS = [person.email for person in (L1, L2, L3, C1_LEARNER, EDUCATOR)]


@pytest.fixture
def seeded(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(email="demodev@email.com", is_superuser=True, site=site)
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


def test_a_rerun_makes_no_second_person_cohort_or_sitting(seeded: Site) -> None:
    def counts() -> tuple[int, int, int, int]:
        return (
            User.objects.filter(email__in=EMAILS).count(),
            Cohort.objects.filter(name__in=[C1_NAME, C2_NAME]).count(),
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


def test_no_person_or_cohort_reads_as_test_data(seeded: Site) -> None:
    assert (
        identities_that_read_as_test_data(
            User.objects.filter(email__in=EMAILS),
            Cohort.objects.filter(name__in=[C1_NAME, C2_NAME]),
        )
        == []
    )

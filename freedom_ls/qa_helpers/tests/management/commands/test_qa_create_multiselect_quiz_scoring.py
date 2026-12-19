"""The multi-select quiz scoring seed builds in Your Brand and is safe to run twice."""

import re

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormProgress,
    FormQuestion,
    QuestionOption,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortMembership,
    LearnerCourseRegistration,
)
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands import (
    qa_create_form_question_types as types_seed,
)
from freedom_ls.qa_helpers.management.commands import (
    qa_create_multiselect_quiz_scoring as seed,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

# The seed completes attempts on progress records minted in on_commit callbacks.
pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.dev_tooling]

SEED_EMAILS = [
    seed.LEARNER_EMAIL,
    seed.EDUCATOR_EMAIL,
    *(email for email, *_ in seed.COHORT_LEARNERS),
]


@pytest.fixture
def seeded_site(mock_site_context) -> Site:
    site: Site = mock_site_context
    call_command("qa_create_multiselect_quiz_scoring", site_name=site.name)
    call_command("qa_create_multiselect_quiz_scoring", site_name=site.name)
    return site


def test_the_cohort_learners_are_grace_and_daniel(seeded_site: Site) -> None:
    names = {
        f"{user.first_name} {user.last_name}"
        for user in User.objects.filter(
            email__in=[email for email, *_ in seed.COHORT_LEARNERS]
        )
    }

    assert names == {"Grace Mokoena", "Daniel Smit"}


def test_the_login_learner_is_sipho_nkosi_with_the_email_as_password(
    seeded_site: Site,
) -> None:
    learner = User.objects.get(email="sipho.nkosi@yourbrand.test")

    assert seed.LEARNER_EMAIL == "sipho.nkosi@yourbrand.test"
    assert (learner.first_name, learner.last_name) == ("Sipho", "Nkosi")
    assert learner.check_password(seed.LEARNER_EMAIL)
    assert not User.objects.filter(email="demodev_quizqa@email.com").exists()


def test_a_second_run_makes_one_row_per_person_cohort_and_sitting(
    seeded_site: Site,
) -> None:
    cohorts = Cohort.objects.filter(name=seed.COHORT_NAME)

    assert User.objects.filter(email__in=SEED_EMAILS).count() == len(SEED_EMAILS)
    assert cohorts.count() == 1
    assert CohortMembership.objects.filter(cohort__name=seed.COHORT_NAME).count() == 3
    assert FormProgress.objects.filter(
        form__slug=seed.NO_PCT_FORM_SLUG, completed_time__isnull=False
    ).count() == len(seed.COHORT_LEARNERS)
    assert Course.objects.filter(slug=seed.NO_PCT_COURSE_SLUG).count() == 1
    assert Form.objects.filter(slug=seed.NO_PCT_FORM_SLUG).count() == 1


def test_the_data_is_in_your_brand(seeded_site: Site) -> None:
    cohort = Cohort.objects.get(name=seed.COHORT_NAME)
    registrations = LearnerCourseRegistration.objects.filter(
        learner__user__email__in=SEED_EMAILS
    )

    assert cohort.organisation.slug == YOUR_BRAND_SLUG
    assert cohort.organisation != get_default_organisation(seeded_site)
    assert {r.learner.organisation.slug for r in registrations} == {YOUR_BRAND_SLUG}


def test_nothing_the_seed_created_reads_as_test_data(seeded_site: Site) -> None:
    users = User.objects.filter(email__in=SEED_EMAILS)
    cohorts = Cohort.objects.filter(name=seed.COHORT_NAME)
    courses = Course.objects.filter(
        slug__in=[seed.NO_PCT_COURSE_SLUG, types_seed.COURSE_SLUG]
    )
    forms = Form.objects.filter(slug__in=[seed.NO_PCT_FORM_SLUG, types_seed.FORM_SLUG])
    questions = FormQuestion.objects.filter(form_page__form__in=forms)

    assert (
        identities_that_read_as_test_data(
            users, cohorts, courses=courses, forms=forms, form_questions=questions
        )
        == []
    )


def test_pages_and_options_read_as_real_text(seeded_site: Site) -> None:
    texts = [
        *FormPage.objects.values_list("title", "slug"),
        *QuestionOption.objects.values_list("text"),
    ]

    assert [
        text
        for row in texts
        for text in row
        if re.search(r"QA|qa-|option [A-C]\b|MC |No-pct", text)
    ] == []


def test_the_summary_names_the_learner_the_seed_created(
    seeded_site: Site, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()

    call_command("qa_create_multiselect_quiz_scoring", site_name=seeded_site.name)

    login_line = next(
        line
        for line in capsys.readouterr().out.splitlines()
        if "learner login:" in line
    )
    assert seed.LEARNER_EMAIL in login_line

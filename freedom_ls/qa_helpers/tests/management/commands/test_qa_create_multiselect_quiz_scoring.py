"""The multi-select quiz scoring seed builds in Your Brand and is safe to run twice."""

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
    FormProgress,
    FormQuestion,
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


def test_the_seed_builds_real_looking_learners_and_sittings_once(
    mock_site_context: Site, capsys: pytest.CaptureFixture[str]
) -> None:
    site = mock_site_context
    call_command("qa_create_multiselect_quiz_scoring", site_name=site.name)
    capsys.readouterr()

    call_command("qa_create_multiselect_quiz_scoring", site_name=site.name)

    login_line = next(
        line
        for line in capsys.readouterr().out.splitlines()
        if "learner login:" in line
    )
    assert seed.LEARNER_EMAIL in login_line

    names = {
        f"{user.first_name} {user.last_name}"
        for user in User.objects.filter(
            email__in=[email for email, *_ in seed.COHORT_LEARNERS]
        )
    }
    assert names == {"Grace Mokoena", "Daniel Smit"}

    learner = User.objects.get(email="sipho.nkosi@yourbrand.test")
    assert seed.LEARNER_EMAIL == "sipho.nkosi@yourbrand.test"
    assert (learner.first_name, learner.last_name) == ("Sipho", "Nkosi")
    assert learner.check_password(seed.LEARNER_EMAIL)
    assert not User.objects.filter(email="demodev_quizqa@email.com").exists()

    assert User.objects.filter(email__in=SEED_EMAILS).count() == len(SEED_EMAILS)
    assert Cohort.objects.filter(name=seed.COHORT_NAME).count() == 1
    assert CohortMembership.objects.filter(cohort__name=seed.COHORT_NAME).count() == 3
    assert FormProgress.objects.filter(
        form__slug=seed.NO_PCT_FORM_SLUG, completed_time__isnull=False
    ).count() == len(seed.COHORT_LEARNERS)
    assert Course.objects.filter(slug=seed.NO_PCT_COURSE_SLUG).count() == 1
    assert Form.objects.filter(slug=seed.NO_PCT_FORM_SLUG).count() == 1

    cohort = Cohort.objects.get(name=seed.COHORT_NAME)
    registrations = LearnerCourseRegistration.objects.filter(
        learner__user__email__in=SEED_EMAILS
    )
    assert cohort.organisation.slug == YOUR_BRAND_SLUG
    assert cohort.organisation != get_default_organisation(site)
    assert {r.learner.organisation.slug for r in registrations} == {YOUR_BRAND_SLUG}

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

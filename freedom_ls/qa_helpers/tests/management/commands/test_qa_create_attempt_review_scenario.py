"""The attempt review seed builds in Your Brand and Northwind Logistics, versions every
question before its first sitting and makes nothing twice on a re-run."""

from __future__ import annotations

import re
from typing import cast

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.panels.learner.quiz_attempt import (
    PaperCallout,
    quiz_attempt_paper_context,
)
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
    L4,
    QUIZ_E,
    QUIZ_F,
    QUIZ_G,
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
EMAILS = [person.email for person in (L1, L2, L3, L4, C1_LEARNER, EDUCATOR)]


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


def _row_counts() -> dict[str, int]:
    return {
        "User": User.objects.filter(email__in=EMAILS).count(),
        "Cohort": Cohort.objects.filter(name__in=[C1_NAME, C2_NAME]).count(),
        "CohortMembership": CohortMembership.objects.count(),
        "Course": Course.objects.count(),
        "Form": Form.objects.count(),
        "FormQuestion": FormQuestion._base_manager.count(),
        "FormProgress": FormProgress.objects.count(),
        "FormQuestionVersion": FormQuestionVersion.unfiltered.count(),
    }


def test_the_seed_builds_its_learners_and_sittings_once(seeded: Site) -> None:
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
    cohort_organisations = {
        cohort.organisation
        for cohort in Cohort.objects.filter(name__in=[C1_NAME, C2_NAME])
    }
    assert cohort_organisations == {your_brand}

    course = Course.objects.get(slug=COURSE_SLUG)
    cohorts = CohortMembership.objects.filter(learner__user__email=L1.email).values(
        "cohort"
    )
    assert CohortCourseRegistration.objects.filter(
        course=course, cohort__in=cohorts
    ).exists()
    # A second, individual registration would list the course twice on the learner's
    # Courses tab, one of the two never started.
    assert not LearnerCourseRegistration.objects.filter(
        learner__user__email=L1.email, course__slug=COURSE_SLUG
    ).exists()

    questions = _seeded_questions()
    unversioned = [
        question.question
        for question in questions
        if not FormQuestionVersion.unfiltered.filter(question=question).exists()
    ]
    assert unversioned == []
    assert QuestionAnswer.objects.exists()
    unbound = QuestionAnswer.objects.filter(
        form_progress__course_attempt__course_progress__course__slug=COURSE_SLUG,
        question_version__isnull=True,
    )
    assert unbound.count() == 0
    versions = FormQuestionVersion.unfiltered.filter(question__in=questions)
    assert versions.exists()
    assert {version.source_commit for version in versions} == {SOURCE_COMMIT}
    assert re.fullmatch(r"[0-9a-f]{40}", SOURCE_COMMIT)
    # A version saved at seed time would make the Paper read "Saved" after the
    # backdated attempt it was answered in.
    answers = QuestionAnswer.objects.filter(
        question_version__isnull=False
    ).select_related("question_version", "form_progress")
    assert answers.exists()
    assert all(
        answer.question_version.saved_at < answer.form_progress.start_time
        for answer in answers
    )

    forms = [item.child for item in course.viewable_collection_items()]
    assert (
        identities_that_read_as_test_data(
            User.objects.filter(email__in=EMAILS),
            Cohort.objects.filter(name__in=[C1_NAME, C2_NAME]),
            courses=[course],
            forms=forms,
            form_questions=questions,
        )
        == []
    )
    titles = [course.title, course.description] + [form.title for form in forms]
    assert [t for t in titles if SCENARIO_WORDS.search(t)] == []

    sittings = {
        sitting.form.slug: sitting
        for sitting in FormProgress.objects.filter(user__email=L4.email).select_related(
            "form"
        )
    }
    assert set(sittings) == {QUIZ_E.slug, QUIZ_F.slug, QUIZ_G.slug}
    disturbed = cast(
        PaperCallout,
        quiz_attempt_paper_context(sittings[QUIZ_E.slug])["paper_callout"],
    )
    assert (disturbed.lead.state, len(disturbed.details)) == ("disturbed_fail", 1)
    outdated = cast(
        PaperCallout,
        quiz_attempt_paper_context(sittings[QUIZ_F.slug])["paper_callout"],
    )
    assert (outdated.lead.state, len(outdated.details)) == ("score_outdated", 2)
    changed_mark = sittings[QUIZ_G.slug]
    assert changed_mark.quiz_pass_percentage == 70
    assert changed_mark.form.quiz_pass_percentage == 50

    before = _row_counts()
    call_command(COMMAND)
    assert _row_counts() == before

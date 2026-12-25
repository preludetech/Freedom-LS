"""The mark-moderation seeder builds the course, sittings and staff, once."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.models import (
    Form,
    FormProgress,
    FormQuestion,
    FormQuestionVersion,
    MarkModeration,
    QuestionOption,
)
from freedom_ls.form_engine.queries import quiz_verdict
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_progress.mark_moderation import moderate_mark
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment

# The command reads records that on-commit receivers create mid-run, so the
# test database must really commit.
pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.dev_tooling]

LEARNER_EMAIL = "mara.jacobs@yourbrand.test"
PASSER_EMAIL = "pieter.venter@yourbrand.test"
SELF_MODERATOR_EMAIL = "sam.khumalo@yourbrand.test"
FRESH_EMAIL = "fiona.ferreira@yourbrand.test"
COURSE_SLUG = "private-pilot-ground-theory"
COHORT_NAME = "Private Pilot Theory Cohort"


@pytest.fixture
def seeded(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(email="demodev@email.com", is_superuser=True, site=site)
    call_command("qa_create_mark_moderation_scenario")
    return site


def _sitting(email: str) -> FormProgress:
    sitting: FormProgress = FormProgress.objects.get(
        course_attempt__course_progress__learner__user__email=email
    )
    return sitting


def _active_roles(email: str) -> set[str]:
    return set(
        ObjectRoleAssignment.objects.filter(
            user__email=email, is_active=True
        ).values_list("role", flat=True)
    )


def _row_counts() -> dict[str, int]:
    return {
        "FormProgress": FormProgress.objects.count(),
        "ObjectRoleAssignment": ObjectRoleAssignment.objects.count(),
        "Course": Course.objects.count(),
        "Cohort": Cohort.objects.count(),
        "Form": Form.objects.count(),
        "Topic": Topic.objects.count(),
        "FormQuestionVersion": FormQuestionVersion.unfiltered.count(),
        "User": User.objects.count(),
    }


def test_the_seed_builds_the_course_sittings_and_staff_once(seeded: Site) -> None:
    failed = _sitting(LEARNER_EMAIL)
    assert failed.scores is not None
    assert (failed.scores["score"], failed.scores["max_score"]) == (3, 5)
    assert failed.form.quiz_pass_percentage == 80
    assert failed.passed() is False

    passed = _sitting(PASSER_EMAIL)
    assert passed.scores is not None
    assert (passed.scores["score"], passed.scores["max_score"]) == (4, 5)
    assert passed.passed() is True

    fresh = _sitting(FRESH_EMAIL)
    assert fresh.scores == {"score": 3, "max_score": 5}
    assert fresh.moderated_scores is None
    assert fresh.passed() is False

    course = Course.objects.get(slug=COURSE_SLUG)
    kinds = [type(item).__name__ for item in course.viewable_items()]
    assert kinds == ["Topic", "Form", "Topic"]

    cohort = Cohort.objects.get(name=COHORT_NAME)
    emails = set(
        cohort.cohortmembership_set.values_list("learner__user__email", flat=True)
    )
    assert emails == {LEARNER_EMAIL, PASSER_EMAIL, SELF_MODERATOR_EMAIL, FRESH_EMAIL}

    assert list(
        ObjectRoleAssignment.objects.filter(
            user__email="moses.banda@yourbrand.test", is_active=True
        ).values_list("role", flat=True)
    ) == ["mark_moderator"]
    assert _active_roles("quentin.abrahams@yourbrand.test") == {
        "question_bank_viewer",
        "cohort_viewer",
    }
    assert _active_roles("nora.petersen@yourbrand.test") == {"cohort_viewer"}
    assert _active_roles(SELF_MODERATOR_EMAIL) == {"mark_moderator"}
    assert _sitting(SELF_MODERATOR_EMAIL).scores == {"score": 3, "max_score": 5}

    versions = list(FormQuestionVersion.unfiltered.all())
    sittings = list(FormProgress.objects.all())
    assert versions
    assert sittings
    assert all(
        version.saved_at < sitting.start_time
        for version in versions
        for sitting in sittings
    )

    forms = Form.objects.filter(
        pk__in=[item.child.pk for item in course.viewable_collection_items()]
    )
    topics = Topic.objects.filter(
        pk__in=[item.child.pk for item in course.viewable_collection_items()]
    )
    assert (
        identities_that_read_as_test_data(
            User.objects.filter(email__endswith="@yourbrand.test"),
            Cohort.objects.filter(name=COHORT_NAME),
            courses=[course],
            topics=topics,
            forms=forms,
            form_questions=FormQuestion.objects.filter(form_page__form__in=forms),
        )
        == []
    )
    option_texts = QuestionOption.objects.filter(
        question__form_page__form__in=forms
    ).values_list("text", flat=True)
    assert not [text for text in option_texts if "Rockets" in text]
    assert not [form.title for form in forms if "Moderation" in form.title]
    assert not [
        page.title
        for form in forms
        for page in form.pages.all()
        if "Quiz M" in page.title
    ]

    before = _row_counts()
    call_command("qa_create_mark_moderation_scenario")
    assert _row_counts() == before


def test_a_rerun_clears_the_fresh_learners_mark_moderations_in_place(
    seeded: Site,
) -> None:
    sitting = _sitting(FRESH_EMAIL)
    question = FormQuestion.objects.get(
        form_page__form=sitting.form, question__startswith="Which word confirms"
    )
    moderate_mark(
        sitting=sitting,
        question=question,
        awarded=True,
        moderator=User.objects.get(email="moses.banda@yourbrand.test"),
        reason="Accepted as correct",
        expected_current_id=None,
    )

    call_command("qa_create_mark_moderation_scenario")

    reset = _sitting(FRESH_EMAIL)
    assert reset.pk == sitting.pk
    assert not MarkModeration.objects.filter(form_progress=reset).exists()
    assert reset.moderated_scores is None
    assert quiz_verdict(reset.form, reset) is False

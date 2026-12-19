"""The question types seed builds one quiz with each question type and is safe to run twice."""

import re

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormQuestion,
    QuestionOption,
    QuestionType,
)
from freedom_ls.learner_management.models import LearnerCourseRegistration
from freedom_ls.qa_helpers.management.commands import (
    qa_create_form_question_types as seed,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def seeded_site(mock_site_context: Site) -> Site:
    site: Site = mock_site_context
    UserFactory(email=seed.LEARNER_EMAIL, superuser=True)
    call_command("qa_create_form_question_types", site.name)
    call_command("qa_create_form_question_types", site.name)
    return site


def test_the_form_holds_one_question_of_each_type(seeded_site: Site) -> None:
    questions = FormQuestion.objects.filter(
        form_page__form__slug=seed.FORM_SLUG
    ).order_by("order")

    assert [q.type for q in questions] == [
        QuestionType.MULTIPLE_CHOICE,
        QuestionType.CHECKBOXES,
        QuestionType.SHORT_TEXT,
        QuestionType.LONG_TEXT,
    ]


def test_a_second_run_makes_no_new_rows(seeded_site: Site) -> None:
    assert Course.objects.filter(slug=seed.COURSE_SLUG).count() == 1
    assert Form.objects.filter(slug=seed.FORM_SLUG).count() == 1
    assert FormPage.objects.filter(form__slug=seed.FORM_SLUG).count() == 1
    assert (
        FormQuestion.objects.filter(form_page__form__slug=seed.FORM_SLUG).count() == 4
    )
    assert (
        QuestionOption.objects.filter(
            question__form_page__form__slug=seed.FORM_SLUG
        ).count()
        == 6
    )
    assert Course.objects.get(slug=seed.COURSE_SLUG).items.count() == 1
    assert (
        LearnerCourseRegistration.objects.filter(course__slug=seed.COURSE_SLUG).count()
        == 1
    )


def test_nothing_the_seed_created_reads_as_test_data(seeded_site: Site) -> None:
    courses = Course.objects.filter(slug=seed.COURSE_SLUG)
    forms = Form.objects.filter(slug=seed.FORM_SLUG)
    questions = FormQuestion.objects.filter(form_page__form__in=forms)
    pages = FormPage.objects.filter(form__in=forms)
    options = QuestionOption.objects.filter(question__in=questions)

    assert (
        identities_that_read_as_test_data(
            [], courses=courses, forms=forms, form_questions=questions
        )
        == []
    )
    leftovers = [
        text
        for text in (
            *(p.title for p in pages),
            *(p.slug for p in pages),
            *(o.text for o in options),
        )
        if re.search(r"QA|qa-|option [A-C]\b|MC ", text)
    ]
    assert leftovers == []

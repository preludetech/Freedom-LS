"""save_missing_question_versions gives each unversioned question one first version."""

import pytest

from django.contrib.sites.models import Site

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormQuestion,
    FormQuestionVersion,
    save_question_version,
)
from freedom_ls.qa_helpers.question_versions import save_missing_question_versions

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def form(mock_site_context: Site) -> Form:
    form: Form = FormFactory(site=mock_site_context)
    return form


@pytest.fixture
def question(form: Form) -> FormQuestion:
    page = FormPageFactory(form=form, site=form.site)
    question: FormQuestion = FormQuestionFactory(form_page=page, site=form.site)
    return question


def _versions(question: FormQuestion) -> int:
    return FormQuestionVersion.unfiltered.filter(question=question).count()


def test_a_question_with_no_version_gains_one(
    form: Form, question: FormQuestion
) -> None:
    save_missing_question_versions(form)

    assert _versions(question) == 1


def test_a_question_with_a_version_gains_no_second(
    form: Form, question: FormQuestion
) -> None:
    save_question_version(question, list(question.options.all()), "")

    save_missing_question_versions(form)

    assert _versions(question) == 1


def test_a_commit_is_recorded_on_the_version(
    form: Form, question: FormQuestion
) -> None:
    save_missing_question_versions(form, "a" * 40)

    version = FormQuestionVersion.unfiltered.get(question=question)
    assert version.source_commit == "a" * 40


def test_no_commit_records_an_empty_one(form: Form, question: FormQuestion) -> None:
    save_missing_question_versions(form)

    version = FormQuestionVersion.unfiltered.get(question=question)
    assert version.source_commit == ""

"""Factories for form_engine models."""

from collections.abc import Callable, Mapping
from unittest import mock
from uuid import UUID

import factory

from django.core.files.base import ContentFile
from django.utils import timezone
from django.utils.text import slugify

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.form_engine import served_paper as served_paper_module
from freedom_ls.form_engine.conditions import ServedPage, ServedPaper
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormDeclaration,
    FormPage,
    FormProgress,
    FormQuestion,
    FormStrategy,
    MarkModeration,
    QuestionAnswer,
    QuestionAnswerFile,
    QuestionOption,
)
from freedom_ls.form_engine.served_paper import build_served_paper, new_seed
from freedom_ls.site_aware_models.factories import SiteAwareFactory


class FormFactory(SiteAwareFactory):
    """Factory for Form model."""

    class Meta:
        model = Form

    title = factory.Sequence(lambda n: f"Form {n}")
    slug = factory.LazyAttribute(lambda obj: slugify(obj.title))
    strategy = FormStrategy.CATEGORY_VALUE_SUM
    file_path = ""


class FormPageFactory(SiteAwareFactory):
    """Factory for FormPage model."""

    class Meta:
        model = FormPage

    form = factory.SubFactory(FormFactory)
    title = factory.Sequence(lambda n: f"Form Page {n}")
    slug = factory.LazyAttribute(lambda obj: slugify(obj.title))
    order = factory.Sequence(lambda n: n)
    file_path = ""


class FormContentFactory(SiteAwareFactory):
    """Factory for FormContent model."""

    class Meta:
        model = FormContent

    form_page = factory.SubFactory(FormPageFactory)
    content = factory.Faker("paragraph")
    order = factory.Sequence(lambda n: n)
    file_path = ""


class FormQuestionFactory(SiteAwareFactory):
    """Factory for FormQuestion model."""

    class Meta:
        model = FormQuestion

    form_page = factory.SubFactory(FormPageFactory)
    question = factory.Faker("sentence")
    type = "multiple_choice"
    order = factory.Sequence(lambda n: n)
    file_path = ""


class QuestionOptionFactory(SiteAwareFactory):
    """Factory for QuestionOption model."""

    class Meta:
        model = QuestionOption

    question = factory.SubFactory(FormQuestionFactory)
    text = factory.Faker("word")
    value = "1"
    order = factory.Sequence(lambda n: n)
    correct = False


class FormProgressFactory(SiteAwareFactory):
    """Factory for creating FormProgress instances."""

    class Meta:
        model = FormProgress

    user = factory.SubFactory(UserFactory)
    form = factory.SubFactory(FormFactory)


class FormDeclarationFactory(SiteAwareFactory):
    """Factory for creating FormDeclaration instances."""

    class Meta:
        model = FormDeclaration

    form_progress = factory.SubFactory(FormProgressFactory)
    declaration_text = "I declare that I am completing this quiz myself."
    typed_name = factory.Sequence(lambda n: f"Learner Name {n}")


class MarkModerationFactory(SiteAwareFactory):
    """Factory for creating MarkModeration instances."""

    class Meta:
        model = MarkModeration

    form_progress = factory.SubFactory(
        FormProgressFactory,
        form__strategy=FormStrategy.QUIZ,
        completed_time=factory.LazyFunction(timezone.now),
    )
    question = factory.SubFactory(
        FormQuestionFactory,
        form_page__form=factory.SelfAttribute("...form_progress.form"),
    )
    awarded = True
    system_mark = False
    moderator = factory.SubFactory(UserFactory)
    moderator_label = factory.LazyAttribute(lambda o: o.moderator.display_name)
    reason = "The marker overlooked a correct answer."


class QuestionAnswerFactory(SiteAwareFactory):
    """Factory for creating QuestionAnswer instances."""

    class Meta:
        model = QuestionAnswer

    form_progress = factory.SubFactory(FormProgressFactory)
    question = factory.SubFactory(FormQuestionFactory)


class QuestionAnswerFileFactory(SiteAwareFactory):
    """Factory for creating QuestionAnswerFile instances."""

    class Meta:
        model = QuestionAnswerFile

    answer = factory.SubFactory(QuestionAnswerFactory)
    original_filename = "scan.png"
    file = factory.LazyAttribute(
        lambda obj: ContentFile(b"stored bytes", name="file.jpg")
    )


def served_paper_of(
    pages: list[tuple[FormPage, list[FormContent | FormQuestion]]],
    options: dict[FormQuestion, list[QuestionOption]] | None = None,
) -> ServedPaper:
    """A served paper holding exactly these pages, children and options, in this order."""
    served_pages: list[ServedPage] = [
        {"id": str(page.id), "children": [str(child.id) for child in children]}
        for page, children in pages
    ]
    served_options = {
        str(question.id): [str(option.id) for option in question_options]
        for question, question_options in (options or {}).items()
    }
    return {
        "seed": new_seed(),
        "pages": served_pages,
        "options": served_options,
    }


SEED_SEARCH_LIMIT = 1000


def seed_serving(
    form: Form,
    wanted: Callable[[ServedPaper], bool],
    served_counts: Mapping[UUID, int] | None = None,
) -> int:
    """The first seed whose served paper for `form` satisfies `wanted`.

    `random.shuffle` output is not stable across Python versions, so a test that
    needs a particular shuffled layout searches for a seed that gives it rather
    than hard-coding one.
    """
    for seed in range(SEED_SEARCH_LIMIT):
        with mock.patch.object(served_paper_module, "new_seed", return_value=seed):
            if wanted(build_served_paper(form, served_counts)):
                return seed
    raise AssertionError(
        f"no seed below {SEED_SEARCH_LIMIT} serves {form} the paper the test wants"
    )


def served_papers_over_seeds(
    form: Form, seeds: range, served_counts: Mapping[UUID, int] | None = None
) -> list[ServedPaper]:
    """The paper `form` serves for each seed, in seed order."""
    papers: list[ServedPaper] = []
    for seed in seeds:
        with mock.patch.object(served_paper_module, "new_seed", return_value=seed):
            papers.append(build_served_paper(form, served_counts))
    return papers

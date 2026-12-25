"""The seed-owned courses build once, hold the rows the seeds rely on, and retire
as one set."""

from __future__ import annotations

from datetime import datetime
from typing import cast

import djclick as click
import pytest

from django.contrib.sites.models import Site
from django.db.models import Model

from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    Topic,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormQuestion,
    FormQuestionVersion,
    QuestionOption,
)
from freedom_ls.qa_helpers.retirement import course_rows
from freedom_ls.qa_helpers.retirement_content import (
    OPTION_TO_RETIRE_ID,
    QUESTION_TO_RETIRE_ID,
    STACK_HEIGHT_QUESTION_ID,
    TOPIC_TO_RETIRE_ID,
    SeedOwnedContent,
    apply_shared_retirement,
    build_seed_owned_content,
)
from freedom_ls.tests.factories import SiteFactory

pytestmark = [pytest.mark.dev_tooling, pytest.mark.django_db]


@pytest.fixture
def content(mock_site_context: Site) -> SeedOwnedContent:
    return build_seed_owned_content(mock_site_context)


def _retired_ats(rows: list[Model]) -> set[datetime | None]:
    return {type(row)._base_manager.get(pk=row.pk).retired_at for row in rows}


def _under(content: SeedOwnedContent, *courses: Course) -> list[Model]:
    return [
        row
        for course in courses
        for queryset in course_rows(course).rows
        for row in queryset
    ]


def test_a_build_makes_the_seed_owned_courses_once_on_one_site(
    mock_site_context: Site,
) -> None:
    content = build_seed_owned_content(mock_site_context)

    unversioned = FormQuestion._base_manager.exclude(
        pk__in=FormQuestionVersion.unfiltered.values("question_id")
    )
    assert unversioned.count() == 0
    items = ContentCollectionItem._base_manager.filter(
        collection_id=content.course_three.pk
    )
    assert items.count() == 7
    assert Topic._base_manager.filter(pk__in=items.values("child_id")).count() == 6
    assert Form._base_manager.filter(pk__in=items.values("child_id")).count() == 1
    titles = [
        *Course._base_manager.values_list("title", flat=True),
        *Topic._base_manager.values_list("title", flat=True),
        *Form._base_manager.values_list("title", flat=True),
    ]
    assert [title for title in titles if "QA" in title or "Retire" in title] == []

    build_seed_owned_content(mock_site_context)

    expected: dict[type[Model], int] = {
        Course: 3,
        Topic: 11,
        Form: 3,
        FormPage: 3,
        FormQuestion: 6,
        QuestionOption: 15,
        ContentCollectionItem: 14,
        FormQuestionVersion: 6,
    }
    assert {model: model._base_manager.count() for model in expected} == expected

    other_site = cast(Site, SiteFactory(name="Other", domain="other.test"))
    with pytest.raises(click.ClickException) as raised:
        build_seed_owned_content(other_site)
    assert content.course_one.site.name in raised.value.message
    assert Course._base_manager.count() == 3


def test_the_shared_retirement_stamps_the_planned_rows_and_no_others(
    content: SeedOwnedContent,
) -> None:
    stamp = apply_shared_retirement(content)

    assert _retired_ats(_under(content, content.course_three)) == {stamp}
    assert Topic._base_manager.get(pk=TOPIC_TO_RETIRE_ID).retired_at == stamp
    question = FormQuestion._base_manager.get(pk=QUESTION_TO_RETIRE_ID)
    options = list(QuestionOption._base_manager.filter(question=question))
    assert _retired_ats([question, *options]) == {stamp}
    assert len(options) == 3
    assert QuestionOption._base_manager.get(pk=OPTION_TO_RETIRE_ID).retired_at == stamp
    assert (
        FormQuestion._base_manager.get(pk=STACK_HEIGHT_QUESTION_ID).retired_at is None
    )
    retired = [
        row
        for row in _under(content, content.course_one, content.course_two)
        if type(row)._base_manager.get(pk=row.pk).retired_at is not None
    ]
    assert sorted(type(row).__name__ for row in retired) == [
        "FormQuestion",
        "QuestionOption",
        "QuestionOption",
        "QuestionOption",
        "QuestionOption",
        "Topic",
    ]

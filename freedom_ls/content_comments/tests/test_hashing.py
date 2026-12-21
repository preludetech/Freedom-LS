"""Tests for the content hash."""

from __future__ import annotations

from datetime import timedelta

import pytest

from django.utils import timezone

from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.form_engine.factories import (
    FormContentFactory,
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import FormContent, FormQuestion

pytestmark = pytest.mark.django_db


def test_the_hash_is_a_sha256_hex_digest(mock_site_context):
    digest = content_hash(TopicFactory())

    assert len(digest) == 64
    int(digest, 16)


@pytest.mark.parametrize("factory", [TopicFactory, CourseFactory, CoursePartFactory])
def test_unchanged_content_hashes_the_same(mock_site_context, factory):
    anchor = factory()

    first = content_hash(anchor)
    anchor.refresh_from_db()

    assert content_hash(anchor) == first


@pytest.mark.parametrize("field", ["title", "subtitle", "description", "content"])
@pytest.mark.parametrize("factory", [TopicFactory, CourseFactory])
def test_changing_a_hashed_field_of_a_topic_or_course_changes_the_hash(
    mock_site_context, factory, field
):
    anchor = factory()
    before = content_hash(anchor)

    setattr(anchor, field, "Something else entirely")

    assert content_hash(anchor) != before


@pytest.mark.parametrize("field", ["title", "subtitle", "description"])
def test_changing_a_hashed_field_of_a_part_changes_the_hash(mock_site_context, field):
    part = CoursePartFactory()
    before = content_hash(part)

    setattr(part, field, "Something else entirely")

    assert content_hash(part) != before


def test_moving_text_between_fields_changes_the_hash(mock_site_context):
    topic = TopicFactory(title="ab", subtitle="c")
    before = content_hash(topic)

    topic.title, topic.subtitle = "a", "bc"

    assert content_hash(topic) != before


def test_a_slug_change_does_not_change_the_hash(mock_site_context):
    topic = TopicFactory()
    before = content_hash(topic)

    topic.slug = "another-slug"

    assert content_hash(topic) == before


def _quiz_page():
    form = FormFactory(title="Quiz")
    page = FormPageFactory(form=form, title="Page one", order=0)
    FormContentFactory(form_page=page, content="Read this first", order=0)
    question = FormQuestionFactory(form_page=page, question="Which?", order=1)
    option = QuestionOptionFactory(question=question, text="Alpha", correct=True)
    return form, page, question, option


def _fresh(model):
    return type(model).objects.get(pk=model.pk)


@pytest.mark.parametrize("anchor_of", [lambda quiz: quiz[0], lambda quiz: quiz[1]])
def test_unchanged_form_content_hashes_the_same(mock_site_context, anchor_of):
    quiz = _quiz_page()
    first = content_hash(anchor_of(quiz))

    assert content_hash(_fresh(anchor_of(quiz))) == first


@pytest.mark.parametrize(
    ("model_index", "field", "value"),
    [
        (2, "question", "Which one?"),
        (2, "explanation", "Because."),
        (2, "type", "free_text"),
        (2, "required", False),
        (3, "text", "Beta"),
        (3, "correct", False),
    ],
    ids=[
        "question text",
        "explanation",
        "question type",
        "required",
        "option text",
        "option correct",
    ],
)
@pytest.mark.parametrize("anchor_index", [0, 1], ids=["form", "page"])
def test_changing_what_a_form_page_shows_changes_the_hash(
    mock_site_context, anchor_index, model_index, field, value
):
    quiz = _quiz_page()
    before = content_hash(quiz[anchor_index])
    changed = quiz[model_index]
    setattr(changed, field, value)
    changed.save()

    assert content_hash(_fresh(quiz[anchor_index])) != before


def test_changing_a_text_item_changes_the_page_hash(mock_site_context):
    _form, page, *_ = _quiz_page()
    before = content_hash(page)
    FormContent.objects.filter(form_page=page).update(content="Rewritten")

    assert content_hash(_fresh(page)) != before


def test_a_page_change_moves_the_hash_of_its_form(mock_site_context):
    form, page, *_ = _quiz_page()
    before = content_hash(form)
    page.title = "Renamed"
    page.save()

    assert content_hash(_fresh(form)) != before


def test_retiring_a_question_changes_the_hash_but_the_retirement_time_does_not(
    mock_site_context,
):
    form, _page, question, _option = _quiz_page()
    before = content_hash(form)
    question.retired_at = timezone.now()
    question.save()
    retired = content_hash(_fresh(form))
    FormQuestion.objects.filter(pk=question.pk).update(
        retired_at=timezone.now() + timedelta(days=1)
    )

    assert retired != before
    assert content_hash(_fresh(form)) == retired


def test_equal_orders_never_change_the_hash(mock_site_context):
    form = FormFactory()
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(form_page=page, order=0)
    for text in ("One", "Two", "Three"):
        QuestionOptionFactory(question=question, text=text, order=0)
    first = content_hash(form)

    assert {content_hash(_fresh(form)) for _ in range(5)} == {first}

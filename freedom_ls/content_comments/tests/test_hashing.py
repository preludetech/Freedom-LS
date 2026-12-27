"""Tests for the content hash."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from django.contrib.sites.models import Site
from django.utils import timezone

from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_engine.factories import (
    CourseCategoryFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.management.commands.content_save import (
    save_content_to_db,
)
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.factories import (
    FormContentFactory,
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    FormStrategy,
    QuestionOption,
)
from freedom_ls.site_aware_models.tests.site_context import drop_ambient_request

pytestmark = pytest.mark.django_db


def test_the_hash_is_a_sha256_hex_digest(mock_site_context):
    digest = content_hash(TopicFactory())

    assert len(digest) == 64
    int(digest, 16)


@pytest.mark.parametrize("factory", [TopicFactory, CourseFactory])
def test_unchanged_content_hashes_the_same(mock_site_context, factory):
    anchor = factory()

    first = content_hash(anchor)
    anchor.refresh_from_db()

    assert content_hash(anchor) == first


def _unhashed_changes(
    anchor: Course | Topic | Form, changes: list[tuple[str, object]]
) -> list[str]:
    """The fields whose new value, set in memory, leaves the hash as it was."""
    unhashed = []
    for field, value in changes:
        before = content_hash(anchor)
        setattr(anchor, field, value)
        if content_hash(anchor) == before:
            unhashed.append(f"{type(anchor).__name__}.{field}")
    return unhashed


def test_changing_a_hashed_field_of_a_topic_or_course_changes_the_hash(
    mock_site_context,
):
    changes: list[tuple[str, object]] = [
        (field, "Something else entirely")
        for field in ("title", "subtitle", "description", "content")
    ]

    unhashed = _unhashed_changes(TopicFactory(), changes) + _unhashed_changes(
        CourseFactory(), changes
    )

    assert unhashed == []


def test_changing_a_detail_the_course_page_shows_changes_the_hash(mock_site_context):
    changes: list[tuple[str, object]] = [
        ("dashboard_category", CourseCategoryFactory()),
        ("learning_outcomes", ["Give feedback"]),
        ("difficulty", "advanced"),
        ("estimated_duration", timedelta(hours=9)),
        ("time_limit_days", 9),
        ("price_kind", "free"),
        ("price_amount", Decimal("9.5")),
        ("price_sale_amount", Decimal("8.5")),
        ("price_sale_ends_on", date(2030, 1, 1)),
        ("price_low_amount", Decimal("7.5")),
        ("price_high_amount", Decimal("10.5")),
        ("price_currency", "ZAR"),
        ("price_tax_note", "Including VAT"),
    ]

    assert _unhashed_changes(CourseFactory(), changes) == []


def test_a_price_hashes_the_same_before_and_after_it_is_stored(mock_site_context):
    course = CourseFactory(
        price_kind="fixed", price_amount=Decimal("49"), price_currency="USD"
    )

    assert content_hash(_fresh(course)) == content_hash(course)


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


def _unhashed_saves(
    anchor: Form | FormPage,
    changes: list[tuple[FormQuestion | QuestionOption, str, object]],
) -> list[str]:
    """The saved changes that leave the anchor's hash as it was."""
    unhashed = []
    for changed, field, value in changes:
        before = content_hash(_fresh(anchor))
        setattr(changed, field, value)
        changed.save()
        if content_hash(_fresh(anchor)) == before:
            unhashed.append(f"{type(changed).__name__}.{field}")
    return unhashed


@pytest.mark.parametrize("anchor_index", [0, 1], ids=["form", "page"])
def test_changing_what_a_form_page_shows_changes_the_hash(
    mock_site_context, anchor_index
):
    form, page, question, option = _quiz_page()
    changes: list[tuple[FormQuestion | QuestionOption, str, object]] = [
        (question, "question", "Which one?"),
        (question, "explanation", "Because."),
        (question, "type", "free_text"),
        (question, "required", False),
        (option, "text", "Beta"),
        (option, "correct", False),
    ]

    assert _unhashed_saves((form, page)[anchor_index], changes) == []


def test_changing_a_quiz_setting_changes_the_hash(mock_site_context):
    changes: list[tuple[str, object]] = [
        ("quiz_pass_percentage", 99),
        ("time_limit_minutes", 99),
        ("max_attempts", 9),
        ("retry_wait_minutes", [9]),
        ("quiz_show_incorrect", True),
        ("submit_on_exit", True),
        ("disturbance", "auto_fail"),
        ("shuffle_pages", True),
        ("shuffle_questions", True),
        ("shuffle_options", True),
    ]

    assert _unhashed_changes(FormFactory(strategy=FormStrategy.QUIZ), changes) == []


@pytest.mark.parametrize("anchor_index", [0, 1], ids=["form", "page"])
def test_changing_a_pages_draw_or_condition_changes_the_hash(
    mock_site_context, anchor_index
):
    form, page, _question, _option = _quiz_page()
    earlier = FormQuestionFactory(
        form_page=FormPageFactory(form=form, order=1), question="Do you manage people?"
    )
    anchor = (form, page)[anchor_index]
    hashes = [content_hash(_fresh(anchor))]

    page.draw = 1
    page.save()
    hashes.append(content_hash(_fresh(anchor)))
    page.condition_option = QuestionOptionFactory(question=earlier, text="Yes")
    page.save()
    hashes.append(content_hash(_fresh(anchor)))
    earlier.question = "Do you lead a team?"
    earlier.save()
    hashes.append(content_hash(_fresh(anchor)))

    assert len(set(hashes)) == len(hashes)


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


TOPIC_UUID = "60000000-0000-0000-0000-000000000010"
FORM_UUID = "60000000-0000-0000-0000-000000000001"


def _write_source(root: Path, topic_body: str, question: str) -> None:
    (root / "topic.md").write_text(
        f"---\ncontent_type: TOPIC\ntitle: T\nuuid: {TOPIC_UUID}\n---\n\n{topic_body}\n"
    )
    form_dir = root / "form"
    form_dir.mkdir(exist_ok=True)
    (form_dir / "form.md").write_text(
        f"---\ncontent_type: FORM\nstrategy: QUIZ\ntitle: F\nquiz_show_incorrect: true\nquiz_pass_percentage: 70\nuuid: {FORM_UUID}\n---\n"
    )
    (form_dir / "1. page.yaml").write_text(
        "---\ncontent_type: FORM_PAGE\ntitle: P\n"
        "uuid: 60000000-0000-0000-0000-000000000002\n---\n"
        f"question: {question}\ntype: short_text\nrequired: true\n"
        "uuid: 60000000-0000-0000-0000-000000000003\n"
    )


def _saved_hashes(root: Path) -> tuple[str, str]:
    drop_ambient_request()
    save_content_to_db(root, Site.objects.get_current().name)
    topic = Topic.objects.get(pk=TOPIC_UUID)
    form = Form.objects.get(pk=FORM_UUID)
    return content_hash(topic), content_hash(form)


def test_a_content_save_over_unchanged_source_keeps_the_hashes_and_a_changed_one_moves_them(
    mock_site_context, tmp_path
):
    _write_source(tmp_path, "Body.", "Q?")
    first = _saved_hashes(tmp_path)

    assert _saved_hashes(tmp_path) == first

    _write_source(tmp_path, "Body.", "A different question?")
    changed_form = _saved_hashes(tmp_path)
    assert changed_form[0] == first[0]
    assert changed_form[1] != first[1]

    _write_source(tmp_path, "A different body.", "A different question?")
    changed_topic = _saved_hashes(tmp_path)
    assert changed_topic[0] != first[0]

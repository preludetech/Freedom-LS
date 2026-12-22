"""The seeded courses build once, carry the settings flows rely on and read as real."""

from __future__ import annotations

from datetime import time, timedelta

import pytest

from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    CourseReferencePart,
    File,
    Topic,
)
from freedom_ls.dev_tools.demo_organisations import ensure_northwind_logistics
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    FormQuestionVersion,
    FormStrategy,
    save_question_version,
)
from freedom_ls.learner_progress.learning_time import (
    part_minimum_seconds,
    quiz_minimum_seconds,
    topic_minimum_seconds,
)
from freedom_ls.qa_helpers.question_versions import save_missing_question_versions
from freedom_ls.qa_helpers.seeded_courses import (
    ASSESSMENT_INTEGRITY_DEFAULT_QUIZ,
    ASSESSMENT_INTEGRITY_OWN_QUIZ,
    ASSESSMENT_INTEGRITY_TOPIC,
    HAZARDOUS_GOODS_QUIZ,
    HAZARDOUS_GOODS_TOPIC,
    LOADING_DOCK_SLUG,
    SHIPPING_DOCUMENTS_QUIZ,
    SHIPPING_DOCUMENTS_TOPIC,
    STOCK_COUNTING_QUIZ,
    STOCK_COUNTING_TOPIC,
    ensure_assessment_integrity_course,
    ensure_delivery_schedules_course,
    ensure_forklift_refresher_course,
    ensure_hazardous_goods_course,
    ensure_loading_dock_course,
    ensure_receiving_goods_course,
    ensure_safe_lifting_course,
    ensure_safety_programme_application_course,
    ensure_shipping_documents_course,
    ensure_stock_counting_course,
    ensure_warehouse_induction_course,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


def _placements(collection: Course | CoursePart) -> list[ContentCollectionItem]:
    return list(
        ContentCollectionItem.objects.filter(
            collection_id=collection.pk, site=collection.site
        ).order_by("order")
    )


def _child(item: ContentCollectionItem) -> Topic | CoursePart | Form:
    child = item.child
    assert isinstance(child, Topic | CoursePart | Form)
    return child


def _child_part(item: ContentCollectionItem) -> CoursePart:
    child = item.child
    assert isinstance(child, CoursePart)
    return child


def _due(item: ContentCollectionItem) -> tuple[int | None, time | None]:
    return item.due_days_after_registration, item.due_time


def test_warehouse_induction_built_twice_is_one_course_with_three_parts(
    mock_site_context,
):
    course = ensure_warehouse_induction_course(mock_site_context)
    again = ensure_warehouse_induction_course(mock_site_context)

    assert again.pk == course.pk
    assert Course.objects.filter(slug="warehouse-induction").count() == 1
    assert course.title == "Warehouse Induction"
    assert course.time_limit_days == 90
    assert [o.slug for o in course.organisations.all()] == [YOUR_BRAND_SLUG]
    parts = [_child(item) for item in _placements(course)]
    assert [part.title for part in parts] == [
        "Getting Started",
        "Core Concepts",
        "Wrapping Up",
    ]
    assert CoursePart.objects.count() == 3


def test_warehouse_induction_items_carry_their_due_settings(mock_site_context):
    course = ensure_warehouse_induction_course(mock_site_context)
    ensure_warehouse_induction_course(mock_site_context)

    due = {
        _child(item).title: _due(item)
        for part_item in _placements(course)
        for item in _placements(_child_part(part_item))
    }

    assert due == {
        "Welcome": (3, None),
        "What to Expect": (7, None),
        "Key Ideas": (14, time(17, 0)),
        "Going Deeper": (None, None),
        "Knowledge Check": (21, None),
        "Summary": (None, None),
        "Course Feedback": (30, None),
    }
    assert ContentCollectionItem.objects.count() == 10


def test_warehouse_induction_quiz_has_a_pass_mark_and_explained_questions(
    mock_site_context,
):
    ensure_warehouse_induction_course(mock_site_context)
    ensure_warehouse_induction_course(mock_site_context)

    quiz = Form.objects.get(title="Knowledge Check")
    questions = FormQuestion.objects.filter(form_page__form=quiz)

    assert quiz.strategy == FormStrategy.QUIZ
    assert quiz.quiz_pass_percentage == 80
    assert quiz.quiz_show_incorrect is True
    assert questions.count() == 3
    assert all(question.explanation for question in questions)
    assert all(
        question.options.filter(correct=True).count() == 1 for question in questions
    )
    assert Form.objects.get(title="Course Feedback").strategy == FormStrategy.UNSCORED


def test_warehouse_induction_quiz_questions_have_saved_versions(mock_site_context):
    ensure_warehouse_induction_course(mock_site_context)
    quiz = Form.objects.get(title="Knowledge Check")

    versions_before = _version_count(quiz)
    save_missing_question_versions(quiz)

    assert versions_before == 3
    assert _version_count(quiz) == 3


def test_a_rebuild_saves_a_new_version_when_a_question_differs_from_its_latest(
    mock_site_context,
):
    ensure_warehouse_induction_course(mock_site_context)
    question = FormQuestion.objects.filter(
        form_page__form__title="Knowledge Check"
    ).order_by("pk")[0]
    seeded_text = question.question
    question.question = "Wording from an older seed"
    question.save()
    save_question_version(question, list(question.options.all()), "")

    ensure_warehouse_induction_course(mock_site_context)

    latest = FormQuestionVersion.unfiltered.filter(question=question).latest("number")
    assert latest.question_text == seeded_text


def test_a_rebuild_keeps_an_organisation_another_seed_opened_the_course_to(
    mock_site_context,
):
    course = ensure_delivery_schedules_course(mock_site_context)
    second = ensure_northwind_logistics(mock_site_context)
    course.organisations.add(second)

    ensure_delivery_schedules_course(mock_site_context)

    assert set(course.organisations.values_list("slug", flat=True)) == {
        YOUR_BRAND_SLUG,
        second.slug,
    }


def _version_count(form: Form) -> int:
    return FormQuestionVersion.unfiltered.filter(question__form_page__form=form).count()


def test_warehouse_induction_reads_as_real_content(mock_site_context):
    course = ensure_warehouse_induction_course(mock_site_context)

    assert (
        identities_that_read_as_test_data(
            users=[],
            courses=[course],
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )


def test_receiving_goods_built_twice_is_one_course_ending_with_a_topic(
    mock_site_context,
):
    course = ensure_receiving_goods_course(mock_site_context)
    again = ensure_receiving_goods_course(mock_site_context)

    assert again.pk == course.pk
    assert Course.objects.filter(slug="receiving-goods").count() == 1
    assert course.title == "Receiving Goods"
    assert [o.slug for o in course.organisations.all()] == [YOUR_BRAND_SLUG]
    children = [_child(item) for item in _placements(course)]
    assert [child.title for child in children] == [
        "Checking a delivery",
        "Recording damaged stock",
        "Delivery Feedback",
        "Signing for a delivery",
    ]
    assert isinstance(children[-1], Topic)
    assert ContentCollectionItem.objects.count() == 4
    assert File.objects.count() == 2


def test_receiving_goods_second_topic_shows_its_pictures_and_video(
    mock_site_context,
):
    course = ensure_receiving_goods_course(mock_site_context)
    ensure_receiving_goods_course(mock_site_context)
    topic = _child(_placements(course)[1])
    assert isinstance(topic, Topic)

    html = topic.rendered_content()

    assert html.count("<img") >= 2
    assert "Image not found" not in html
    assert "https://www.youtube.com/embed/IjfSA3kMQP0" in html
    for picture in File.objects.all():
        assert picture.file.url in html
        assert picture.file.size > 0


def test_receiving_goods_reads_as_real_content(mock_site_context):
    course = ensure_receiving_goods_course(mock_site_context)

    assert (
        identities_that_read_as_test_data(
            users=[],
            courses=[course],
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )


def test_delivery_schedules_built_twice_is_one_course_of_four_items(
    mock_site_context,
):
    course = ensure_delivery_schedules_course(mock_site_context)
    again = ensure_delivery_schedules_course(mock_site_context)

    assert again.pk == course.pk
    assert Course.objects.filter(slug="delivery-schedules").count() == 1
    assert course.title == "Reading Delivery Schedules"
    assert [o.slug for o in course.organisations.all()] == [YOUR_BRAND_SLUG]
    children = [_child(item) for item in _placements(course)]
    assert [child.title for child in children] == [
        "Delivery Windows",
        "Schedule Check",
        "Reading a Schedule Line",
        "Final Assessment",
    ]
    assert ContentCollectionItem.objects.count() == 4


def test_delivery_schedules_quizzes_carry_their_settings(mock_site_context):
    course = ensure_delivery_schedules_course(mock_site_context)
    ensure_delivery_schedules_course(mock_site_context)
    check, final = (
        _child(item) for item in _placements(course) if isinstance(_child(item), Form)
    )
    assert isinstance(check, Form)
    assert isinstance(final, Form)

    assert check.strategy == FormStrategy.QUIZ
    assert check.quiz_pass_percentage == 80
    assert check.quiz_show_incorrect is True
    assert check.max_attempts == 3
    assert check.retry_wait_minutes == [1, 2]
    page_sizes = [page.questions.count() for page in check.pages.order_by("order")]
    assert page_sizes == [3, 3]
    assert final.strategy == FormStrategy.QUIZ
    assert final.quiz_pass_percentage == 50
    assert final.quiz_show_incorrect is False


def test_delivery_schedules_reads_as_real_content(mock_site_context):
    course = ensure_delivery_schedules_course(mock_site_context)

    assert (
        identities_that_read_as_test_data(
            users=[],
            courses=[course],
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )


def test_safety_programme_built_twice_is_one_course_with_an_application_form(
    mock_site_context,
):
    course = ensure_safety_programme_application_course(mock_site_context)
    again = ensure_safety_programme_application_course(mock_site_context)

    assert again.pk == course.pk
    assert Course.objects.filter(slug="safety-programme").count() == 1
    assert course.title == "Safety Programme"
    assert course.access_config == {"access_type": "application_gated"}
    assert [o.slug for o in course.organisations.all()] == [YOUR_BRAND_SLUG]
    assert course.application_form is not None
    assert course.application_form.title == "Safety Programme Application"
    assert (
        FormQuestion.objects.filter(form_page__form=course.application_form).count()
        == 2
    )
    assert Form.objects.count() == 1
    assert Topic.objects.count() == 1
    assert ContentCollectionItem.objects.count() == 1


def test_safety_programme_reads_as_real_content(mock_site_context):
    course = ensure_safety_programme_application_course(mock_site_context)

    assert (
        identities_that_read_as_test_data(
            users=[],
            courses=[course],
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )


def test_forklift_refresher_built_twice_is_one_course_with_details_and_two_reference_parts(
    mock_site_context,
):
    course = ensure_forklift_refresher_course(mock_site_context)
    again = ensure_forklift_refresher_course(mock_site_context)

    assert again.pk == course.pk
    assert Course.objects.filter(slug="forklift-operator-refresher").count() == 1
    assert course.title == "Forklift Operator Refresher"
    assert course.subtitle
    assert course.description
    assert course.difficulty == "intermediate"
    assert course.estimated_duration == timedelta(minutes=45)
    assert course.icon == "notes"
    assert len(course.learning_outcomes) == 3
    assert [o.slug for o in course.organisations.all()] == [YOUR_BRAND_SLUG]
    assert [_child_part(i).title for i in _placements(course)] == ["Operating Safely"]
    assert CoursePart.objects.count() == 3
    assert CourseReferencePart.objects.count() == 2


def test_forklift_refresher_reference_parts_are_in_order(mock_site_context):
    course = ensure_forklift_refresher_course(mock_site_context)

    reference_parts = CourseReferencePart.objects.filter(course=course).order_by(
        "order"
    )

    assert [r.course_part.title for r in reference_parts] == [
        "Load Capacity Charts",
        "Pre-use Checklist",
    ]
    assert all(_placements(r.course_part) for r in reference_parts)


def test_forklift_refresher_topics_use_standard_markdown(mock_site_context):
    ensure_forklift_refresher_course(mock_site_context)

    content = "\n".join(t.content for t in Topic.objects.all())

    assert "\n## " in content
    assert "\n- " in content
    assert "\n> " in content
    assert "| --- |" in content or "|---|" in content


def test_forklift_refresher_reads_as_real_content(mock_site_context):
    course = ensure_forklift_refresher_course(mock_site_context)

    assert (
        identities_that_read_as_test_data(
            users=[],
            courses=[course],
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )


def test_safe_lifting_built_twice_is_one_course_with_each_minimum_set(
    mock_site_context,
):
    course = ensure_safe_lifting_course(mock_site_context)
    again = ensure_safe_lifting_course(mock_site_context)

    assert again.pk == course.pk
    assert course.title == "Safe Lifting at Work"
    assert Course.objects.filter(slug="safe-lifting-at-work").count() == 1
    assert CoursePart.objects.count() == 2
    assert Topic.objects.count() == 5
    assert Form.objects.count() == 1
    assert ContentCollectionItem.objects.count() == 8
    assert [type(item).__name__ for item in course.viewable_items()] == [
        "Topic",
        "Topic",
        "Topic",
        "Topic",
        "Topic",
        "Form",
    ]

    explicit, estimated, first, _last, read = course.viewable_items()[:5]
    total_part = CoursePart.objects.get(title="Lifting and Carrying")
    quiz_part = CoursePart.objects.get(title="Reporting and Review")
    assert topic_minimum_seconds(explicit) == 60
    assert topic_minimum_seconds(estimated) == estimated.estimated_learning_seconds > 60
    assert topic_minimum_seconds(first) is None
    assert part_minimum_seconds(course, total_part) == 120
    assert (
        part_minimum_seconds(course, quiz_part) == read.estimated_learning_seconds > 0
    )
    assert quiz_minimum_seconds(Form.objects.get()) == 240


def test_safe_lifting_reads_as_real_content(mock_site_context):
    course = ensure_safe_lifting_course(mock_site_context)

    assert (
        identities_that_read_as_test_data(
            users=[],
            courses=[course],
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )
    assert not any(
        "qa-mlt" in slug
        for slug in [
            *Topic.objects.values_list("slug", flat=True),
            *CoursePart.objects.values_list("slug", flat=True),
        ]
    )


def test_assessment_integrity_built_twice_is_one_course_with_two_declaration_quizzes(
    mock_site_context,
):
    course = ensure_assessment_integrity_course(mock_site_context)
    again = ensure_assessment_integrity_course(mock_site_context)

    assert again.pk == course.pk
    assert Course.objects.filter(slug="assessment-integrity").count() == 1
    assert Topic.objects.count() == 1
    assert Form.objects.count() == 2
    assert ContentCollectionItem.objects.count() == 3
    topic, own, default = course.viewable_items()
    assert topic.title == ASSESSMENT_INTEGRITY_TOPIC
    assert own.title == ASSESSMENT_INTEGRITY_OWN_QUIZ
    assert default.title == ASSESSMENT_INTEGRITY_DEFAULT_QUIZ
    for quiz in (own, default):
        assert quiz.strategy == FormStrategy.QUIZ
        assert quiz.requires_declaration is True
        assert quiz.quiz_pass_percentage == 50
        assert quiz.quiz_show_incorrect is True
    assert own.declaration_text != ""
    assert default.declaration_text == ""


def test_assessment_integrity_reads_as_real_content(mock_site_context):
    course = ensure_assessment_integrity_course(mock_site_context)

    assert (
        identities_that_read_as_test_data(
            users=[],
            courses=[course],
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )


def test_stock_counting_built_twice_is_one_course_with_a_fully_shuffled_quiz(
    mock_site_context,
):
    course = ensure_stock_counting_course(mock_site_context)
    again = ensure_stock_counting_course(mock_site_context)

    assert again.pk == course.pk
    assert Course.objects.filter(slug="stock-counting").count() == 1
    assert Topic.objects.count() == 1
    assert Form.objects.count() == 1
    assert ContentCollectionItem.objects.count() == 2
    topic, quiz = course.viewable_items()
    assert topic.title == STOCK_COUNTING_TOPIC
    assert quiz.title == STOCK_COUNTING_QUIZ
    assert quiz.strategy == FormStrategy.QUIZ
    assert quiz.shuffle_pages is True
    assert quiz.shuffle_questions is True
    assert quiz.shuffle_options is True
    assert FormPage.objects.filter(form=quiz).count() == 3


def test_stock_counting_reads_as_real_content(mock_site_context):
    course = ensure_stock_counting_course(mock_site_context)

    assert (
        identities_that_read_as_test_data(
            users=[],
            courses=[course],
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )


def test_shipping_documents_built_twice_is_one_course_with_two_drawing_pages(
    mock_site_context,
):
    course = ensure_shipping_documents_course(mock_site_context)
    again = ensure_shipping_documents_course(mock_site_context)

    assert again.pk == course.pk
    assert Course.objects.filter(slug="shipping-documents").count() == 1
    assert Topic.objects.count() == 1
    assert Form.objects.count() == 1
    assert ContentCollectionItem.objects.count() == 2
    assert FormPage.objects.count() == 2
    assert FormQuestion.objects.count() == 12
    assert FormContent.objects.count() == 3
    topic, quiz = course.viewable_items()
    assert topic.title == SHIPPING_DOCUMENTS_TOPIC
    assert quiz.title == SHIPPING_DOCUMENTS_QUIZ
    assert quiz.strategy == FormStrategy.QUIZ
    assert quiz.shuffle_questions is True


def test_shipping_documents_pages_draw_from_a_pool_and_from_groups(mock_site_context):
    course = ensure_shipping_documents_course(mock_site_context)
    quiz = course.viewable_items()[1]
    pool_page, grouped_page = FormPage.objects.filter(form=quiz).order_by("order")

    assert pool_page.draw == 3
    assert pool_page.questions.count() == 6
    assert pool_page.text_items.count() == 0
    assert grouped_page.draw == 2
    passages = list(grouped_page.text_items.all())
    groups = {passage.group for passage in passages}
    assert len(passages) == 3
    assert "" not in groups
    assert len(groups) == 3
    for group in groups:
        assert grouped_page.questions.filter(group=group).count() == 2
    assert grouped_page.questions.filter(group="").count() == 0


def test_shipping_documents_reads_as_real_content(mock_site_context):
    course = ensure_shipping_documents_course(mock_site_context)

    assert (
        identities_that_read_as_test_data(
            users=[],
            courses=[course],
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )


def test_hazardous_goods_built_twice_is_one_course_with_a_timed_quiz(
    mock_site_context,
):
    course = ensure_hazardous_goods_course(mock_site_context)
    again = ensure_hazardous_goods_course(mock_site_context)

    assert again.pk == course.pk
    assert Course.objects.filter(slug="hazardous-goods-handling").count() == 1
    assert Topic.objects.count() == 1
    assert Form.objects.count() == 1
    assert ContentCollectionItem.objects.count() == 2
    assert FormPage.objects.count() == 2
    assert FormQuestion.objects.count() == 4
    topic, quiz = course.viewable_items()
    assert topic.title == HAZARDOUS_GOODS_TOPIC
    assert quiz.title == HAZARDOUS_GOODS_QUIZ
    assert quiz.strategy == FormStrategy.QUIZ
    assert quiz.time_limit_minutes == 10
    for page in FormPage.objects.filter(form=quiz):
        assert page.questions.count() == 2


def test_hazardous_goods_resets_a_hand_edited_time_limit(mock_site_context):
    course = ensure_hazardous_goods_course(mock_site_context)
    quiz = course.viewable_items()[1]
    quiz.time_limit_minutes = 90
    quiz.save()

    ensure_hazardous_goods_course(mock_site_context)

    quiz.refresh_from_db()
    assert quiz.time_limit_minutes == 10


def test_hazardous_goods_reads_as_real_content(mock_site_context):
    course = ensure_hazardous_goods_course(mock_site_context)

    assert (
        identities_that_read_as_test_data(
            users=[],
            courses=[course],
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )


def _presence(
    item: Topic | CoursePart | Form,
) -> tuple[int | None, int | None, str | None]:
    return (
        item.presence_timeout_seconds,
        item.presence_warning_seconds,
        item.presence_exit,
    )


def test_loading_dock_built_twice_is_one_course_with_a_rule_per_item(
    mock_site_context,
):
    course = ensure_loading_dock_course(mock_site_context)
    again = ensure_loading_dock_course(mock_site_context)

    assert again.pk == course.pk
    assert Course.objects.filter(slug=LOADING_DOCK_SLUG).count() == 1
    assert CoursePart.objects.count() == 1
    assert Topic.objects.count() == 4
    assert Form.objects.count() == 2
    assert ContentCollectionItem.objects.count() == 3 + 4
    first, part, closing = (_child(i) for i in _placements(course))
    assert isinstance(part, CoursePart)
    assert _presence(first) == (45, 20, "logout")
    assert _presence(part) == (150, None, None)
    assert _presence(closing) == (None, None, None)
    inherits, switched_off, quiz, disturbance_quiz = (
        _child(i) for i in _placements(part)
    )
    assert isinstance(quiz, Form)
    assert isinstance(disturbance_quiz, Form)
    assert _presence(inherits) == (None, None, None)
    assert _presence(switched_off) == (0, None, None)
    assert quiz.strategy == FormStrategy.QUIZ
    assert quiz.disturbance == "none"
    assert disturbance_quiz.disturbance == "auto_fail"
    assert _presence(quiz) == (None, None, None)
    assert _presence(disturbance_quiz) == (None, None, None)


def test_loading_dock_resets_a_hand_edited_rule(mock_site_context):
    course = ensure_loading_dock_course(mock_site_context)
    _, part, closing = (_child(i) for i in _placements(course))
    part.presence_timeout_seconds = 30
    part.save()
    closing.presence_timeout_seconds = 10
    closing.save()

    ensure_loading_dock_course(mock_site_context)

    part.refresh_from_db()
    closing.refresh_from_db()
    assert part.presence_timeout_seconds == 150
    assert closing.presence_timeout_seconds is None


def test_loading_dock_reads_as_real_content(mock_site_context):
    course = ensure_loading_dock_course(mock_site_context)

    assert (
        identities_that_read_as_test_data(
            users=[],
            courses=[course],
            topics=Topic.objects.all(),
            forms=Form.objects.all(),
            form_questions=FormQuestion.objects.all(),
        )
        == []
    )


def test_no_seeded_topic_opens_with_a_heading_repeating_its_title(mock_site_context):
    """The topic page already shows the title, so a topic's content must not open with
    a heading that says it again. Four seeded topics used to."""
    for build in (
        ensure_warehouse_induction_course,
        ensure_receiving_goods_course,
        ensure_delivery_schedules_course,
        ensure_safety_programme_application_course,
        ensure_forklift_refresher_course,
        ensure_safe_lifting_course,
        ensure_assessment_integrity_course,
        ensure_stock_counting_course,
        ensure_shipping_documents_course,
        ensure_hazardous_goods_course,
        ensure_loading_dock_course,
    ):
        build(mock_site_context)

    repeated = [
        topic.title
        for topic in Topic.objects.all()
        if topic.content.strip().splitlines()[0].lstrip("#").strip().lower()
        == topic.title.lower()
        and topic.content.lstrip().startswith("#")
    ]

    assert Topic.objects.exists()
    assert repeated == []

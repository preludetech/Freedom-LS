"""Tests for the lookups over a course's two content lists."""

from __future__ import annotations

from typing import cast

import pytest

from django.http import Http404

from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    CourseReferencePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.educator_interface.panels.course.course_lists import (
    all_collection_items,
    course_list_items,
    find_placement,
    is_quiz,
)
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormStrategy

pytestmark = pytest.mark.django_db


def _course_with_a_part_and_a_reference_topic() -> tuple[
    Course, ContentCollectionItem, ContentCollectionItem, ContentCollectionItem
]:
    course = cast(Course, CourseFactory())
    part = CoursePartFactory()
    part_item = ContentCollectionItemFactory(
        collection_object=course, child_object=part, order=0
    )
    nested = ContentCollectionItemFactory(
        collection_object=part, child_object=TopicFactory(), order=0
    )
    reference_part = CoursePartFactory()
    CourseReferencePartFactory(course=course, course_part=reference_part, order=0)
    reference = ContentCollectionItemFactory(
        collection_object=reference_part, child_object=TopicFactory(), order=0
    )
    return (
        course,
        cast(ContentCollectionItem, part_item),
        cast(ContentCollectionItem, nested),
        cast(ContentCollectionItem, reference),
    )


def test_all_collection_items_flattens_parts_in_order(mock_site_context):
    course, part_item, nested, _reference = _course_with_a_part_and_a_reference_topic()

    assert all_collection_items(course.collection_items()) == [part_item, nested]


def test_each_list_holds_only_its_own_placements(mock_site_context):
    course, part_item, nested, reference = _course_with_a_part_and_a_reference_topic()

    assert course_list_items(course, "learning_path") == [part_item, nested]
    assert course_list_items(course, "reference") == [reference]


def test_find_placement_finds_a_placement_at_any_depth(mock_site_context):
    course, _part_item, nested, _reference = _course_with_a_part_and_a_reference_topic()

    assert find_placement(course, "learning_path", nested.pk) == nested


def test_find_placement_does_not_cross_lists(mock_site_context):
    course, _part_item, nested, reference = _course_with_a_part_and_a_reference_topic()

    with pytest.raises(Http404):
        find_placement(course, "learning_path", reference.pk)
    with pytest.raises(Http404):
        find_placement(course, "reference", nested.pk)


def test_find_placement_refuses_another_courses_placement(mock_site_context):
    course, *_ = _course_with_a_part_and_a_reference_topic()
    _other, other_part_item, *_ = _course_with_a_part_and_a_reference_topic()

    with pytest.raises(Http404):
        find_placement(course, "learning_path", other_part_item.pk)


def test_only_a_quiz_form_is_a_quiz(mock_site_context):
    assert is_quiz(FormFactory(strategy=FormStrategy.QUIZ))
    assert not is_quiz(FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM))
    assert not is_quiz(TopicFactory())

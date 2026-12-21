"""Tests for reading content comment counts."""

from __future__ import annotations

import pytest

from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_comments.queries import anchor_key, open_comment_counts
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory

pytestmark = pytest.mark.django_db


def test_counts_are_keyed_by_anchor_with_none_for_the_course(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    ContentCommentFactory(course=course)
    ContentCommentFactory(course=course, anchor=topic)
    ContentCommentFactory(course=course, anchor=topic)

    assert open_comment_counts(course) == {None: 1, anchor_key(topic): 2}


def test_only_open_comments_are_counted(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    ContentCommentFactory(course=course, anchor=topic)
    ContentCommentFactory(
        course=course, anchor=topic, status=ContentComment.Status.RESOLVED
    )

    assert open_comment_counts(course) == {anchor_key(topic): 1}


def test_another_courses_comments_on_the_same_topic_are_not_counted(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    ContentCommentFactory(course=CourseFactory(), anchor=topic)

    assert open_comment_counts(course) == {}


def test_the_counts_cost_one_query(mock_site_context, django_assert_num_queries):
    course = CourseFactory()
    for _ in range(3):
        ContentCommentFactory(course=course, anchor=TopicFactory())

    with django_assert_num_queries(1):
        open_comment_counts(course)

"""Tests for reading content comment counts."""

from __future__ import annotations

import pytest

from freedom_ls.content_comments.factories import (
    ContentCommentFactory,
    ContentCommentReplyFactory,
)
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_comments.queries import (
    anchor_key,
    comments_on,
    open_comment_counts,
)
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


def test_comments_on_an_anchor_are_newest_first(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    first = ContentCommentFactory(course=course, anchor=topic)
    second = ContentCommentFactory(course=course, anchor=topic)
    ContentCommentFactory(course=course, anchor=TopicFactory())

    assert list(comments_on(course, topic)) == [second, first]


def test_comments_on_the_course_itself_exclude_anchored_ones(mock_site_context):
    course = CourseFactory()
    on_course = ContentCommentFactory(course=course)
    ContentCommentFactory(course=course, anchor=TopicFactory())

    assert list(comments_on(course, None)) == [on_course]


def test_another_courses_comments_on_the_same_topic_are_not_listed(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    ContentCommentFactory(course=CourseFactory(), anchor=topic)
    ContentCommentFactory(course=CourseFactory())

    assert list(comments_on(course, topic)) == []
    assert list(comments_on(course, None)) == []


def test_listing_comments_costs_a_fixed_number_of_queries(
    mock_site_context, django_assert_num_queries
):
    course = CourseFactory()
    topic = TopicFactory()
    for _ in range(4):
        comment = ContentCommentFactory(course=course, anchor=topic)
        ContentCommentReplyFactory.create_batch(2, comment=comment)
    anchor_key(topic)

    # One query for the comments and one for all their replies.
    with django_assert_num_queries(2):
        comments = list(comments_on(course, topic))
        assert len(comments) == 4
        assert all(c.author and c.author.display_name for c in comments)
        assert all(
            reply.author and reply.author.display_name
            for c in comments
            for reply in c.replies.all()
        )


def test_each_comment_carries_its_replies_oldest_first(mock_site_context):
    course = CourseFactory()
    comment = ContentCommentFactory(course=course)
    first = ContentCommentReplyFactory(comment=comment)
    second = ContentCommentReplyFactory(comment=comment)
    ContentCommentReplyFactory()

    (found,) = comments_on(course, None)

    assert list(found.replies.all()) == [first, second]

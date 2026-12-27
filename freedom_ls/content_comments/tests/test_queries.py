"""Tests for reading content comment counts."""

from __future__ import annotations

import pytest

from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from freedom_ls.content_comments.factories import (
    ContentCommentFactory,
    ContentCommentReplyFactory,
    ContentCommentStatusChangeFactory,
)
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_comments.queries import (
    anchor_key,
    attach_anchor_facts,
    comment_thread,
    comments_on,
    comments_on_site,
    open_comment_counts,
    with_thread,
)
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Topic
from freedom_ls.form_engine.enums import FormStrategy
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.site_aware_models.tests.site_context import site_context
from freedom_ls.tests.factories import SiteFactory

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

    # One query for the comments, one each for all their replies and status
    # changes, and one to read the anchor again.
    with django_assert_num_queries(4):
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


def _comment_on(course, anchor, **kwargs):
    return ContentCommentFactory(
        course=course, anchor=anchor, content_hash=content_hash(anchor), **kwargs
    )


def test_a_comment_on_unchanged_content_carries_no_marker(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    _comment_on(course, topic)

    (comment,) = comments_on(course, topic)

    assert (comment.content_changed, comment.content_retired) == (False, False)


def test_a_body_edit_marks_the_comment_changed_and_leaves_it_open(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    _comment_on(course, topic)
    topic.content = "Rewritten body"
    topic.save()

    (comment,) = comments_on(course, topic)

    assert comment.content_changed is True
    assert comment.content_retired is False
    assert comment.status == ContentComment.Status.OPEN


def test_a_course_comment_is_compared_with_the_course(mock_site_context):
    course = CourseFactory()
    ContentCommentFactory(course=course, content_hash=content_hash(course))
    course.description = "A new description"
    course.save()

    (comment,) = comments_on(course, None)

    assert comment.content_changed is True


def test_a_form_comment_changes_when_a_question_on_its_page_does(mock_site_context):
    course = CourseFactory()
    form = FormFactory()
    question = FormQuestionFactory(form_page=FormPageFactory(form=form))
    _comment_on(course, form)
    question.question = "A different question?"
    question.save()

    (comment,) = comments_on(course, form)

    assert comment.content_changed is True


def test_a_retired_anchor_marks_the_comment_retired_and_open(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    _comment_on(course, topic)
    topic.retired_at = timezone.now()
    topic.save()

    (comment,) = comments_on(course, topic)

    assert comment.content_retired is True
    assert comment.status == ContentComment.Status.OPEN


def test_a_deleted_anchor_is_retired_and_not_changed(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    _comment_on(course, topic)
    Topic._base_manager.filter(pk=topic.pk).delete()

    (comment,) = comments_on(course, topic)

    assert (comment.content_retired, comment.content_changed) == (True, False)


def test_a_retired_anchor_whose_content_changed_shows_both_markers(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    _comment_on(course, topic)
    topic.content = "Rewritten body"
    topic.retired_at = timezone.now()
    topic.save()

    (comment,) = comments_on(course, topic)

    assert (comment.content_changed, comment.content_retired) == (True, True)


def test_the_anchor_is_hashed_once_however_many_comments_there_are(
    mock_site_context, mocker
):
    course = CourseFactory()
    topic = TopicFactory()
    for _ in range(3):
        _comment_on(course, topic)
    hasher = mocker.patch(
        "freedom_ls.content_comments.queries.content_hash", wraps=content_hash
    )

    assert len(comments_on(course, topic)) == 3
    assert hasher.call_count == 1


def test_no_comments_means_no_anchor_read_and_no_hash(
    mock_site_context, django_assert_num_queries, mocker
):
    course = CourseFactory()
    topic = TopicFactory()
    hasher = mocker.patch("freedom_ls.content_comments.queries.content_hash")
    ContentType.objects.get_for_model(topic)

    with django_assert_num_queries(1):
        assert comments_on(course, topic) == []
    hasher.assert_not_called()


def test_a_many_page_form_costs_the_same_queries_whatever_its_size(
    mock_site_context, django_assert_max_num_queries
):
    course = CourseFactory()
    form = FormFactory()
    for _ in range(8):
        FormQuestionFactory.create_batch(2, form_page=FormPageFactory(form=form))
    _comment_on(course, form)

    # Comments, replies, the anchor, then the pages, text items, questions and
    # options of the form.
    with django_assert_max_num_queries(8):
        comments_on(course, form)


def test_comments_on_site_holds_comments_from_every_organisations_courses(
    mock_site_context,
):
    first_course = CourseFactory()
    first_course.organisations.add(OrganisationFactory())
    second_course = CourseFactory()
    second_course.organisations.add(OrganisationFactory())
    first = ContentCommentFactory(course=first_course)
    second = ContentCommentFactory(course=second_course)

    assert set(comments_on_site(mock_site_context)) == {first, second}


def test_comments_on_site_holds_no_comment_from_another_site(mock_site_context):
    own = ContentCommentFactory()
    other_site = SiteFactory()
    with site_context(other_site):
        ContentCommentFactory()

    assert list(comments_on_site(mock_site_context)) == [own]


def test_attach_anchor_facts_marks_changed_and_retired_comments(mock_site_context):
    course = CourseFactory()
    changed = TopicFactory()
    retired = TopicFactory()
    unchanged = TopicFactory()
    comments = [
        _comment_on(course, changed),
        _comment_on(course, retired),
        _comment_on(course, unchanged),
    ]
    changed.content = "Rewritten body"
    changed.save()
    retired.retired_at = timezone.now()
    retired.save()

    attach_anchor_facts(comments)

    assert [(c.content_changed, c.content_retired) for c in comments] == [
        (True, False),
        (False, True),
        (False, False),
    ]


def test_attach_anchor_facts_gives_the_current_row_and_none_for_a_deleted_one(
    mock_site_context,
):
    course = CourseFactory()
    present = TopicFactory()
    gone = TopicFactory()
    on_present = _comment_on(course, present)
    on_gone = _comment_on(course, gone)
    on_course = ContentComment.objects.get(
        pk=ContentCommentFactory(course=course, content_hash=content_hash(course)).pk
    )
    Topic._base_manager.filter(pk=gone.pk).delete()

    attach_anchor_facts([on_present, on_gone, on_course])

    assert [on_present.anchor_row, on_gone.anchor_row, on_course.anchor_row] == [
        present,
        None,
        course,
    ]
    assert (on_gone.content_retired, on_gone.content_changed) == (True, False)


def test_attach_anchor_facts_marks_quiz_comments(mock_site_context):
    course = CourseFactory()
    quiz = FormFactory(strategy=FormStrategy.QUIZ)
    survey = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    quiz_page = FormPageFactory(form=quiz)
    comments = [
        _comment_on(course, quiz),
        _comment_on(course, quiz_page),
        _comment_on(course, survey),
        _comment_on(course, TopicFactory()),
        ContentCommentFactory(course=course),
    ]

    attach_anchor_facts(comments)

    assert [c.is_quiz_comment for c in comments] == [True, True, False, False, False]


@pytest.mark.parametrize("anchor_factory", [FormFactory, FormPageFactory])
def test_a_comment_on_a_deleted_form_or_form_page_counts_as_a_quiz_comment(
    mock_site_context, anchor_factory
):
    anchor = anchor_factory()
    comment = _comment_on(CourseFactory(), anchor)
    type(anchor)._base_manager.filter(pk=anchor.pk).delete()

    attach_anchor_facts([comment])

    assert (comment.anchor_row, comment.is_quiz_comment) == (None, True)


def test_a_comment_on_a_deleted_topic_is_not_a_quiz_comment(mock_site_context):
    topic = TopicFactory()
    comment = _comment_on(CourseFactory(), topic)
    Topic._base_manager.filter(pk=topic.pk).delete()

    attach_anchor_facts([comment])

    assert comment.is_quiz_comment is False


def test_attach_anchor_facts_costs_the_same_queries_as_comments_are_added(
    mock_site_context, django_assert_max_num_queries
):
    course = CourseFactory()
    topic = TopicFactory()
    form = FormFactory()
    page = FormPageFactory(form=form)
    anchors = [topic, form, page, None]

    def build(count: int) -> list[ContentComment]:
        return [
            _comment_on(course, anchor)
            if anchor
            else ContentCommentFactory(course=course)
            for anchor in anchors
            for _ in range(count)
        ]

    comments = build(1) + build(4)
    # One read per anchor model, plus the queries hashing a form and its page read.
    with django_assert_max_num_queries(9):
        attach_anchor_facts(comments)


def test_the_thread_merges_replies_and_status_changes_in_date_order(
    mock_site_context,
):
    comment = ContentCommentFactory()
    first = ContentCommentReplyFactory(comment=comment)
    resolved = ContentCommentStatusChangeFactory(comment=comment)
    last = ContentCommentReplyFactory(comment=comment)

    (found,) = with_thread(ContentComment.objects.filter(pk=comment.pk))

    assert comment_thread(found) == [first, resolved, last]

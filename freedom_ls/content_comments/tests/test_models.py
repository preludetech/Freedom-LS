"""Tests for the ContentComment model."""

from __future__ import annotations

import pytest

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from freedom_ls.content_comments.factories import (
    ContentCommentFactory,
    ContentCommentReplyFactory,
    ContentCommentStatusChangeFactory,
)
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_engine.factories import CoursePartFactory, TopicFactory
from freedom_ls.content_engine.models import Course, CoursePart, Topic

pytestmark = pytest.mark.django_db

INTEGRATION = "Docs sync"


def test_a_comment_with_no_anchor_is_course_wide(mock_site_context):
    comment = ContentCommentFactory()

    comment.full_clean()

    assert comment.anchor is None


def test_a_content_type_without_an_object_id_is_refused(mock_site_context):
    topic_type = ContentType.objects.get_for_model(Topic)

    with pytest.raises(IntegrityError), transaction.atomic():
        ContentCommentFactory(content_type=topic_type, object_id=None)


def test_an_object_id_without_a_content_type_is_refused(mock_site_context):
    topic = TopicFactory()

    with pytest.raises(IntegrityError), transaction.atomic():
        ContentCommentFactory(content_type=None, object_id=topic.pk)


def test_a_comment_can_be_anchored_on_a_topic(mock_site_context):
    topic = TopicFactory()

    comment = ContentCommentFactory(anchor=topic)

    assert ContentComment.objects.get(pk=comment.pk).anchor == topic


@pytest.mark.parametrize(
    ("model", "factory"), [(Course, TopicFactory), (CoursePart, CoursePartFactory)]
)
def test_a_course_or_a_part_is_not_an_anchor_model(mock_site_context, model, factory):
    comment = ContentCommentFactory(
        content_type=ContentType.objects.get_for_model(model),
        object_id=factory().pk,
    )

    with pytest.raises(ValidationError) as raised:
        comment.full_clean()

    assert "content_type" in raised.value.message_dict


def test_a_comment_needs_no_tag_and_takes_several(mock_site_context):
    ContentCommentFactory().full_clean()
    ContentCommentFactory(tags=["unclear", "error", "outdated", "urgent"]).full_clean()


def test_an_unknown_tag_is_refused(mock_site_context):
    comment = ContentCommentFactory(tags=["nonsense"])

    with pytest.raises(ValidationError) as raised:
        comment.full_clean()

    assert "tags" in raised.value.message_dict


def test_text_and_quote_limits_are_validated_without_a_form(mock_site_context):
    comment = ContentCommentFactory.build(text="x" * 4001, quote="y" * 2001)

    with pytest.raises(ValidationError) as raised:
        comment.full_clean()

    assert {"text", "quote"} <= set(raised.value.message_dict)


def test_a_new_comment_is_open(mock_site_context):
    assert ContentCommentFactory().status == ContentComment.Status.OPEN


def test_the_newest_comment_comes_first(mock_site_context):
    first = ContentCommentFactory()
    second = ContentCommentFactory(course=first.course)

    assert list(ContentComment.objects.all()) == [second, first]


def test_a_reply_by_a_user_with_no_api_key_name_is_valid(mock_site_context):
    reply = ContentCommentReplyFactory(api_key_name="")

    reply.full_clean()


def test_a_reply_by_an_api_key_with_no_user_is_valid(mock_site_context):
    reply = ContentCommentReplyFactory(author=None, api_key_name=INTEGRATION)

    reply.full_clean()


def test_a_reply_by_neither_a_user_nor_an_api_key_is_valid(mock_site_context):
    reply = ContentCommentReplyFactory(author=None)

    reply.full_clean()


def test_a_reply_by_both_a_user_and_an_api_key_is_refused(mock_site_context):
    with pytest.raises(IntegrityError), transaction.atomic():
        ContentCommentReplyFactory(api_key_name=INTEGRATION)


def test_a_reply_longer_than_the_limit_is_refused(mock_site_context):
    reply = ContentCommentReplyFactory(text="x" * 4001)

    with pytest.raises(ValidationError) as raised:
        reply.full_clean()

    assert "text" in raised.value.message_dict


def test_replies_are_ordered_oldest_first(mock_site_context):
    comment = ContentCommentFactory()
    first = ContentCommentReplyFactory(comment=comment)
    second = ContentCommentReplyFactory(comment=comment)

    assert list(comment.replies.all()) == [first, second]


def test_deleting_a_comment_deletes_its_replies(mock_site_context):
    reply = ContentCommentReplyFactory()

    reply.comment.delete()

    assert not type(reply).objects.filter(pk=reply.pk).exists()


def test_reply_plural_label_is_spelled_replies():
    """Django's default plural would be "content comment replys"."""
    from freedom_ls.content_comments.models import ContentCommentReply

    assert ContentCommentReply._meta.verbose_name_plural == "content comment replies"


def test_a_resolve_with_an_empty_note_is_refused(mock_site_context):
    with pytest.raises(IntegrityError), transaction.atomic():
        ContentCommentStatusChangeFactory(
            status=ContentComment.Status.RESOLVED, note=""
        )


def test_a_reopen_with_an_empty_note_is_allowed(mock_site_context):
    change = ContentCommentStatusChangeFactory(
        status=ContentComment.Status.OPEN, note=""
    )

    change.full_clean()


def test_a_status_change_with_a_user_and_an_api_key_name_is_refused(mock_site_context):
    with pytest.raises(IntegrityError), transaction.atomic():
        ContentCommentStatusChangeFactory(api_key_name=INTEGRATION)


def test_a_status_change_by_an_api_key_has_no_user(mock_site_context):
    change = ContentCommentStatusChangeFactory(
        changed_by=None, api_key_name=INTEGRATION
    )

    change.full_clean()

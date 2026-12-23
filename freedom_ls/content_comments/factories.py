"""Factory for ContentComment."""

from __future__ import annotations

import factory

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_comments.models import (
    ContentComment,
    ContentCommentReply,
    ContentCommentStatusChange,
)
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.site_aware_models.factories import SiteAwareFactory


class ContentCommentFactory(SiteAwareFactory):
    """A course-wide comment. Pass `content_type` and `object_id`, or
    `anchor`, to put it on a topic, form or form page."""

    class Meta:
        model = ContentComment

    course = factory.SubFactory(CourseFactory)
    author = factory.SubFactory(UserFactory)
    text = factory.Faker("sentence")
    content_hash = "0" * 64


class ContentCommentReplyFactory(SiteAwareFactory):
    """A reply by a new user to a new course-wide comment."""

    class Meta:
        model = ContentCommentReply

    comment = factory.SubFactory(ContentCommentFactory)
    author = factory.SubFactory(UserFactory)
    text = factory.Faker("sentence")


class ContentCommentStatusChangeFactory(SiteAwareFactory):
    """A resolve, with a note, of a new course-wide comment by a new user."""

    class Meta:
        model = ContentCommentStatusChange

    comment = factory.SubFactory(ContentCommentFactory)
    status = ContentComment.Status.RESOLVED
    note = factory.Faker("sentence")
    changed_by = factory.SubFactory(UserFactory)

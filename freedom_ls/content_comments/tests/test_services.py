"""Tests for writing content comments."""

from __future__ import annotations

import pytest

from django.core.exceptions import ValidationError

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_comments.services import add_comment
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.site_context import drop_ambient_request

pytestmark = pytest.mark.django_db


def _add(**overrides):
    values = {
        "course": CourseFactory(),
        "anchor": TopicFactory(),
        "kind": "problem",
        "reason": "error",
        "text": "A typo in the second paragraph.",
        "quote": "",
        "author": UserFactory(),
        "organisation": OrganisationFactory(),
    }
    return add_comment(**{**values, **overrides})


def test_add_comment_writes_one_comment_and_one_audit_entry(mock_site_context):
    organisation = OrganisationFactory()
    course = CourseFactory()
    topic = TopicFactory()

    comment = _add(course=course, anchor=topic, organisation=organisation)

    assert ContentComment.objects.get() == comment
    assert comment.anchor == topic
    assert comment.organisation == organisation
    assert comment.content_hash == content_hash(topic)
    entry = AuditLogEntry.objects.get(action="content_comment.created")
    assert entry.target_object_id == str(course.pk)
    assert entry.organisation == organisation


def test_a_course_wide_comment_has_no_anchor_and_hashes_the_course(mock_site_context):
    course = CourseFactory()

    comment = _add(course=course, anchor=None)

    assert comment.anchor is None
    assert comment.content_hash == content_hash(course)


def test_add_comment_writes_nothing_when_validation_fails(mock_site_context):
    with pytest.raises(ValidationError):
        _add(text="x" * 4001)

    assert ContentComment.objects.count() == 0
    assert AuditLogEntry.objects.filter(action="content_comment.created").count() == 0


def test_add_comment_rolls_back_the_comment_when_the_audit_entry_fails(
    mock_site_context, mocker
):
    mocker.patch(
        "freedom_ls.content_comments.services.record_comment_created",
        side_effect=RuntimeError,
    )

    with pytest.raises(RuntimeError):
        _add()

    assert ContentComment.objects.count() == 0


def test_add_comment_sets_the_courses_site_with_no_request(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    author = UserFactory()
    organisation = OrganisationFactory()
    drop_ambient_request()

    comment = add_comment(
        course=course,
        anchor=topic,
        kind="problem",
        reason="error",
        text="Broken.",
        quote="",
        author=author,
        organisation=organisation,
    )

    assert comment.site_id == course.site_id

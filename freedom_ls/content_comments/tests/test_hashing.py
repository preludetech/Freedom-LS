"""Tests for the content hash."""

from __future__ import annotations

import pytest

from freedom_ls.content_comments.hashing import content_hash
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)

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


def test_a_form_has_no_hash_yet(mock_site_context):
    from freedom_ls.form_engine.factories import FormFactory

    with pytest.raises(TypeError):
        content_hash(FormFactory())

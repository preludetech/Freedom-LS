"""Course and article fixtures, shared with the apps that depend on `content_engine`.

A `tests/conftest.py` that imports one also imports `mock_site_context`, which they
request.
"""

import base64
from typing import cast

import pytest

from django.core.files.base import ContentFile

from freedom_ls.content_engine.factories import (
    ArticleFactory,
    CourseFactory,
    FileFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course

_ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


@pytest.fixture
def course_with_topic(mock_site_context):
    """Factory: a course (default free) with one topic item — the minimum viewable course."""

    def _make(*, access_type: str = "free", **kwargs) -> Course:
        course = cast(
            Course,
            CourseFactory(access_config={"access_type": access_type}, **kwargs),
        )
        course.items.create(child=TopicFactory(), order=0)
        return course

    return _make


@pytest.fixture
def article_with_image(mock_site_context):
    """A published article whose `image` resolves to a one-pixel PNG File."""
    FileFactory(
        file_path="articles/photo.png",
        file=ContentFile(_ONE_PIXEL_PNG, "photo.png"),
    )
    return ArticleFactory(
        file_path="articles/with-image.md",
        image="photo.png",
        image_alt="A grey square",
    )

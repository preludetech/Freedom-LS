"""Shared fixtures for the course-listing and dashboard view tests."""

from __future__ import annotations

import pytest

from freedom_ls.accounts.tests.playwright_fixtures import logged_in_page, logged_in_user
from freedom_ls.base.tests.analytics_fixtures import stand_in_analytics
from freedom_ls.base.tests.page_link_fixtures import stand_in_pages
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.content_engine.tests.fixtures import course_with_topic
from freedom_ls.course_access.tests.access_fixtures import stand_in_gated_backend
from freedom_ls.learner_management.tests.stand_in_roles import (
    stand_in_role_definitions,
)
from freedom_ls.learner_progress.tests.quiz_fixtures import (
    course_with_scored_quiz,
    sit_quiz,
)
from freedom_ls.role_based_permissions.tests.role_fixtures import use_stand_in_roles
from freedom_ls.role_based_permissions.types import RoleDefinitions
from freedom_ls.site_aware_models.tests.site_context import mock_site_context


@pytest.fixture
def role_definitions() -> RoleDefinitions:
    return stand_in_role_definitions()


@pytest.fixture
def courses(mock_site_context) -> list[Course]:  # noqa: F811
    """Create three courses, each with a topic so progress can be calculated."""
    result = []
    for i, title in enumerate(["Course A", "Course B", "Course C"]):
        slug = title.lower().replace(" ", "-")
        course: Course = CourseFactory(title=title, slug=slug)
        topic = TopicFactory(title=f"Topic {i}", slug=f"topic-{i}", content="content")
        course.items.create(child=topic, order=0)
        result.append(course)
    return result

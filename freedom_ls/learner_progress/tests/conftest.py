"""Shared fixtures for the learner_progress tests."""

import pytest

from freedom_ls.base.tests.page_link_fixtures import stand_in_pages
from freedom_ls.content_engine.tests.fixtures import course_with_topic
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

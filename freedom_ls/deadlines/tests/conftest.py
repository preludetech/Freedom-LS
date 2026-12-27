"""Shared fixtures for the deadlines tests."""

import pytest

from freedom_ls.deadlines.tests.stand_in_roles import DEADLINE_PERMISSIONS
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
    return stand_in_role_definitions(DEADLINE_PERMISSIONS)

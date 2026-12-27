"""Collection gate for an app a project may leave out of INSTALLED_APPS."""

import pytest

from freedom_ls.learner_management.tests.stand_in_roles import (
    stand_in_role_definitions,
)
from freedom_ls.role_based_permissions.tests.role_fixtures import use_stand_in_roles
from freedom_ls.role_based_permissions.types import RoleDefinitions
from freedom_ls.site_aware_models.tests.site_context import mock_site_context
from freedom_ls.tests.app_guards import ignore_tests_unless_installed

collect_ignore_glob = ignore_tests_unless_installed("freedom_ls.public_profiles")


@pytest.fixture
def role_definitions() -> RoleDefinitions:
    return stand_in_role_definitions()

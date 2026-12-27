"""Stub role definitions for this app's tests.

Every test here runs on them. A module that needs other permissions overrides
the `role_definitions` fixture.
"""

import pytest

from freedom_ls.role_based_permissions.tests.role_fixtures import use_stand_in_roles
from freedom_ls.role_based_permissions.tests.stub_roles import stub_definitions
from freedom_ls.role_based_permissions.types import RoleDefinitions
from freedom_ls.site_aware_models.tests.site_context import mock_site_context


@pytest.fixture
def role_definitions() -> RoleDefinitions:
    return stub_definitions()

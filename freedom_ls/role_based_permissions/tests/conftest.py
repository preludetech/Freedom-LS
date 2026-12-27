"""Stub role definitions for this app's tests.

The roles a running project uses are registered by an app above this one, so
every test here swaps in definitions of its own. A module that needs other
permissions overrides the `role_definitions` fixture.
"""

from collections.abc import Iterator

import pytest
from pytest_django.fixtures import SettingsWrapper

from freedom_ls.role_based_permissions.loader import use_role_definitions
from freedom_ls.role_based_permissions.tests.stub_roles import stub_definitions
from freedom_ls.role_based_permissions.types import RoleDefinitions
from freedom_ls.site_aware_models.tests.site_context import mock_site_context


@pytest.fixture
def role_definitions() -> RoleDefinitions:
    return stub_definitions()


@pytest.fixture(autouse=True)
def _stub_role_definitions(
    role_definitions: RoleDefinitions, settings: SettingsWrapper
) -> Iterator[None]:
    # A project's per-site role modules extend its own base roles, not these.
    settings.FREEDOMLS_PERMISSIONS_MODULES = {}
    with use_role_definitions(role_definitions):
        yield

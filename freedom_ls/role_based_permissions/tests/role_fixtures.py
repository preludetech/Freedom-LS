"""Swaps stand-in role definitions in for every test of an app.

The roles a running project uses are registered by an app above the ones that
grant and read them. An app's `tests/conftest.py` defines a `role_definitions`
fixture and imports `use_stand_in_roles` from here.
"""

from collections.abc import Iterator

import pytest
from pytest_django.fixtures import SettingsWrapper

from freedom_ls.role_based_permissions.loader import use_role_definitions
from freedom_ls.role_based_permissions.types import RoleDefinitions


@pytest.fixture(autouse=True)
def use_stand_in_roles(
    role_definitions: RoleDefinitions, settings: SettingsWrapper
) -> Iterator[None]:
    # A project's per-site role modules extend its own base roles, not these.
    settings.FREEDOMLS_PERMISSIONS_MODULES = {}
    with use_role_definitions(role_definitions):
        yield

from __future__ import annotations

from collections.abc import Iterator

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.contrib.sites.models import Site

from freedom_ls.educator_interface.tests.stand_in_roles import (
    educator_role_definitions,
)
from freedom_ls.learner_management.tests.scenario_world import (
    World,
    build_world,
    custom_role_config,
)
from freedom_ls.role_based_permissions.tests.role_fixtures import use_stand_in_roles
from freedom_ls.role_based_permissions.types import RoleDefinitions
from freedom_ls.site_aware_models.tests.site_context import mock_site_context


@pytest.fixture
def role_definitions() -> RoleDefinitions:
    return educator_role_definitions()


@pytest.fixture
def world(mock_site_context: Site, settings: SettingsWrapper) -> Iterator[World]:  # noqa: F811
    with custom_role_config(mock_site_context, settings):
        yield build_world(mock_site_context)

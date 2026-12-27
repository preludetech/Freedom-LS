from __future__ import annotations

from collections.abc import Iterator

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.contrib.sites.models import Site

from freedom_ls.accounts.tests._resend_guard_fixtures import (
    _clear_resend_guard,
)
from freedom_ls.content_engine.tests.fixtures import course_with_topic
from freedom_ls.learner_management.tests.scenario_world import (
    World,
    build_world,
    custom_role_config,
)
from freedom_ls.learner_management.tests.stand_in_roles import (
    stand_in_role_definitions,
)
from freedom_ls.role_based_permissions.tests.role_fixtures import use_stand_in_roles
from freedom_ls.role_based_permissions.types import RoleDefinitions
from freedom_ls.site_aware_models.models import _thread_locals
from freedom_ls.site_aware_models.tests.site_context import mock_site_context


@pytest.fixture
def role_definitions() -> RoleDefinitions:
    return stand_in_role_definitions()


@pytest.fixture
def world(mock_site_context: Site, settings: SettingsWrapper) -> Iterator[World]:  # noqa: F811
    with custom_role_config(mock_site_context, settings):
        yield build_world(mock_site_context)


@pytest.fixture
def without_request() -> Iterator[None]:
    """Run the test with no request in scope. List `world` first in the test's
    signature so the factories still see a site while the world is built."""
    request = getattr(_thread_locals, "request", None)
    if hasattr(_thread_locals, "request"):
        del _thread_locals.request
    yield
    if request is not None:
        _thread_locals.request = request

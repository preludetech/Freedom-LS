from __future__ import annotations

import os

import pytest

from freedom_ls.accounts.tests.playwright_fixtures import logged_in_page, logged_in_user
from freedom_ls.content_engine.tests.fixtures import course_with_topic
from freedom_ls.deployment.tests.helpers import PRODUCTION_ENV, set_env
from freedom_ls.learner_management.tests.stand_in_roles import (
    stand_in_role_definitions,
)
from freedom_ls.role_based_permissions.tests.role_fixtures import use_stand_in_roles
from freedom_ls.role_based_permissions.types import RoleDefinitions
from freedom_ls.site_aware_models.tests.site_context import mock_site_context


@pytest.fixture
def role_definitions() -> RoleDefinitions:
    return stand_in_role_definitions()


@pytest.fixture(autouse=True)
def _clear_aws_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear every AWS_* variable first, so a developer's real credentials
    exported for an unrelated project never change these results."""
    for name in [name for name in os.environ if name.startswith("AWS_")]:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def production_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Apply PRODUCTION_ENV, the intended production storage configuration."""
    set_env(monkeypatch, PRODUCTION_ENV)

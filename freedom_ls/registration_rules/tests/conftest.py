"""Collection gate for an app a project may leave out of INSTALLED_APPS."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

import pytest

from django.db import connection

from freedom_ls.learner_management.tests.stand_in_roles import (
    stand_in_role_definitions,
)
from freedom_ls.role_based_permissions.tests.role_fixtures import use_stand_in_roles
from freedom_ls.role_based_permissions.types import RoleDefinitions
from freedom_ls.site_aware_models.tests.site_context import mock_site_context
from freedom_ls.tests.app_guards import ignore_tests_unless_installed

collect_ignore_glob = ignore_tests_unless_installed("freedom_ls.registration_rules")


@pytest.fixture
def role_definitions() -> RoleDefinitions:
    return stand_in_role_definitions()


@pytest.fixture
def django_capture_on_commit_callbacks(
    django_capture_on_commit_callbacks: Callable[
        ..., AbstractContextManager[list[Callable[[], object]]]
    ],
) -> Callable[..., AbstractContextManager[list[Callable[[], object]]]]:
    """pytest-django's fixture, treating the Arrange step as committed.

    The test transaction never commits, so callbacks the Arrange step queued
    stay pending. The signals queue each evaluation once per transaction, so a
    pending one would swallow the identical callback the Act step queues.
    Entering the block drops them, as a real commit would have run them.
    """

    @contextmanager
    def capture(**kwargs: object) -> Iterator[list[Callable[[], object]]]:
        connection.run_on_commit.clear()
        with django_capture_on_commit_callbacks(**kwargs) as callbacks:
            yield callbacks

    return capture

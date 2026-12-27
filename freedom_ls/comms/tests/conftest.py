"""Shared fixtures for `comms` tests."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
import pytest_django.fixtures
from pytest_django.plugin import DjangoDbBlocker

from django.contrib.contenttypes.models import ContentType
from django.db import connection

from freedom_ls.accounts.tests.playwright_fixtures import logged_in_page, logged_in_user
from freedom_ls.comms.notification_urls import use_notification_urls
from freedom_ls.comms.tests.stub_models import StubCourse
from freedom_ls.site_aware_models.tests.site_context import mock_site_context


@pytest.fixture(autouse=True, scope="session")
def _stub_tables(
    django_db_setup: None, django_db_blocker: DjangoDbBlocker
) -> Iterator[None]:
    """Create the stub model's table once per session; it has no migration."""
    with django_db_blocker.unblock(), connection.schema_editor() as editor:
        editor.create_model(StubCourse)
    yield
    with django_db_blocker.unblock(), connection.schema_editor() as editor:
        editor.delete_model(StubCourse)


@pytest.fixture(autouse=True)
def _clear_content_type_cache() -> None:
    """A stub's content type row is rolled back with each test, so a cached
    id from an earlier test would point at a row that no longer exists."""
    ContentType.objects.clear_cache()


@pytest.fixture(autouse=True)
def _stand_in_notification_urls() -> Iterator[None]:
    """A registered builder expects its own app's target, so notifications here
    lead to a `comms` page whatever their target is."""
    with use_notification_urls(
        {"course.registered": "freedom_ls.comms.tests.helpers.stand_in_url"}
    ):
        yield


@pytest.fixture(autouse=True)
def _enable_notifications(settings: pytest_django.fixtures.SettingsWrapper) -> None:
    """The bell is off by default; comms tests exercise it switched on."""
    settings.NOTIFICATIONS_ENABLED = True


@pytest.fixture(autouse=True)
def _enable_messaging(settings: pytest_django.fixtures.SettingsWrapper) -> None:
    """Direct messaging is off by default; comms tests exercise it switched on."""
    settings.MESSAGING_ENABLED = True
    settings.MESSAGING_POLICY = None

"""Shared fixtures for `comms` tests."""

from __future__ import annotations

import pytest
import pytest_django.fixtures

from freedom_ls.accounts.tests.playwright_fixtures import logged_in_page, logged_in_user
from freedom_ls.site_aware_models.tests.site_context import mock_site_context


@pytest.fixture(autouse=True)
def _enable_notifications(settings: pytest_django.fixtures.SettingsWrapper) -> None:
    """The bell is off by default; comms tests exercise it switched on."""
    settings.NOTIFICATIONS_ENABLED = True


@pytest.fixture(autouse=True)
def _enable_messaging(settings: pytest_django.fixtures.SettingsWrapper) -> None:
    """Direct messaging is off by default; comms tests exercise it switched on."""
    settings.MESSAGING_ENABLED = True

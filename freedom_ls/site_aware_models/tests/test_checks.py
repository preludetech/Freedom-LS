"""System checks for the site_aware_models app."""

from __future__ import annotations

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.core.checks import registry

from freedom_ls.site_aware_models.audited_admin import (
    admin_recorder,
    use_admin_recorder,
)
from freedom_ls.site_aware_models.checks import (
    check_admin_recorder,
    check_forced_site_host_middleware,
)

FORCED_SITE_HOST_MIDDLEWARE = (
    "freedom_ls.site_aware_models.middleware.ForcedSiteHostMiddleware"
)


def test_check_is_registered() -> None:
    assert check_forced_site_host_middleware in registry.registry.get_checks()


def test_middleware_with_debug_off_is_an_error(settings: SettingsWrapper) -> None:
    settings.MIDDLEWARE = [FORCED_SITE_HOST_MIDDLEWARE]
    settings.DEBUG = False

    messages = check_forced_site_host_middleware(None)

    assert [message.id for message in messages] == ["freedom_ls_site_aware_models.E001"]


def test_middleware_with_debug_on_passes(settings: SettingsWrapper) -> None:
    settings.MIDDLEWARE = [FORCED_SITE_HOST_MIDDLEWARE]
    settings.DEBUG = True

    assert check_forced_site_host_middleware(None) == []


def test_no_middleware_with_debug_off_passes(settings: SettingsWrapper) -> None:
    settings.MIDDLEWARE = []
    settings.DEBUG = False

    assert check_forced_site_host_middleware(None) == []


def test_admin_with_no_recorder_is_an_error() -> None:
    with use_admin_recorder(None):
        messages = check_admin_recorder(None)

    assert [message.id for message in messages] == ["freedom_ls_site_aware_models.E002"]


def test_admin_with_a_recorder_passes() -> None:
    with use_admin_recorder(admin_recorder()):
        assert check_admin_recorder(None) == []


def test_no_admin_with_no_recorder_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "freedom_ls.site_aware_models.checks.apps.is_installed", lambda name: False
    )

    with use_admin_recorder(None):
        assert check_admin_recorder(None) == []

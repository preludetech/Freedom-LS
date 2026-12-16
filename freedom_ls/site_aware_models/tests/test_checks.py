"""System checks for the site_aware_models app."""

from __future__ import annotations

from pytest_django.fixtures import SettingsWrapper

from django.core.checks import registry

from freedom_ls.site_aware_models.checks import check_forced_site_host_middleware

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

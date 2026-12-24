"""Django system checks for the site_aware_models app.

E001: ForcedSiteHostMiddleware is in MIDDLEWARE while DEBUG is False.
E002: django.contrib.admin is installed and no admin recorder is registered.
"""

from __future__ import annotations

from collections.abc import Sequence

from django.apps import AppConfig, apps
from django.conf import settings
from django.core.checks import CheckMessage, Error, register

_FORCED_SITE_HOST_MIDDLEWARE = (
    "freedom_ls.site_aware_models.middleware.ForcedSiteHostMiddleware"
)


@register()
def check_forced_site_host_middleware(
    app_configs: Sequence[AppConfig] | None, **kwargs: object
) -> list[CheckMessage]:
    # A check rather than a DEBUG test in the middleware's __init__: the test
    # runner forces DEBUG to False, and the middleware stays in the dev
    # settings during tests.
    if settings.DEBUG or _FORCED_SITE_HOST_MIDDLEWARE not in settings.MIDDLEWARE:
        return []
    return [
        Error(
            "ForcedSiteHostMiddleware is in MIDDLEWARE while DEBUG is False.",
            hint=(
                "It pins every host to the FORCE_SITE_NAME Site. Add it to "
                "development settings only."
            ),
            id="freedom_ls_site_aware_models.E001",
        )
    ]


@register()
def check_admin_recorder(
    app_configs: Sequence[AppConfig] | None, **kwargs: object
) -> list[CheckMessage]:
    if not apps.is_installed("django.contrib.admin"):
        return []
    # Imported here so a project without the admin loads none of it.
    from freedom_ls.site_aware_models.audited_admin import has_admin_recorder

    if has_admin_recorder():
        return []
    return [
        Error(
            "No admin recorder is registered, so every admin change will fail.",
            hint=(
                "Add freedom_ls.audit_log to INSTALLED_APPS, or register your "
                "own with register_admin_recorder."
            ),
            id="freedom_ls_site_aware_models.E002",
        )
    ]

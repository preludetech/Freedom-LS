"""Django system checks for the role_based_permissions app.

E001: no role definitions are registered.
"""

from __future__ import annotations

from collections.abc import Sequence

from django.apps import AppConfig
from django.core.checks import CheckMessage, Error, register

from freedom_ls.role_based_permissions.loader import has_role_definitions


@register()
def check_role_definitions(
    app_configs: Sequence[AppConfig] | None, **kwargs: object
) -> list[CheckMessage]:
    if has_role_definitions():
        return []
    return [
        Error(
            "No role definitions are registered, so reading the base roles will fail.",
            hint=(
                "Add freedom_ls.base_roles to INSTALLED_APPS, or register your "
                "own with register_role_definitions."
            ),
            id="freedom_ls_role_based_permissions.E001",
        )
    ]
